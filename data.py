"""
Datos de planificación. Las secuencias y frecuencias salen de schedule_data.json,
generado por tools/build_schedule_data.py a partir de los Excel (no se editan a mano).
"""
import json
from datetime import date, timedelta
from pathlib import Path

_J = json.loads((Path(__file__).parent / "schedule_data.json").read_text(encoding="utf-8"))

DAYS_ORDER = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]

_STARTS = {"S13": date(2026, 11, 30), "S14": date(2026, 12, 7), "S15": date(2026, 12, 14),
           "S16": date(2027, 1, 4), "S17": date(2027, 1, 11)}
WEEKS = {w: {"label": f"{w} · {s:%d/%m} – {s + timedelta(days=4):%d/%m/%Y}", "start": s}
         for w, s in _STARTS.items()}


def day_date(week: str, day: str) -> date:
    return WEEKS[week]["start"] + timedelta(days=DAYS_ORDER.index(day))


def day_label(week: str, day: str) -> str:
    return f"{day} {day_date(week, day):%d/%m}"


GROUPS = {
    "IDFT101": {"year": 1, "type": "Habana", "days": ["Martes"], "default_room": "S-201"},
    "IDFT102": {"year": 1, "type": "Habana", "days": ["Martes"], "default_room": "A-203"},
    "IDFT201": {"year": 2, "type": "Habana", "days": ["Miércoles"], "default_room": "A-201"},
    "IDFT202": {"year": 2, "type": "Habana", "days": ["Miércoles"], "default_room": "A-203"},
    "IDFT203": {"year": 2, "type": "Provincia", "days": DAYS_ORDER, "default_room": "A-204"},
    "IDFT204": {"year": 2, "type": "Provincia", "days": DAYS_ORDER, "default_room": "A-205"},
    "IDFT205": {"year": 2, "type": "Provincia", "days": DAYS_ORDER, "default_room": "S-202"},
    "IDFT301": {"year": 3, "type": "Habana", "days": ["Miércoles"], "default_room": "S-301"},
    "IDFT401": {"year": 4, "type": "Habana", "days": ["Miércoles"], "default_room": "A-102"},
}

ROOMS = ["S-201", "S-202", "S-301", "S-302", "A-102", "A-201", "A-203", "A-204", "A-205", "A-206", "A-207",
         "Lab.101", "Lab.102", "Lab.104", "L-ICPC", "L-101", "L-102", "L-104", "Áreas deportivas", "Complejo 1"]

TURNOS = {
    1: {"hora": "9:00 - 9:55", "bloque": "mañana"},
    2: {"hora": "10:00 - 10:55", "bloque": "mañana"},
    3: {"hora": "11:00 - 11:55", "bloque": "mañana"},
    4: {"hora": "1:30 - 2:25", "bloque": "tarde"},
    5: {"hora": "2:30 - 3:25", "bloque": "tarde"},
    6: {"hora": "3:30 - 4:25", "bloque": "tarde"},
}

# código: (nombre, años en que se imparte, modalidad)
_S = {
    "AL": ("Álgebra", [1], "P"), "MD1": ("Matemática Discreta 1", [1], "P"),
    "IP1": ("Intro. a la Programación 1", [1], "P"), "SN": ("Seguridad Nacional", [1], "D"),
    "EF1": ("Educación Física 1", [1], "D"), "HC": ("Historia de Cuba", [1], "D"),
    "ICI1": ("Intro. Cienc. Informáticas 1", [1], "D"),
    "M1": ("Matemática 1", [2], "P"), "MD2": ("Matemática Discreta 2", [2], "P"),
    "IP2": ("Intro. a la Programación 2", [2], "P"), "EP": ("Economía Política", [2], "D"),
    "PID1": ("Proyecto de Invest. y Desarrollo 1", [2], "D"),
    "FGO": ("Fundamentos de Gestión de Organizaciones", [2], "D"),
    "ICI2": ("Introducción a las Ciencias Informáticas 2", [2], "D"),
    "M2": ("Matemática 2", [2], "P"), "ED1": ("Estructura de Datos 1", [2], "P"), "FIS": ("Física", [2], "P"),
    "EF2": ("Educación Física 2", [2], "D"), "EF3": ("Educación Física 3", [2], "D"),
    "GPN": ("Gestión de Proceso de Negocio", [2], "D"),
    "PID2": ("Proyecto de Invest. y Desarrollo 2", [2, 3], "D"),
    "M3": ("Matemática 3", [3], "P"), "ED2": ("Estructura de Datos 2", [3], "P"),
    "AC": ("Arquitectura de Computadoras", [3], "P"),
    "ECTS": ("Estudios en Ciencia, Tecnología y Sociedad", [3], "D"), "EF4": ("Educación Física 4", [3], "D"),
    "ISW2": ("Ingeniería de Software 2", [4], "P"), "IA": ("Inteligencia Artificial", [4], "P"),
    "PW": ("Programación Web", [4], "P"), "RSI": ("Redes y Seguridad Informática", [4], "D"),
    "IO": ("Investigación de Operaciones", [4], "D"), "PID4": ("Proyecto de Invest. y Desarrollo 4", [4], "D"),
}
SUBJECTS = {c: {"name": n, "year": ys[0], "years": ys, "modalidad": "Presencial" if m == "P" else "Distancia"}
            for c, (n, ys, m) in _S.items()}

# Secuencia por turno del horario tipo (Habana). 1er año ya con EF1 <-> SN intercambiados.
TIPO_HABANA = {int(y): s for y, s in _J["tipo_habana"].items()}

# Turnos requeridos por asignatura y semana (derivados de la secuencia tipo)
FREQ_HABANA = {y: {w: {c: seq.count(c) for c in dict.fromkeys(x for x in seq if x)}
                   for w, seq in ws.items()} for y, ws in TIPO_HABANA.items()}

# 2do año Provincias: {semana: {día: {asignatura: turnos}}}. Solo S13-S15 (S16/S17 sin encuentro).
FREQ_PROV_2DO = _J["prov2"]

STAFF_SEED = _J["staff_seed"]        # {grupo: {asignatura: profesor}} tomado de la semana 12
STAFF_HINTS = _J["hints"]            # sugerencias de semanas anteriores (no cuentan como asignados)
DATA_NOTES = _J["notes"]


def group_active(gid: str, week: str) -> bool:
    g = GROUPS[gid]
    return not (g["type"] == "Provincia" and week not in FREQ_PROV_2DO)


def required_for(gid: str, week: str, day: str) -> dict:
    g = GROUPS[gid]
    if not group_active(gid, week) or day not in g["days"]:
        return {}
    if g["type"] == "Provincia":
        return FREQ_PROV_2DO.get(week, {}).get(day, {})
    return FREQ_HABANA.get(g["year"], {}).get(week, {})


LOCKED = _J.get("locked", {})   # {grupo: {semana: {día: [turnos predefinidos]}}}


def locked_turnos(gid: str, week: str, day: str) -> set:
    return set(LOCKED.get(gid, {}).get(week, {}).get(day, []))


def is_locked(gid: str, week: str, day: str, turno: int) -> bool:
    return turno in locked_turnos(gid, week, day)


def required_week(gid: str, week: str) -> dict:
    """Turnos que le corresponden a cada asignatura en toda la semana del grupo (dosificación semanal)."""
    tot: dict = {}
    for d in GROUPS[gid]["days"]:
        for c, n in required_for(gid, week, d).items():
            tot[c] = tot.get(c, 0) + n
    return tot


def subject_label(code: str) -> str:
    return f"{code} – {SUBJECTS[code]['name']}" if code in SUBJECTS else (code or "")
