"""
Storage layer – Supabase when configured, otherwise SQLite local.
"""

import os
import sqlite3
from pathlib import Path
from typing import List, Dict, Optional
from dotenv import load_dotenv

load_dotenv()

USE_LOCAL = os.getenv("USE_LOCAL_DB", "true").lower() == "true"
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

DB_PATH = Path(__file__).parent / "horario_local.db"

def _sb():
    if not SUPABASE_URL or not SUPABASE_KEY:
        return None
    from supabase import create_client
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def _use_supabase() -> bool:
    return (not USE_LOCAL) and bool(SUPABASE_URL and SUPABASE_KEY)

def _init_sqlite():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            week TEXT NOT NULL,
            group_id TEXT NOT NULL,
            day TEXT NOT NULL,
            turno INTEGER NOT NULL,
            subject_code TEXT,
            room TEXT,
            professor TEXT,
            UNIQUE(week, group_id, day, turno)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS professor_overrides (
            subject_code TEXT PRIMARY KEY,
            professor TEXT
        )
    """)
    conn.commit()
    return conn

def get_assignments(week: str, group_id: Optional[str] = None) -> List[Dict]:
    if _use_supabase():
        sb = _sb()
        q = sb.table("assignments").select("*").eq("week", week)
        if group_id:
            q = q.eq("group_id", group_id)
        res = q.execute()
        return res.data or []
    conn = _init_sqlite()
    c = conn.cursor()
    if group_id:
        c.execute("SELECT week, group_id, day, turno, subject_code, room, professor FROM assignments WHERE week=? AND group_id=?", (week, group_id))
    else:
        c.execute("SELECT week, group_id, day, turno, subject_code, room, professor FROM assignments WHERE week=?", (week,))
    rows = c.fetchall()
    conn.close()
    return [{"week": r[0], "group_id": r[1], "day": r[2], "turno": r[3], "subject_code": r[4], "room": r[5], "professor": r[6]} for r in rows]

def upsert_assignment(week, group_id, day, turno, subject_code, room, professor):
    if _use_supabase():
        sb = _sb()
        sb.table("assignments").upsert({
            "week": week, "group_id": group_id, "day": day, "turno": turno,
            "subject_code": subject_code, "room": room, "professor": professor,
        }, on_conflict="week,group_id,day,turno").execute()
        return
    conn = _init_sqlite()
    c = conn.cursor()
    c.execute("""
        INSERT INTO assignments (week, group_id, day, turno, subject_code, room, professor)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(week, group_id, day, turno) DO UPDATE SET
            subject_code=excluded.subject_code, room=excluded.room, professor=excluded.professor
    """, (week, group_id, day, turno, subject_code, room, professor))
    conn.commit()
    conn.close()

def clear_group_day(week, group_id, day):
    if _use_supabase():
        sb = _sb()
        sb.table("assignments").delete().eq("week", week).eq("group_id", group_id).eq("day", day).execute()
        return
    conn = _init_sqlite()
    c = conn.cursor()
    c.execute("DELETE FROM assignments WHERE week=? AND group_id=? AND day=?", (week, group_id, day))
    conn.commit()
    conn.close()

def get_professor_override(subject_code: str) -> Optional[str]:
    if _use_supabase():
        sb = _sb()
        try:
            res = sb.table("professor_overrides").select("professor").eq("subject_code", subject_code).single().execute()
            return res.data.get("professor") if res.data else None
        except Exception:
            return None
    conn = _init_sqlite()
    c = conn.cursor()
    c.execute("SELECT professor FROM professor_overrides WHERE subject_code=?", (subject_code,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

def set_professor_override(subject_code: str, professor: str):
    if _use_supabase():
        sb = _sb()
        sb.table("professor_overrides").upsert({"subject_code": subject_code, "professor": professor}).execute()
        return
    conn = _init_sqlite()
    c = conn.cursor()
    c.execute("""
        INSERT INTO professor_overrides (subject_code, professor) VALUES (?, ?)
        ON CONFLICT(subject_code) DO UPDATE SET professor=excluded.professor
    """, (subject_code, professor))
    conn.commit()
    conn.close()

def detect_collisions(week: str) -> List[Dict]:
    assignments = get_assignments(week)
    occupancy = {}
    for a in assignments:
        if not a.get("room") or not a.get("subject_code"):
            continue
        key = (a["day"], a["turno"], a["room"])
        occupancy.setdefault(key, []).append(a)
    collisions = []
    for (day, turno, room), items in occupancy.items():
        if len(items) > 1:
            collisions.append({
                "day": day, "turno": turno, "room": room,
                "groups": [i["group_id"] for i in items],
                "subjects": [i["subject_code"] for i in items],
                "professors": [i.get("professor") for i in items],
            })
    return collisions

def room_free(week: str, day: str, turno: int, room: str, exclude_group: Optional[str] = None) -> bool:
    for a in get_assignments(week):
        if (a["day"] == day and a["turno"] == turno and a.get("room") == room
                and a.get("subject_code") and (exclude_group is None or a["group_id"] != exclude_group)):
            return False
    return True
