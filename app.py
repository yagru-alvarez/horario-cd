"""
Horario FTE · UCI — planificación de horarios por año.
Streamlit + Supabase (Auth y datos).
"""
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from zlib import crc32

import pandas as pd
import streamlit as st

import auth
import config
import db
import logic
from data import (DATA_NOTES, DAYS_ORDER, FREQ_HABANA, FREQ_PROV_2DO, GROUPS, ROOMS, STAFF_HINTS, STAFF_SEED,
                  SUBJECTS, TURNOS, WEEKS, day_label, group_active, is_locked, locked_turnos, required_for,
                  required_week, subject_label)
from export_xlsx import export_week
from preload import pick_room, preload_all, preload_week, rebuild_group_week

st.set_page_config(page_title="Horario FTE · UCI", page_icon="📅", layout="wide",
                   initial_sidebar_state="expanded")
auth.init_session()

NO_PROF = "❗ sin profesor"


def flash(msg: str):
    st.session_state["_flash"] = msg


def show_flash():
    if st.session_state.get("_flash"):
        st.toast(st.session_state.pop("_flash"))


def my_uid() -> str:
    return str(getattr(st.session_state.get("user"), "id", "") or "local")


def my_name() -> str:
    p = st.session_state.get("profile") or {}
    return p.get("full_name") or p.get("email") or "usuario"


# ---------------------------------------------------------------------------
# LOGIN
# ---------------------------------------------------------------------------
def show_login():
    st.title("📅 Horario FTE · UCI")
    st.markdown("Acceso para coordinadores, vicedecano, decana y profesores")
    if not auth.is_configured():
        st.error("Supabase no está configurado. Define `SUPABASE_URL` y `SUPABASE_KEY` en Secrets o en `.env`.")
        if st.button("Entrar en modo local (desarrollo)"):
            st.session_state.user = {"id": "local", "email": "local@dev"}
            st.session_state.profile = {"role": "vicedecano", "full_name": "Admin local", "email": "local@dev"}
            st.rerun()
        return
    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Entrar", type="primary"):
            ok, msg = auth.login(email.strip(), password)
            if ok:
                st.rerun()
            else:
                st.error(msg)


# ---------------------------------------------------------------------------
# helpers de presentación
# ---------------------------------------------------------------------------
def cell_text(a, staff) -> str:
    if not a or not a.get("subject_code"):
        return ""
    prof = logic.effective_prof(a, staff) or NO_PROF
    return f"{a['subject_code']} · {a.get('room') or 'sin local'} · {prof}"


def needed_pairs():
    """(grupo, asignatura) que se imparten entre S13 y S17."""
    out = {}
    for gid, g in GROUPS.items():
        subs = set()
        for w in WEEKS:
            if not group_active(gid, w):
                continue
            if g["type"] == "Provincia":
                for d in FREQ_PROV_2DO.get(w, {}).values():
                    subs |= set(d)
            else:
                subs |= set(FREQ_HABANA[g["year"]][w])
        out[gid] = sorted(subs)
    return out


def suggestions(gid, subj, staff):
    seen = []
    for (g, s), p in staff.items():
        if s == subj and g != gid and p not in seen:
            seen.append(p)
    return [*seen, *[h for h in STAFF_HINTS.get(subj, []) if h not in seen]]


# ---------------------------------------------------------------------------
# APP
# ---------------------------------------------------------------------------
def show_app():
    profile = st.session_state.profile or {}
    role = auth.current_role()
    sb = st.sidebar
    sb.title("📅 Horario FTE")
    sb.markdown(f"**{my_name()}**")
    sb.caption(auth.ROLE_LABELS.get(role, role))
    if config.use_supabase():
        sb.caption("💾 Datos en Supabase")
    else:
        sb.warning("Datos en SQLite local: se pierden al reiniciar la nube.")
    if not st.session_state.get("profile"):
        sb.error("No se encontró tu perfil: entras como profesor (solo lectura). Avisa al administrador.")

    if sb.button("Cerrar sesión"):
        auth.logout()
        st.rerun()
    with sb.expander("Cambiar contraseña"):
        np1 = st.text_input("Nueva contraseña", type="password", key="np1")
        np2 = st.text_input("Repetir", type="password", key="np2")
        if st.button("Actualizar contraseña"):
            if not np1 or np1 != np2:
                st.error("Las contraseñas no coinciden")
            elif len(np1) < 6:
                st.error("Mínimo 6 caracteres")
            else:
                ok, msg = auth.change_password(np1)
                (st.success if ok else st.error)(msg)

    # ---- datos (una lectura por ejecución) ----
    try:
        staff = db.get_staff()
        requests_all = db.get_requests()
    except Exception as e:  # noqa: BLE001
        st.error(f"No se pudo leer la base de datos: {e}")
        st.info("Un administrador puede revisar la pestaña **🔧 Estado** o ejecutar `supabase_schema.sql`.")
        if auth.is_admin():
            show_status_tab()
        return

    known = logic.known_professors(staff, [])
    with sb.expander("Mi nombre en el horario"):
        mine = auth.my_professor_name()
        opts = [""] + known
        sel = st.selectbox("Soy…", opts, index=opts.index(mine) if mine in opts else 0, key="me_prof",
                           format_func=lambda x: x or "— elige —")
        if st.button("Guardar") and sel != mine:
            ok, msg = auth.set_my_professor_name(sel)
            (st.success if ok else st.error)(msg)
            st.rerun()
    sb.markdown("---")

    week = sb.selectbox("Semana", list(WEEKS), format_func=lambda k: WEEKS[k]["label"], key="week_sel")
    years = auth.allowed_years()
    year_filter = sb.multiselect("Años", years, default=years)
    type_filter = sb.multiselect("Tipo", ["Habana", "Provincia"], default=["Habana", "Provincia"])
    visible_groups = [g for g, i in GROUPS.items()
                      if i["year"] in year_filter and i["type"] in type_filter and group_active(g, week)]

    if auth.can_edit():
        sb.markdown("---")
        sb.subheader("Precarga")
        if sb.button("Precargar esta semana", help="Solo rellena grupos/días vacíos; no pisa lo ya editado."):
            n = preload_week(week, only_if_empty=True)
            flash(f"{n} turnos precargados en {week}" if n else "No había nada que precargar (ya estaba lleno).")
            st.rerun()
        if auth.is_admin():
            if sb.button("Precargar S13–S17"):
                res = preload_all(list(WEEKS), only_if_empty=True)
                flash("Precarga: " + ", ".join(f"{w}: {n}" for w, n in res.items()))
                st.rerun()
            if sb.button("Cargar profesores de la semana 12", help="Solo completa los que faltan; no sobrescribe."):
                flash(f"{db.seed_staff(STAFF_SEED)} asignaciones de profesor cargadas")
                st.rerun()

    if auth.can_edit():
        with sb.expander("Rehacer un grupo desde la precarga"):
            st.caption("Reemplaza TODO lo programado de ese grupo en la semana elegida por la secuencia predefinida "
                       "(úsalo cuando cambie la dosificación).")
            opts_g = [g for g in GROUPS if auth.can_edit_group(g) and group_active(g, week)]
            g_sel = st.selectbox("Grupo", opts_g, key="rebuild_g") if opts_g else None
            sure = st.checkbox("Entiendo que se reemplaza lo actual", key="rebuild_ok")
            if st.button("Rehacer", disabled=not (g_sel and sure), key="rebuild_btn"):
                n = rebuild_group_week(g_sel, week)
                flash(f"{g_sel} · {week}: {n} turnos rehechos")
                st.rerun()

    A = db.get_assignments(week)
    A_vis = [a for a in A if a["group_id"] in visible_groups]
    show_flash()

    names = ["📋 Planificar", "📅 Vista semanal", "⚠️ Alertas", "👨‍🏫 Profesores", "🙋 Solicitudes", "📤 Exportar"]
    if auth.is_admin():
        names += ["👥 Usuarios", "🔧 Estado"]
    tabs = st.tabs(names)

    with tabs[0]:
        plan_tab(week, visible_groups, A, staff, requests_all, known)
    with tabs[1]:
        grid_tab(week, visible_groups, A, staff)
    with tabs[2]:
        alerts_tab(week, visible_groups, A, A_vis, staff, requests_all)
    with tabs[3]:
        staff_tab(visible_groups, staff)
    with tabs[4]:
        requests_tab(week, A, staff, requests_all, known)
    with tabs[5]:
        export_tab(week)
    if auth.is_admin():
        with tabs[6]:
            users_tab(known)
        with tabs[7]:
            show_status_tab()


# ---------------------------------------------------------------------------
# PLANIFICAR
# ---------------------------------------------------------------------------
def prof_options(gid, subj, staff, known, current_value=""):
    """Profesores para el selector: primero el asignado, luego sugeridos y al final el resto."""
    assigned = logic.staff_prof(staff, gid, subj)
    ordered = [assigned, *logic.split_profs(assigned), current_value,
               *[p for sug in suggestions(gid, subj, staff) for p in [sug, *logic.split_profs(sug)]], *known]
    out, seen = [], set()
    for p in ordered:
        if p and logic.norm(p) not in seen:
            seen.add(logic.norm(p))
            out.append(p)
    return out


def _upsert_slot(week, gid, day, t, subj, room, prof):
    db.upsert_assignments([{"week": week, "group_id": gid, "day": day, "turno": t,
                            "subject_code": subj, "room": room, "professor": prof}])


def on_slot_change(field, week, gid, day, t, kk, pkey):
    """Guarda al instante el turno que se acaba de tocar (asignatura, local o profesor)."""
    ss = st.session_state
    if not auth.can_edit_group(gid):
        return
    locked = is_locked(gid, week, day, t)
    if locked and field == "subject":                         # predefinido: se descarta y se relee de la BD
        k0 = kk.rsplit("_", 1)[0]
        ss[f"ver_{k0}"] = ss.get(f"ver_{k0}", 0) + 1
        return
    allrows, staff = db.get_assignments(week), db.get_staff()
    mine = [a for a in allrows if a["group_id"] == gid]
    cur = next((a for a in mine if a["day"] == day and a["turno"] == t), {})
    skey, rkey = f"s{t}_{kk}", f"r{t}_{kk}"
    k = kk.rsplit("_", 1)[0]
    subj, room = ss.get(skey) or None, ss.get(rkey) or None
    if locked:                                                # en un turno predefinido la asignatura es siempre la guardada
        subj = cur.get("subject_code")
    default = logic.staff_prof(staff, gid, subj)
    override = cur.get("professor")
    if field == "subject":
        if subj and not ss.get(f"exc_{week}_{gid}"):
            sim = [a for a in mine if not (a["day"] == day and a["turno"] == t)]
            over = logic.over_dosage([*sim, {"group_id": gid, "day": day, "turno": t, "subject_code": subj}], gid, week)
            if over:
                ss[f"ver_{k}"] = ss.get(f"ver_{k}", 0) + 1     # se deshace: los campos se releen de la BD
                c_, (n, need) = next(iter(over.items()))
                ss["_plan_err"] = (gid, f"No se cambió: {c_} quedaría con {n} turnos esta semana y le corresponden "
                                        f"{need}. Quita antes otro turno de {c_} (puede ser de otro día).")
                return
        override = None                                          # el profesor se carga desde la asignatura
        if subj and not room:                                    # y se propone un local libre
            busy = {a["room"] for a in allrows if a["day"] == day and a["turno"] == t and a.get("room")
                    and a.get("subject_code") and a["group_id"] != gid}
            room = pick_room(gid, subj, busy)
    elif field == "prof":
        val = ss.get(pkey)
        override = None if (not subj or not val or val == default) else val
    _upsert_slot(week, gid, day, t, subj, room, override)
    if field == "subject":
        ss[f"ver_{k}"] = ss.get(f"ver_{k}", 0) + 1         # relee profesor y local propuestos
    ss.pop("_plan_err", None)
    st.toast("Guardado ✓", icon="✅")


def on_move(week, gid, day, a, b, k):
    if is_locked(gid, week, day, a) or is_locked(gid, week, day, b):
        return
    rows = db.get_assignments(week, gid)
    pick = lambda t: next((x for x in rows if x["day"] == day and x["turno"] == t), {})  # noqa: E731
    ra, rb = pick(a), pick(b)
    keep = lambda r: (r.get("subject_code"), r.get("room"), r.get("professor"))          # noqa: E731
    _upsert_slot(week, gid, day, a, *keep(rb))
    _upsert_slot(week, gid, day, b, *keep(ra))
    st.session_state[f"ver_{k}"] = st.session_state.get(f"ver_{k}", 0) + 1
    st.session_state.pop("_plan_err", None)
    st.toast("Turno movido ✓", icon="✅")


def plan_tab(week, visible_groups, A, staff, requests_all, known):
    st.subheader("Planificación del horario")
    st.caption(f"{WEEKS[week]['label']} · mañana 9:00 / 10:00 / 11:00")
    if not visible_groups:
        st.warning("No hay grupos visibles con los filtros actuales (2do año Provincias no tiene encuentros en S16–S17).")
        return
    c1, c2 = st.columns(2)
    gid = c1.selectbox("Grupo", visible_groups, format_func=lambda g: f"{g} ({GROUPS[g]['type']})")
    day = c2.selectbox("Día", GROUPS[gid]["days"], format_func=lambda d: day_label(week, d))
    editable = auth.can_edit_group(gid)
    if not editable:
        st.info("Solo lectura para este grupo. Para pedir un cambio usa la pestaña **🙋 Solicitudes**.")

    cov = logic.coverage_week(A, gid, week)
    if cov:
        st.caption("Dosificación de la semana (programados / requeridos, todos los días del grupo)")
        cols = st.columns(min(len(cov), 7))
        for i, (code, (h, n)) in enumerate(cov.items()):
            cols[i % len(cols)].metric(code, f"{h}/{n}", delta="OK" if h == n else f"{h - n:+d}",
                                       delta_color="off" if h == n else "inverse")
    if week == "S13" and GROUPS[gid]["type"] == "Provincia":
        st.info("La tabla de origen suma 29 de 30 turnos esta semana en provincias: queda un turno libre.")

    current = {a["turno"]: a for a in A if a["group_id"] == gid and a["day"] == day}
    year = GROUPS[gid]["year"]
    wk_need = required_week(gid, week)
    subj_opts = [""] + [*wk_need, *[c for c, s in SUBJECTS.items() if year in s["years"] and c not in wk_need]]
    k = f"{week}_{gid}_{day}"
    kk = f"{k}_{st.session_state.get(f'ver_{k}', 0)}"   # cambia al mover/limpiar: los campos se releen de la BD

    if editable and auth.is_admin():
        st.checkbox("Permitir exceder la dosificación semanal (excepción autorizada)", key=f"exc_{week}_{gid}")
    err = st.session_state.get("_plan_err")
    if err and err[0] == gid:
        st.error(err[1])
    locks = locked_turnos(gid, week, day)
    if locks:
        st.info("🔒 Turnos " + ", ".join(str(t) for t in sorted(locks)) + " predefinidos: la asignatura no se puede "
                "cambiar ni mover. El local y el profesor sí se pueden ajustar.")
    st.caption("Cada cambio se guarda al instante. ⬆️⬇️ mueve el turno completo (asignatura, local y profesor).")

    for t in range(1, 7):
        cur = current.get(t, {})
        st.markdown(f"**Turno {t}** · {TURNOS[t]['hora']}" + ("  🔒 predefinido" if t in locks else ""))
        a, b, c, up, dn = st.columns([4, 3, 5, 1, 1])
        opts = list(subj_opts)
        if cur.get("subject_code") and cur["subject_code"] not in opts:
            opts.append(cur["subject_code"])
        default = logic.staff_prof(staff, gid, cur.get("subject_code"))
        pkey = f"p{t}_{kk}_{cur.get('subject_code') or '-'}_{crc32(default.encode()) % 10000}"
        cb = ("subject", week, gid, day, t, kk, pkey)
        a.selectbox("Asignatura", opts, key=f"s{t}_{kk}", disabled=not editable or t in locks, label_visibility="collapsed",
                    index=opts.index(cur.get("subject_code") or ""), on_change=on_slot_change, args=cb,
                    format_func=lambda x: subject_label(x) if x else "— vacío —")
        ropts = [""] + ROOMS + ([cur["room"]] if cur.get("room") and cur["room"] not in ROOMS else [])
        b.selectbox("Local", ropts, key=f"r{t}_{kk}", disabled=not editable, label_visibility="collapsed",
                    index=ropts.index(cur.get("room") or ""), on_change=on_slot_change, args=("room", *cb[1:]),
                    format_func=lambda x: x or "— sin local —")
        if cur.get("subject_code"):
            value = cur.get("professor") or default
            popts = prof_options(gid, cur["subject_code"], staff, known, value)
            c.selectbox("Profesor", popts, key=pkey, disabled=not editable, label_visibility="collapsed",
                        index=popts.index(value) if value else None, accept_new_options=True,
                        placeholder="❗ sin profesor: elige o escribe uno", on_change=on_slot_change,
                        args=("prof", *cb[1:]))
        else:
            c.selectbox("Profesor", [], key=pkey, disabled=True, label_visibility="collapsed", index=None,
                        placeholder="Elige primero la asignatura")
        up.button("⬆️", key=f"up{t}_{kk}", disabled=not editable or t == 1 or t in locks or (t - 1) in locks,
                  help="Subir turno",
                  on_click=on_move, args=(week, gid, day, t, t - 1, k))
        dn.button("⬇️", key=f"dn{t}_{kk}", disabled=not editable or t == 6 or t in locks or (t + 1) in locks,
                  help="Bajar turno",
                  on_click=on_move, args=(week, gid, day, t, t + 1, k))

    # estado del día (sobre lo guardado)
    day_rows = [a for a in A if a["day"] == day]
    msgs = []
    for a in (x for x in day_rows if x["group_id"] == gid and x.get("subject_code")):
        if logic.is_missing_prof(a, staff):
            msgs.append(f"❗ Turno {a['turno']} · {a['subject_code']}: sin profesor conocido")
    if current.get(3, {}).get("subject_code") and current[3]["subject_code"] == current.get(4, {}).get("subject_code"):
        msgs.append(f"🍽️ Los turnos 3 y 4 son {current[3]['subject_code']}: el almuerzo parte la clase")
    for c in logic.room_collisions(day_rows):
        if gid in c["groups"]:
            msgs.append(f"🏫 Turno {c['turno']}: local **{c['room']}** compartido por {', '.join(c['groups'])} "
                        f"({', '.join(c['subjects'])})")
    for c in logic.prof_conflicts(day_rows, staff):
        if gid in c["groups"]:
            msgs.append(f"👤 Turno {c['turno']}: **{c['professor']}** en {', '.join(c['subjects'])} a la vez")
    for h in logic.affectations_hit([a for a in day_rows if a["group_id"] == gid], staff, requests_all):
        msgs.append(f"🙋 Turno {h['turno']}: {h['professor']} reportó una afectación ({h['reason']})")
    if msgs:
        st.warning("\n\n".join(msgs))
    elif current:
        st.success("Sin alertas en este día")

    if editable:
        c1, c2 = st.columns([1, 3])
        ok = c2.checkbox("Confirmo limpiar este día", key=f"clr_{k}")
        if c1.button("🗑️ Limpiar día", disabled=not ok, key=f"clrb_{k}"):
            if locks:   # los turnos predefinidos se conservan
                db.upsert_assignments([{"week": week, "group_id": gid, "day": day, "turno": t, "subject_code": None,
                                        "room": None, "professor": None} for t in range(1, 7) if t not in locks])
            else:
                db.clear_group_day(week, gid, day)
            st.session_state[f"ver_{k}"] = st.session_state.get(f"ver_{k}", 0) + 1
            flash("Día limpiado")
            st.rerun()


# ---------------------------------------------------------------------------
# VISTA SEMANAL
# ---------------------------------------------------------------------------
def grid_tab(week, visible_groups, A, staff):
    st.subheader("Vista semanal por grupo")
    if not visible_groups:
        st.info("No hay grupos visibles.")
        return
    gid = st.selectbox("Grupo", visible_groups, key="grid_g", format_func=lambda g: f"{g} ({GROUPS[g]['type']})")
    mine = auth.my_professor_name()
    only_mine = st.checkbox(f"Solo mis turnos ({mine})", key="grid_mine") if mine else False
    idx = {(a["day"], a["turno"]): a for a in A if a["group_id"] == gid}
    days = GROUPS[gid]["days"]
    rows = []
    for t in range(1, 7):
        row = {"Turno": t, "Hora": TURNOS[t]["hora"]}
        for d in days:
            a = idx.get((d, t))
            txt = cell_text(a, staff)
            if only_mine and a and logic.norm(mine) not in [logic.norm(p) for p in
                                                           logic.split_profs(logic.effective_prof(a, staff))]:
                txt = ""
            row[day_label(week, d)] = txt
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
# ALERTAS
# ---------------------------------------------------------------------------
def alerts_tab(week, visible_groups, A, A_vis, staff, requests_all):
    vis = set(visible_groups)
    rc = [c for c in logic.room_collisions(A) if vis & set(c["groups"])]
    pc = [c for c in logic.prof_conflicts(A, staff) if vis & set(c["groups"])]
    lv = [v for v in logic.locked_violations(A, week) if v["group_id"] in vis]
    hits = [h for h in logic.affectations_hit(A, staff, requests_all) if h["group_id"] in vis]
    nop = [a for a in A_vis if logic.is_missing_prof(a, staff)]
    gaps = [g for g in logic.coverage_gaps(A, week) if g["group_id"] in vis]
    if lv:
        st.error("🔒 Hay turnos predefinidos que no coinciden: " + "; ".join(
            f"{v['group_id']} {day_label(week, v['day'])} turno {v['turno']} (debe ser {v['esperada']}, está {v['actual']})"
            for v in lv) + ". Usa «Rehacer un grupo desde la precarga» en la barra lateral.")
    m = st.columns(5)
    m[0].metric("Colisiones de local", len(rc))
    m[1].metric("Profesor duplicado", len(pc))
    m[2].metric("Afectaciones", len(hits))
    m[3].metric("Turnos sin profesor", len(nop))
    m[4].metric("Turnos por completar", len(gaps))

    def table(rows, title, cols):
        if rows:
            with st.expander(f"{title} ({len(rows)})", expanded=True):
                st.dataframe(pd.DataFrame(rows)[cols], hide_index=True, width="stretch")

    table([{"Día": day_label(week, c["day"]), "Turno": c["turno"], "Hora": TURNOS[c["turno"]]["hora"],
            "Local": c["room"], "Grupos": ", ".join(c["groups"]), "Asignaturas": ", ".join(c["subjects"])}
           for c in rc], "🏫 Colisiones de local", ["Día", "Turno", "Hora", "Local", "Grupos", "Asignaturas"])
    table([{"Día": day_label(week, c["day"]), "Turno": c["turno"], "Profesor": c["professor"],
            "Grupos": ", ".join(c["groups"]), "Asignaturas": ", ".join(c["subjects"])}
           for c in pc], "👤 Profesor en dos asignaturas a la vez", ["Día", "Turno", "Profesor", "Grupos", "Asignaturas"])
    table([{"Día": day_label(week, h["day"]), "Turno": h["turno"], "Grupo": h["group_id"], "Asignatura": h["subject"],
            "Profesor": h["professor"], "Motivo": h["reason"]} for h in hits],
          "🙋 Turnos que coinciden con una afectación", ["Día", "Turno", "Grupo", "Asignatura", "Profesor", "Motivo"])
    by_subj = {}
    for a in nop:
        by_subj.setdefault(a["subject_code"], set()).add(a["group_id"])
    table([{"Asignatura": subject_label(s), "Grupos": ", ".join(sorted(g)),
            "Turnos": sum(1 for a in nop if a["subject_code"] == s)} for s, g in sorted(by_subj.items())],
          "❗ Asignaturas sin profesor esta semana (se asignan en 👨‍🏫 Profesores)", ["Asignatura", "Grupos", "Turnos"])
    table([{"Grupo": g["group_id"], "Asignatura": g["subject"],
            "Programados": g["have"], "Requeridos": g["need"]} for g in gaps],
          "📊 Dosificación semanal incompleta o excedida", ["Grupo", "Asignatura", "Programados", "Requeridos"])
    if not (rc or pc or hits or nop or gaps or lv):
        st.success("✅ Todo en orden para los grupos visibles")
    if not A:
        st.info("Esta semana está vacía: usa **Precargar esta semana** en la barra lateral.")
    notes = DATA_NOTES.get("provincia", [])
    if notes:
        with st.expander("Avisos sobre los Excel de origen"):
            for n in notes:
                st.write("• " + n)
            st.write("• 1er año: EF1 y SN intercambiados respecto a la tabla (EF1 corresponde a S13).")


# ---------------------------------------------------------------------------
# PROFESORES
# ---------------------------------------------------------------------------
def staff_tab(visible_groups, staff):
    st.subheader("Profesor por grupo y asignatura")
    st.caption("Lo que pongas aquí se aplica a todas las semanas. Dejar vacío = «sin profesor conocido». "
               "Puede haber varios separados por « / ».")
    if not staff and auth.is_admin():
        st.info("Aún no hay profesores cargados: usa **Cargar profesores de la semana 12** en la barra lateral.")
    need = needed_pairs()
    rows = []
    for gid in GROUPS:
        if GROUPS[gid]["year"] not in auth.allowed_years():
            continue
        for s in need[gid]:
            p = logic.staff_prof(staff, gid, s)
            rows.append({"Grupo": gid, "Asignatura": s, "Nombre": SUBJECTS[s]["name"], "Profesor": p,
                         "Sugerido": "" if p else " / ".join(suggestions(gid, s, staff)[:2]),
                         "_edit": auth.can_edit_group(gid)})
    df = pd.DataFrame(rows)
    only_missing = st.checkbox("Mostrar solo los que no tienen profesor", value=bool((df["Profesor"] == "").any()))
    view = df[df["Profesor"] == ""] if only_missing else df
    st.metric("Sin profesor", int((df["Profesor"] == "").sum()), help="Pares grupo–asignatura sin profesor asignado")
    if view.empty:
        st.success("Todos tienen profesor asignado")
        return
    edited = st.data_editor(view.drop(columns="_edit"), hide_index=True, width="stretch", key=f"ed_{only_missing}_{st.session_state.get('ed_ver', 0)}",
                            disabled=["Grupo", "Asignatura", "Nombre", "Sugerido"] if auth.can_edit() else True)
    if auth.can_edit() and st.button("💾 Guardar profesores", type="primary"):
        changes = []
        for (i, r0), (_, r1) in zip(view.iterrows(), edited.iterrows()):
            if (r1["Profesor"] or "").strip() != (r0["Profesor"] or "").strip() and r0["_edit"]:
                changes.append({"group_id": r0["Grupo"], "subject_code": r0["Asignatura"],
                                "professor": r1["Profesor"] or ""})
        if changes:
            db.set_staff(changes)
            st.session_state["ed_ver"] = st.session_state.get("ed_ver", 0) + 1
            flash(f"{len(changes)} cambios guardados")
            st.rerun()
        else:
            st.info("No hay cambios que guardar en tus grupos.")
    if auth.can_edit():
        with st.expander("Asignar a varios grupos a la vez"):
            c1, c2 = st.columns(2)
            subj = c1.selectbox("Asignatura", sorted(SUBJECTS), format_func=subject_label, key="bulk_s")
            prof = c2.text_input("Profesor", key="bulk_p")
            targets = [g for g in GROUPS if subj in need[g] and auth.can_edit_group(g)
                       and not logic.staff_prof(staff, g, subj)]
            st.caption("Se aplicará a los grupos sin profesor: " + (", ".join(targets) or "ninguno"))
            if st.button("Asignar", disabled=not (prof.strip() and targets)):
                db.set_staff([{"group_id": g, "subject_code": subj, "professor": prof} for g in targets])
                st.session_state["ed_ver"] = st.session_state.get("ed_ver", 0) + 1
                flash(f"{subj}: {prof.strip()} asignado a {len(targets)} grupos")
                st.rerun()


# ---------------------------------------------------------------------------
# SOLICITUDES
# ---------------------------------------------------------------------------
def requests_tab(week, A, staff, requests_all, known):
    st.subheader("Afectaciones y solicitudes de cambio")
    me = auth.my_professor_name()
    if auth.is_admin() or auth.can_edit():
        who_opts = known
    else:
        who_opts = [me] if me else known
    if not me and not auth.can_edit():
        st.info("Indica quién eres en **Mi nombre en el horario** (barra lateral) para ver tus turnos.")

    c1, c2 = st.columns(2)
    with c1, st.form("aff_form", clear_on_submit=True):
        st.markdown("**🙋 Reportar una afectación**")
        st.caption("Avisa que no puedes en un día/turno; el coordinador lo verá al asignar.")
        who = st.selectbox("Profesor", who_opts, index=who_opts.index(me) if me in who_opts else 0) if who_opts \
            else st.text_input("Profesor")
        w = st.selectbox("Semana", list(WEEKS), index=list(WEEKS).index(week), format_func=lambda k: WEEKS[k]["label"])
        d = st.selectbox("Día", DAYS_ORDER, format_func=lambda x: x)
        t = st.selectbox("Turno", [0, 1, 2, 3, 4, 5, 6],
                         format_func=lambda x: "Todo el día" if x == 0 else f"Turno {x} · {TURNOS[x]['hora']}")
        note = st.text_input("Motivo")
        if st.form_submit_button("Enviar afectación") and who and note.strip():
            db.add_request(kind="afectacion", professor=who, week=w, day=d, turno=t or None, note=note.strip(),
                           created_by=my_uid(), created_by_name=my_name())
            flash("Afectación registrada")
            st.rerun()
    with c2, st.form("chg_form", clear_on_submit=True):
        st.markdown("**🔁 Solicitar cambio de un turno**")
        mine = []
        if me:
            for a in A:
                if a.get("subject_code") and logic.norm(me) in [logic.norm(p) for p in
                                                               logic.split_profs(logic.effective_prof(a, staff))]:
                    mine.append(a)
        mine.sort(key=lambda a: (DAYS_ORDER.index(a["day"]), a["turno"]))
        slot = st.selectbox("Mi turno", mine, format_func=lambda a: (
            f"{day_label(week, a['day'])} · T{a['turno']} · {a['group_id']} · {a['subject_code']}")) if mine \
            else None
        if not mine:
            st.caption(f"No tienes turnos asignados en {week} (o no has indicado tu nombre).")
        note2 = st.text_input("¿Qué cambio necesitas y por qué?")
        if st.form_submit_button("Enviar solicitud") and slot and note2.strip():
            db.add_request(kind="cambio", professor=me, week=week, day=slot["day"], turno=slot["turno"],
                           group_id=slot["group_id"], note=note2.strip(),
                           created_by=my_uid(), created_by_name=my_name())
            flash("Solicitud enviada al coordinador")
            st.rerun()

    st.markdown("---")
    st.markdown("**Solicitudes registradas**")
    mine_ids = {my_uid()}
    visible = []
    for r in requests_all:
        gy = GROUPS.get(r.get("group_id") or "", {}).get("year")
        if auth.can_edit():
            if r["kind"] == "afectacion" or gy in auth.allowed_years():
                visible.append(r)
        elif r.get("created_by") in mine_ids or (me and logic.norm(r.get("professor")) == logic.norm(me)):
            visible.append(r)
    flt = st.radio("Estado", ["abierta", "todas"], horizontal=True)
    visible = [r for r in visible if flt == "todas" or r["status"] == "abierta"]
    if not visible:
        st.caption("Nada por mostrar.")
        return
    st.dataframe(pd.DataFrame([{
        "#": r["id"], "Tipo": "Afectación" if r["kind"] == "afectacion" else "Cambio", "Profesor": r["professor"],
        "Semana": r["week"], "Día": r["day"], "Turno": r["turno"] or "todo el día", "Grupo": r["group_id"] or "",
        "Detalle": r["note"], "Estado": r["status"], "Respuesta": r.get("response") or ""} for r in visible]),
        hide_index=True, width="stretch")
    if auth.can_edit():
        with st.form("resolve_form", clear_on_submit=True):
            rid = st.selectbox("Solicitud", [r["id"] for r in visible])
            status = st.selectbox("Marcar como", ["atendida", "rechazada", "abierta"])
            resp = st.text_input("Respuesta (opcional)")
            if st.form_submit_button("Actualizar"):
                db.resolve_request(rid, status, resp, my_name())
                flash("Solicitud actualizada")
                st.rerun()
    elif me:
        st.caption("Si la afectación ya no aplica, pide al coordinador que la marque como atendida.")


# ---------------------------------------------------------------------------
# EXPORTAR / USUARIOS / ESTADO
# ---------------------------------------------------------------------------
def export_tab(week):
    st.subheader("Exportar a Excel")
    st.caption("El Excel refleja lo guardado en la base de datos, y todo cambio en Planificar se guarda al instante.")
    if st.button("📥 Generar XLSX", type="primary"):
        tmp = Path(tempfile.gettempdir()) / f"Horario_{week}_{datetime.now():%Y%m%d_%H%M}.xlsx"
        export_week(week, str(tmp))
        st.download_button("⬇️ Descargar", tmp.read_bytes(), file_name=tmp.name,
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def users_tab(known):
    st.subheader("Gestión de usuarios")
    st.markdown("Crea cuentas con contraseña inicial. Ellos podrán cambiarla después.")
    with st.form("create_user"):
        c1, c2 = st.columns(2)
        email = c1.text_input("Email")
        name = c1.text_input("Nombre completo")
        pwd = c2.text_input("Contraseña inicial", type="password")
        role = c2.selectbox("Rol", auth.VALID_ROLES, format_func=lambda r: auth.ROLE_LABELS.get(r, r))
        pname = st.selectbox("Nombre en el horario (profesores)", [""] + known, format_func=lambda x: x or "— ninguno —")
        if st.form_submit_button("Crear usuario"):
            if not email or not pwd or not name:
                st.error("Completa email, nombre y contraseña")
            else:
                ok, msg = auth.create_user(email.strip(), pwd, name.strip(), role, pname)
                (st.success if ok else st.error)(msg)
    st.markdown("---")
    users = auth.list_users()
    if not users:
        st.info("No se pudieron listar usuarios (¿falta SUPABASE_SERVICE_KEY?).")
    for u in users:
        cols = st.columns([3, 3, 2, 2])
        cols[0].write(u.get("full_name") or "")
        cols[1].write(u.get("email") or "")
        cur = u.get("role") if u.get("role") in auth.VALID_ROLES else "profesor"
        new_role = cols[2].selectbox("Rol", auth.VALID_ROLES, index=auth.VALID_ROLES.index(cur), key=f"role_{u['id']}",
                                     format_func=lambda r: auth.ROLE_LABELS.get(r, r), label_visibility="collapsed")
        if cols[3].button("Actualizar", key=f"upd_{u['id']}"):
            ok, msg = auth.update_user_role(u["id"], new_role)
            flash(msg)
            st.rerun()


def show_status_tab():
    st.subheader("Estado de la persistencia")
    st.caption("Comprueba que los datos se guardan y se leen de verdad en la base configurada.")
    if st.button("▶️ Ejecutar diagnóstico", type="primary"):
        res = db.diagnostics()
        df = pd.DataFrame(res)
        df.insert(0, "", df.pop("ok").map({True: "✅", False: "❌"}))
        st.dataframe(df, hide_index=True, width="stretch")
        if all(r["ok"] for r in res):
            st.success("Persistencia correcta: se puede leer, escribir y borrar.")
        else:
            st.error("Hay pasos fallidos. Ejecuta `supabase_schema.sql` en el SQL Editor y revisa los Secrets "
                     "(SUPABASE_URL, SUPABASE_KEY, SUPABASE_SERVICE_KEY, y USE_LOCAL_DB distinto de «true»).")


if st.session_state.user is None:
    show_login()
else:
    show_app()
