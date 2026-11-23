"""
Horario CD La Habana – App de Coordinadores
Streamlit + Supabase Auth
"""

import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import datetime
import tempfile

from data import (
    WEEKS, GROUPS, ROOMS, TURNOS, SUBJECTS, FREQ_HABANA, FREQ_PROV_2DO, DAYS_ORDER,
)
from db import (
    get_assignments, upsert_assignment, clear_group_day,
    detect_collisions, room_free, get_professor_override, set_professor_override,
)
from export_xlsx import export_week
from preload import preload_week, preload_all_remaining
from auth import (
    init_session, login, logout, change_password, is_configured,
    can_edit, allowed_years, is_admin, current_role,
    create_user, list_users, update_user_role, ROLE_LABELS, VALID_ROLES,
)

st.set_page_config(
    page_title="Horario CD La Habana",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session()

# ---------------------------------------------------------------------------
# LOGIN PAGE
# ---------------------------------------------------------------------------
def show_login():
    st.title("📅 Horario CD La Habana")
    st.markdown("Acceso para coordinadores y profesores")

    if not is_configured():
        st.error(
            "Supabase no está configurado. "
            "Define `SUPABASE_URL` y `SUPABASE_KEY` en Secrets o en `.env`."
        )
        st.info("Mientras tanto puedes usar modo local (sin login) poniendo `USE_LOCAL_DB=true`.")
        if st.button("Entrar en modo local (desarrollo)"):
            st.session_state.user = {"id": "local", "email": "local@dev"}
            st.session_state.profile = {"role": "vicedecano", "full_name": "Admin local", "email": "local@dev"}
            st.rerun()
        return

    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Contraseña", type="password")
        submitted = st.form_submit_button("Entrar", type="primary")
        if submitted:
            ok, msg = login(email.strip(), password)
            if ok:
                st.success("Bienvenido")
                st.rerun()
            else:
                st.error(msg)

# ---------------------------------------------------------------------------
# MAIN APP (after login)
# ---------------------------------------------------------------------------
def show_app():
    profile = st.session_state.profile or {}
    user = st.session_state.user
    email = getattr(user, "email", None) or profile.get("email", "")
    name = profile.get("full_name") or email

    # Sidebar
    st.sidebar.title("📅 Horario CD")
    st.sidebar.markdown(f"**{name}**")
    st.sidebar.caption(ROLE_LABELS.get(current_role(), current_role()))

    if st.sidebar.button("Cerrar sesión"):
        logout()
        st.rerun()

    # Cambio de contraseña
    with st.sidebar.expander("Cambiar contraseña"):
        np1 = st.text_input("Nueva contraseña", type="password", key="np1")
        np2 = st.text_input("Repetir", type="password", key="np2")
        if st.button("Actualizar contraseña"):
            if not np1 or np1 != np2:
                st.error("Las contraseñas no coinciden")
            elif len(np1) < 6:
                st.error("Mínimo 6 caracteres")
            else:
                ok, msg = change_password(np1)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

    st.sidebar.markdown("---")
    week = st.sidebar.selectbox(
        "Semana",
        options=list(WEEKS.keys()),
        format_func=lambda k: WEEKS[k]["label"],
    )

    years = allowed_years()
    year_filter = st.sidebar.multiselect("Años", options=years, default=years)
    type_filter = st.sidebar.multiselect("Tipo", ["Habana", "Provincia"], default=["Habana", "Provincia"])

    visible_groups = [
        gid for gid, g in GROUPS.items()
        if g["year"] in year_filter and g["type"] in type_filter
    ]

    # Precarga (solo quien puede editar)
    if can_edit():
        st.sidebar.markdown("---")
        st.sidebar.subheader("Precarga Horario tipo")
        if st.sidebar.button("Precargar esta semana (si vacía)"):
            n = preload_week(week, only_if_empty=True)
            st.sidebar.success(f"{n} turnos precargados") if n else st.sidebar.info("Ya había datos")
            st.rerun()
        if is_admin() and st.sidebar.button("Precargar S13–S17"):
            res = preload_all_remaining(only_if_empty=True)
            st.sidebar.success(str(res))
            st.rerun()

    # Tabs
    tabs = ["📋 Planificar", "⚠️ Colisiones", "👨‍🏫 Profesores", "📤 Exportar"]
    if is_admin():
        tabs.append("👥 Usuarios")
    tab_objs = st.tabs(tabs)

    # ---- PLANIFICAR ----
    with tab_objs[0]:
        st.title("Planificación de Horario")
        st.caption(f"Semana: **{WEEKS[week]['label']}** · Mañana 9:00 / 10:00 / 11:00")

        if not visible_groups:
            st.warning("No hay grupos visibles con los filtros actuales.")
        else:
            group_id = st.selectbox("Grupo", visible_groups, format_func=lambda g: f"{g} ({GROUPS[g]['type']})")
            ginfo = GROUPS[group_id]
            day = st.selectbox("Día", ginfo["days"])

            required = {}
            if ginfo["type"] == "Provincia" and ginfo["year"] == 2:
                required = FREQ_PROV_2DO.get(week, {}).get(day, {})
            elif day in ginfo["days"]:
                required = FREQ_HABANA.get(ginfo["year"], {}).get(week, {})

            coverage = {}
            for a in get_assignments(week, group_id):
                if a["day"] == day and a.get("subject_code"):
                    coverage[a["subject_code"]] = coverage.get(a["subject_code"], 0) + 1

            if required:
                cols = st.columns(min(len(required), 6))
                for i, (code, need) in enumerate(required.items()):
                    have = coverage.get(code, 0)
                    cols[i].metric(f"{code}", f"{have}/{need}", delta="OK" if have == need else f"{have-need:+d}")

            st.markdown("---")
            current = {a["turno"]: a for a in get_assignments(week, group_id) if a["day"] == day}

            with st.form(f"form_{group_id}_{day}"):
                new_data = {}
                for t in range(1, 7):
                    st.markdown(f"**Turno {t}** · {TURNOS[t]['hora']}")
                    c1, c2, c3 = st.columns([2, 2, 3])
                    cur = current.get(t, {})
                    with c1:
                        opts = [""] + (list(required.keys()) if required else list(SUBJECTS.keys()))
                        if cur.get("subject_code") and cur["subject_code"] not in opts:
                            opts.append(cur["subject_code"])
                        idx = opts.index(cur.get("subject_code") or "") if (cur.get("subject_code") or "") in opts else 0
                        subj = st.selectbox("Asignatura", opts, index=idx, key=f"s{t}",
                                            format_func=lambda x: f"{x} – {SUBJECTS.get(x,{}).get('name','')}" if x else "— vacío —")
                    with c2:
                        ropts = [""] + ROOMS
                        ridx = ropts.index(cur.get("room") or "") if (cur.get("room") or "") in ropts else 0
                        room = st.selectbox("Local", ropts, index=ridx, key=f"r{t}")
                    with c3:
                        def_prof = get_professor_override(subj) or SUBJECTS.get(subj, {}).get("default_prof", "") if subj else ""
                        prof = st.text_input("Profesor", value=cur.get("professor") or def_prof, key=f"p{t}")
                    new_data[t] = {"subject_code": subj or None, "room": room or None, "professor": prof or None}
                    if room and subj and not room_free(week, day, t, room, exclude_group=group_id):
                        st.warning(f"⚠️ Local **{room}** ya ocupado en este turno.")

                if st.form_submit_button("💾 Guardar", type="primary", disabled=not can_edit()):
                    if can_edit():
                        for t, d in new_data.items():
                            upsert_assignment(week, group_id, day, t, d["subject_code"], d["room"], d["professor"])
                        st.success("Guardado")
                        st.rerun()

            if can_edit() and st.button("🗑️ Limpiar día"):
                clear_group_day(week, group_id, day)
                st.success("Día limpiado")
                st.rerun()

    # ---- COLISIONES ----
    with tab_objs[1]:
        st.subheader("Colisiones de locales")
        cols_found = detect_collisions(week)
        if not cols_found:
            st.success("✅ Sin colisiones")
        else:
            st.error(f"{len(cols_found)} colisiones")
            st.dataframe(pd.DataFrame([{
                "Día": c["day"], "Turno": c["turno"], "Hora": TURNOS[c["turno"]]["hora"],
                "Local": c["room"], "Grupos": ", ".join(c["groups"]),
                "Asignaturas": ", ".join(c["subjects"]),
            } for c in cols_found]), use_container_width=True, hide_index=True)

        all_a = [a for a in get_assignments(week) if a["group_id"] in visible_groups]
        if all_a:
            df = pd.DataFrame(all_a)
            df["hora"] = df["turno"].map(lambda t: TURNOS[t]["hora"])
            df["asignatura"] = df["subject_code"].map(lambda c: SUBJECTS.get(c, {}).get("name", c) if c else "")
            st.dataframe(df[["group_id", "day", "turno", "hora", "asignatura", "room", "professor"]],
                         use_container_width=True, hide_index=True)

    # ---- PROFESORES ----
    with tab_objs[2]:
        st.subheader("Profesores por asignatura")
        if not can_edit():
            st.info("Solo lectura")
        for code, info in sorted(SUBJECTS.items(), key=lambda x: (x[1]["year"], x[0])):
            if info["year"] not in years:
                continue
            current = get_professor_override(code) or info.get("default_prof", "")
            new_val = st.text_input(f"{code} – {info['name']}", value=current, key=f"pe_{code}",
                                    disabled=not can_edit())
            if can_edit() and new_val != current:
                set_professor_override(code, new_val)

    # ---- EXPORTAR ----
    with tab_objs[3]:
        st.subheader("Exportar a Excel")
        if st.button("📥 Generar XLSX", type="primary"):
            tmp = Path(tempfile.gettempdir()) / f"Horario_{week}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
            export_week(week, str(tmp))
            with open(tmp, "rb") as f:
                st.download_button("⬇️ Descargar", f, file_name=tmp.name,
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.success("Listo")

    # ---- USUARIOS (admin) ----
    if is_admin():
        with tab_objs[4]:
            st.subheader("Gestión de usuarios")
            st.markdown("Crea cuentas con contraseña inicial. Ellos podrán cambiarla después.")

            with st.form("create_user"):
                c1, c2 = st.columns(2)
                with c1:
                    nu_email = st.text_input("Email")
                    nu_name = st.text_input("Nombre completo")
                with c2:
                    nu_pass = st.text_input("Contraseña inicial", type="password")
                    nu_role = st.selectbox("Rol", VALID_ROLES, format_func=lambda r: ROLE_LABELS.get(r, r))
                if st.form_submit_button("Crear usuario"):
                    if not nu_email or not nu_pass or not nu_name:
                        st.error("Completa todos los campos")
                    else:
                        ok, msg = create_user(nu_email.strip(), nu_pass, nu_name.strip(), nu_role)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)

            st.markdown("---")
            st.markdown("**Usuarios existentes**")
            users = list_users()
            if users:
                for u in users:
                    cols = st.columns([3, 3, 2, 2])
                    cols[0].write(u.get("full_name") or "")
                    cols[1].write(u.get("email") or "")
                    new_role = cols[2].selectbox(
                        "Rol", VALID_ROLES,
                        index=VALID_ROLES.index(u.get("role", "profesor")) if u.get("role") in VALID_ROLES else 0,
                        key=f"role_{u['id']}",
                        format_func=lambda r: ROLE_LABELS.get(r, r),
                        label_visibility="collapsed",
                    )
                    if cols[3].button("Actualizar", key=f"upd_{u['id']}"):
                        ok, msg = update_user_role(u["id"], new_role)
                        st.toast(msg)
                        st.rerun()
            else:
                st.info("No se pudieron listar usuarios (¿falta SUPABASE_SERVICE_KEY?).")

# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
if st.session_state.user is None:
    show_login()
else:
    show_app()
