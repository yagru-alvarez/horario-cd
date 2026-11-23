"""
Precarga de secuencias del Horario tipo + frecuencias para S13–S17.
Los coordinadores pueden luego mover turnos libremente.
"""

from data import GROUPS, SUBJECTS
from db import upsert_assignment, get_assignments, clear_group_day

# Mapeo nombre completo -> código
NAME_TO_CODE = {
    "Álgebra": "AL",
    "Matemática Discreta 1": "MD1",
    "Intro. a la Programación 1": "IP1",
    "Seguridad Nacional": "SN",
    "Educación Física 1": "EF1",
    "Intro. Cienc. Informáticas 1": "ICI1",
    "Historia de Cuba": "HC",
    "Matemática 1": "M1",
    "Matemática Discreta 2": "MD2",
    "Intro. a la Programación 2": "IP2",
    "Economía Política": "EP",
    "Proyecto de Invest. y Desarrollo 1": "PID1",
    "Matemática 3": "M3",
    "Estructura de Datos 2": "ED2",
    "Arquitectura de Computadoras": "AC",
    "Estudios en Ciencia, Tecnología y Sociedad": "ECTS",
    "Educación Física 4": "EF4",
    "Proyecto de Invest. y Desarrollo 2": "PID2",
    "Ingeniería de Software 2": "ISW2",
    "Inteligencia Artificial": "IA",
    "Programación Web": "PW",
    "Redes y Seguridad Informática": "RSI",
    "Investigación de Operaciones": "IO",
    "Proyecto de Invest. y Desarrollo 4": "PID4",
}

# Secuencias exactas del Horario tipo (turno 1..6)
# Solo el día de encuentro para Habana
TIPO_HABANA = {
    1: {  # 1er año – Martes
        "S13": ["IP1", "IP1", "SN", "AL", "AL", "MD1"],
        "S14": ["MD1", "MD1", "AL", "IP1", "IP1", "EF1"],
        "S15": ["IP1", "IP1", "SN", "AL", "AL", "MD1"],
        "S16": ["MD1", "MD1", "AL", "IP1", "IP1", "EF1"],
        "S17": ["IP1", "IP1", "ICI1", "AL", "AL", "MD1"],
    },
    2: {  # 2do Habana – Miércoles
        "S13": ["MD2", "MD2", "EP", "IP2", "IP2", "M1"],
        "S14": ["M1", "M1", "MD2", "IP2", "IP2", "PID1"],
        "S15": ["MD2", "MD2", "EP", "IP2", "IP2", "M1"],
        "S16": ["M1", "M1", "MD2", "IP2", "IP2", "PID1"],  # approx from pattern
        "S17": ["MD2", "MD2", "EP", "IP2", "IP2", "M1"],
    },
    3: {  # 3er – Miércoles
        "S13": ["ED2", "ED2", "AC", "AC", "M3", "M3"],
        "S14": ["M3", "M3", "AC", "ED2", "ED2", "EF4"],  # from tipo pattern
        "S15": ["AC", "AC", "M3", "M3", "ED2", "ED2"],
        "S16": ["M3", "M3", "AC", "ED2", "ED2", "PID2"],
        "S17": ["ED2", "ED2", "AC", "AC", "M3", "M3"],
    },
    4: {  # 4to – Miércoles
        "S13": ["IA", "IA", "IO", "ISW2", "ISW2", "PW"],
        "S14": ["ISW2", "ISW2", "PW", "IA", "IA", "PID4"],
        "S15": ["PW", "PW", "ISW2", "ISW2", "IA", "IA"],
        "S16": ["ISW2", "ISW2", "PW", "IA", "IA", "IO"],
        "S17": ["ISW2", "ISW2", "IA", "IA", "RSI", "RSI"],
    },
}

# Locales por defecto por grupo (de horarios anteriores)
DEFAULT_ROOMS = {
    "IDFT101": "S-201",
    "IDFT102": "A-203",
    "IDFT201": "A-201",
    "IDFT202": "A-203",
    "IDFT203": "A-204",
    "IDFT204": "A-205",
    "IDFT205": "S-202",
    "IDFT301": "A-204",
    "IDFT401": "A-102",
}


def preload_week(week: str, only_if_empty: bool = True) -> int:
    """
    Precarga la secuencia del horario tipo para la semana dada.
    Si only_if_empty=True, no sobrescribe asignaciones ya existentes.
    Returns number of slots written.
    """
    existing = get_assignments(week)
    if only_if_empty and existing:
        return 0

    written = 0
    for gid, ginfo in GROUPS.items():
        year = ginfo["year"]
        if ginfo["type"] == "Provincia":
            # Provincias 2do: se dejan para que el coordinador las complete
            # (la dosificación diaria está en FREQ_PROV_2DO)
            continue

        seq = TIPO_HABANA.get(year, {}).get(week)
        if not seq:
            continue

        day = ginfo["days"][0]  # Martes o Miércoles
        room = DEFAULT_ROOMS.get(gid, "")

        for t, code in enumerate(seq, 1):
            if not code:
                continue
            prof = SUBJECTS.get(code, {}).get("default_prof", "")
            upsert_assignment(
                week=week,
                group_id=gid,
                day=day,
                turno=t,
                subject_code=code,
                room=room,
                professor=prof,
            )
            written += 1

    return written


def preload_all_remaining(only_if_empty: bool = True) -> dict:
    """Precarga S13 a S17. Returns {week: slots_written}."""
    result = {}
    for week in ["S13", "S14", "S15", "S16", "S17"]:
        result[week] = preload_week(week, only_if_empty=only_if_empty)
    return result
