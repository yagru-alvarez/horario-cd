"""
Capa de persistencia. Supabase (producción) o SQLite local (desarrollo).

Las funciones de negocio se escriben una sola vez sobre cinco operaciones genéricas
(select / upsert / insert / update / delete) implementadas para ambos backends.

Cliente de Supabase: si existe SUPABASE_SERVICE_KEY se usa un cliente de servicio (solo en el
servidor de Streamlit; nunca llega al navegador). Sin ella se usa el cliente con la sesión del
usuario. Las claves anon sin sesión NO sirven: con RLS, 'anon' no puede leer ni escribir.
"""
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

import config

try:
    import streamlit as st
except ImportError:
    st = None

DB_PATH = Path(__file__).parent / "horario_local.db"

COLUMNS = {
    "assignments": ["week", "group_id", "day", "turno", "subject_code", "room", "professor"],
    "staff": ["group_id", "subject_code", "professor"],
    "requests": ["id", "kind", "professor", "week", "day", "turno", "group_id", "note", "status",
                 "created_by", "created_by_name", "created_at", "response", "resolved_by"],
}

_SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, week TEXT NOT NULL, group_id TEXT NOT NULL, day TEXT NOT NULL,
    turno INTEGER NOT NULL, subject_code TEXT, room TEXT, professor TEXT,
    UNIQUE(week, group_id, day, turno));
CREATE TABLE IF NOT EXISTS staff (
    group_id TEXT NOT NULL DEFAULT '*', subject_code TEXT NOT NULL, professor TEXT NOT NULL,
    PRIMARY KEY (group_id, subject_code));
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, professor TEXT, week TEXT, day TEXT,
    turno INTEGER, group_id TEXT, note TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'abierta',
    created_by TEXT, created_by_name TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    response TEXT, resolved_by TEXT);
"""


# --------------------------------------------------------------------------- backends
def _sqlite():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SQLITE_DDL)
    return conn


def _service_client():
    from supabase import create_client
    return create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)


if st is not None:
    _service_client = st.cache_resource(_service_client)


def sb_client():
    """Cliente con permisos de lectura/escritura sobre las tablas del horario."""
    if config.SUPABASE_SERVICE_KEY:
        return _service_client()
    c = st.session_state.get("sb_client") if st is not None else None
    if c is None:
        from supabase import create_client
        c = create_client(config.SUPABASE_URL, config.SUPABASE_ANON_KEY)
    return c


def select(table: str, **eq) -> List[Dict]:
    if config.use_supabase():
        q = sb_client().table(table).select("*")
        for k, v in eq.items():
            q = q.eq(k, v)
        return q.limit(5000).execute().data or []
    with _sqlite() as conn:
        where = " AND ".join(f"{k}=?" for k in eq) or "1=1"
        cols = ", ".join(COLUMNS[table])
        return [dict(r) for r in conn.execute(f"SELECT {cols} FROM {table} WHERE {where}", list(eq.values()))]


def upsert(table: str, rows: List[Dict], conflict: List[str]):
    if not rows:
        return
    cols = [c for c in COLUMNS[table] if c != "id" and c in rows[0]]
    rows = [{c: r.get(c) for c in cols} for r in rows]
    if config.use_supabase():
        sb_client().table(table).upsert(rows, on_conflict=",".join(conflict)).execute()
        return
    upd = ", ".join(f"{c}=excluded.{c}" for c in cols if c not in conflict)
    sql = (f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) "
           f"ON CONFLICT({', '.join(conflict)}) DO UPDATE SET {upd}")
    with _sqlite() as conn:
        conn.executemany(sql, [[r[c] for c in cols] for r in rows])


def insert(table: str, row: Dict):
    cols = [c for c in COLUMNS[table] if c not in ("id", "created_at") and c in row]
    if config.use_supabase():
        sb_client().table(table).insert({c: row[c] for c in cols}).execute()
        return
    with _sqlite() as conn:
        conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                     [row[c] for c in cols])


def update(table: str, values: Dict, **eq):
    if config.use_supabase():
        q = sb_client().table(table).update(values)
        for k, v in eq.items():
            q = q.eq(k, v)
        q.execute()
        return
    with _sqlite() as conn:
        conn.execute(f"UPDATE {table} SET {', '.join(f'{k}=?' for k in values)} "
                     f"WHERE {' AND '.join(f'{k}=?' for k in eq)}", [*values.values(), *eq.values()])


def delete(table: str, **eq):
    if config.use_supabase():
        q = sb_client().table(table).delete()
        for k, v in eq.items():
            q = q.eq(k, v)
        q.execute()
        return
    with _sqlite() as conn:
        conn.execute(f"DELETE FROM {table} WHERE {' AND '.join(f'{k}=?' for k in eq)}", list(eq.values()))


# --------------------------------------------------------------------------- negocio
def get_assignments(week: str, group_id: Optional[str] = None) -> List[Dict]:
    f = {"week": week, **({"group_id": group_id} if group_id else {})}
    return select("assignments", **f)


def save_day(week: str, group_id: str, day: str, slots: Dict[int, Dict]):
    """Guarda los 6 turnos de un grupo/día en una sola operación."""
    upsert("assignments", [
        {"week": week, "group_id": group_id, "day": day, "turno": t,
         "subject_code": d.get("subject_code"), "room": d.get("room"), "professor": d.get("professor")}
        for t, d in slots.items()], ["week", "group_id", "day", "turno"])


def upsert_assignments(rows: List[Dict]):
    upsert("assignments", rows, ["week", "group_id", "day", "turno"])


def clear_group_day(week: str, group_id: str, day: str):
    delete("assignments", week=week, group_id=group_id, day=day)


def get_staff() -> Dict[tuple, str]:
    return {(r["group_id"], r["subject_code"]): r["professor"] for r in select("staff") if r.get("professor")}


def set_staff(entries: List[Dict]):
    """entries: [{group_id, subject_code, professor}]; professor vacío = quitar asignación."""
    keep = [e for e in entries if (e.get("professor") or "").strip()]
    for e in entries:
        if not (e.get("professor") or "").strip():
            delete("staff", group_id=e["group_id"], subject_code=e["subject_code"])
    upsert("staff", [{**e, "professor": e["professor"].strip()} for e in keep], ["group_id", "subject_code"])


def seed_staff(seed: Dict[str, Dict[str, str]], overwrite: bool = False) -> int:
    cur = get_staff()
    rows = [{"group_id": g, "subject_code": s, "professor": p}
            for g, subs in seed.items() for s, p in subs.items() if overwrite or (g, s) not in cur]
    upsert("staff", rows, ["group_id", "subject_code"])
    return len(rows)


def add_request(**row):
    insert("requests", {"status": "abierta", **row})


def get_requests(**eq) -> List[Dict]:
    return sorted(select("requests", **eq), key=lambda r: -(r.get("id") or 0))


def resolve_request(req_id: int, status: str, response: str, by: str):
    update("requests", {"status": status, "response": response, "resolved_by": by}, id=req_id)


# --------------------------------------------------------------------------- diagnóstico
def diagnostics() -> List[Dict]:
    """Comprueba conexión, tablas y un ciclo escribir→leer→borrar. Devuelve filas {paso, ok, detalle}."""
    out = []

    def step(name, fn):
        try:
            res = fn()
            out.append({"paso": name, "ok": True, "detalle": str(res) if res is not None else ""})
            return True
        except Exception as e:  # noqa: BLE001 - se muestra al administrador
            out.append({"paso": name, "ok": False, "detalle": f"{type(e).__name__}: {e}"[:300]})
            return False

    out.append({"paso": "Backend", "ok": config.use_supabase(),
                "detalle": config.backend_name() + (" (los datos se PIERDEN al reiniciar Streamlit Cloud)"
                                                   if not config.use_supabase() else "")})
    out.append({"paso": "Claves", "ok": bool(config.SUPABASE_SERVICE_KEY or config.SUPABASE_ANON_KEY),
                "detalle": f"URL={'sí' if config.SUPABASE_URL else 'NO'} · anon={'sí' if config.SUPABASE_ANON_KEY else 'NO'}"
                           f" · service_role={'sí' if config.SUPABASE_SERVICE_KEY else 'NO'}"})
    for t in COLUMNS:
        step(f"Leer tabla {t}", lambda t=t: f"{len(select(t))} filas")
    probe = {"week": "_TEST", "group_id": "_T", "day": "Lunes", "turno": 1, "subject_code": "X", "room": None,
             "professor": None}
    def reread():
        if not select("assignments", week="_TEST"):
            raise RuntimeError("la fila se escribió pero no se puede leer: la RLS bloquea la lectura")
        return "OK"

    if step("Escribir fila de prueba", lambda: upsert("assignments", [probe], ["week", "group_id", "day", "turno"])):
        step("Releer fila de prueba", reread)
        step("Borrar fila de prueba", lambda: delete("assignments", week="_TEST"))
    return out
