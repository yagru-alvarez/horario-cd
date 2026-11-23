"""
Static data extracted from frequency tables and previous schedules.
"""

from datetime import date, timedelta

# ---------------------------------------------------------------------------
# Weeks (S13 onwards – starting 30 Nov 2026)
# ---------------------------------------------------------------------------
WEEKS = {
    "S13": {
        "label": "S13 · 30/11 – 04/12/2026",
        "start": date(2026, 11, 30),
        "end": date(2026, 12, 4),
        "martes": date(2026, 12, 1),
        "miercoles": date(2026, 12, 2),
    },
    "S14": {
        "label": "S14 · 07/12 – 11/12/2026",
        "start": date(2026, 12, 7),
        "end": date(2026, 12, 11),
        "martes": date(2026, 12, 8),
        "miercoles": date(2026, 12, 9),
    },
    "S15": {
        "label": "S15 · 14/12 – 18/12/2026",
        "start": date(2026, 12, 14),
        "end": date(2026, 12, 18),
        "martes": date(2026, 12, 15),
        "miercoles": date(2026, 12, 16),
    },
    "S16": {
        "label": "S16 · 04/01 – 08/01/2027",
        "start": date(2027, 1, 4),
        "end": date(2027, 1, 8),
        "martes": date(2027, 1, 5),
        "miercoles": date(2027, 1, 6),
    },
    "S17": {
        "label": "S17 · 11/01 – 15/01/2027",
        "start": date(2027, 1, 11),
        "end": date(2027, 1, 15),
        "martes": date(2027, 1, 12),
        "miercoles": date(2027, 1, 13),
    },
}

# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------
GROUPS = {
    # 1er año Habana – only Tuesday
    "IDFT101": {"year": 1, "type": "Habana", "days": ["Martes"], "default_room": "S-201"},
    "IDFT102": {"year": 1, "type": "Habana", "days": ["Martes"], "default_room": "A-203"},
    # 2do año Habana – only Wednesday
    "IDFT201": {"year": 2, "type": "Habana", "days": ["Miércoles"], "default_room": "A-201"},
    "IDFT202": {"year": 2, "type": "Habana", "days": ["Miércoles"], "default_room": "A-203"},
    # 2do año Provincias – Mon-Fri (remaining weeks from S13)
    "IDFT203": {"year": 2, "type": "Provincia", "days": ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"], "default_room": "A-204"},
    "IDFT204": {"year": 2, "type": "Provincia", "days": ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"], "default_room": "A-205"},
    "IDFT205": {"year": 2, "type": "Provincia", "days": ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"], "default_room": "S-202"},
    # 3er y 4to Habana – only Wednesday
    "IDFT301": {"year": 3, "type": "Habana", "days": ["Miércoles"], "default_room": "A-204"},
    "IDFT401": {"year": 4, "type": "Habana", "days": ["Miércoles"], "default_room": "A-102"},
}

# ---------------------------------------------------------------------------
# Possible rooms (from previous schedules)
# ---------------------------------------------------------------------------
ROOMS = [
    "S-201", "S-202", "S-301", "S-302",
    "A-102", "A-201", "A-203", "A-204", "A-205", "A-206", "A-207",
    "Lab.101", "Lab.102", "Lab.104", "L-ICPC", "L-101", "L-102", "L-104",
    "Áreas deportivas", "Complejo 1",
]

# ---------------------------------------------------------------------------
# Turn times (updated morning schedule)
# ---------------------------------------------------------------------------
TURNOS = {
    1: {"hora": "9:00 - 9:55", "bloque": "mañana"},
    2: {"hora": "10:00 - 10:55", "bloque": "mañana"},
    3: {"hora": "11:00 - 11:55", "bloque": "mañana"},
    4: {"hora": "1:30 - 2:25", "bloque": "tarde"},
    5: {"hora": "2:30 - 3:25", "bloque": "tarde"},
    6: {"hora": "3:30 - 4:25", "bloque": "tarde"},
}

# ---------------------------------------------------------------------------
# Subjects + default professors (editable in the app)
# ---------------------------------------------------------------------------
SUBJECTS = {
    # 1er año
    "AL": {"name": "Álgebra", "year": 1, "default_prof": "A Yusdeny Pileta Serrano"},
    "MD1": {"name": "Matemática Discreta 1", "year": 1, "default_prof": "Frank Adivel Valero López / Aimé María Cordero Cabrera"},
    "IP1": {"name": "Intro. a la Programación 1", "year": 1, "default_prof": "Angel Fabra Torres / Felix Dariel Hernández Pérez"},
    "SN": {"name": "Seguridad Nacional", "year": 1, "default_prof": "Armando Leyva Pérez"},
    "EF1": {"name": "Educación Física 1", "year": 1, "default_prof": "Alexander Sedeño Puig"},
    "HC": {"name": "Historia de Cuba", "year": 1, "default_prof": "Yordanys Llovera López"},
    "ICI1": {"name": "Intro. Cienc. Informáticas 1", "year": 1, "default_prof": "Arturo Orellana García"},
    # 2do año
    "M1": {"name": "Matemática 1", "year": 2, "default_prof": "Frank Ernesto Cotiñas Peña / José Angel Matos Duvergel"},
    "MD2": {"name": "Matemática Discreta 2", "year": 2, "default_prof": "Frank Adivel Valero López"},
    "IP2": {"name": "Intro. a la Programación 2", "year": 2, "default_prof": "Yenisel Rodríguez Camacho"},
    "EP": {"name": "Economía Política", "year": 2, "default_prof": "José Germán Sánchez / Maily Andrea Santos Sánchez"},
    "PID1": {"name": "Proyecto de Invest. y Desarrollo 1", "year": 2, "default_prof": "Dinnay Alba Castellanos"},
    "FGO": {"name": "Fundamentos de Gestión de Organizaciones", "year": 2, "default_prof": "Leilanis Pérez Aguilar"},
    "ICI2": {"name": "Introducción a las Ciencias Informáticas II", "year": 2, "default_prof": "Melissa Ymbert Jiménez"},
    # 3er año
    "M3": {"name": "Matemática 3", "year": 3, "default_prof": "Luis Eduardo Benítez Oliva"},
    "ED2": {"name": "Estructura de Datos 2", "year": 3, "default_prof": "Sandy Núñez Padrón / Julio Emanuel Galera Adán"},
    "AC": {"name": "Arquitectura de Computadoras", "year": 3, "default_prof": "Adianis Mayra García Vieito"},
    "ECTS": {"name": "Estudios en Ciencia, Tecnología y Sociedad", "year": 3, "default_prof": "María Elina Díaz González"},
    "PID2": {"name": "Proyecto de Invest. y Desarrollo 2", "year": 3, "default_prof": ""},
    # 4to año
    "ISW2": {"name": "Ingeniería de Software 2", "year": 4, "default_prof": "Yoisbel Tabares León"},
    "IA": {"name": "Inteligencia Artificial", "year": 4, "default_prof": "Yusniel Hidalgo Delgado / Stefanni de la C. López González"},
    "PW": {"name": "Programación Web", "year": 4, "default_prof": "Yurisleidy Hernández Moya"},
    "RSI": {"name": "Redes y Seguridad Informática", "year": 4, "default_prof": "Ruth Y. Vega / Yorjendy Rodríguez"},
    "IO": {"name": "Investigación de Operaciones", "year": 4, "default_prof": "Ruth Y. Vega"},
    "PID4": {"name": "Proyecto de Invest. y Desarrollo 4", "year": 4, "default_prof": "Liuba Maria Alfonso Torres / Yamilka Gómez León"},
}

# ---------------------------------------------------------------------------
# Frequency (required turns per subject per week) – Habana
# From Frecuencia_asignaturas_por_semana_Habana_CD-2.xlsx
# ---------------------------------------------------------------------------
FREQ_HABANA = {
    1: {  # 1er año – only the day of the encounter (Martes)
        "S13": {"AL": 2, "MD1": 1, "IP1": 2, "SN": 1},          # total 6
        "S14": {"AL": 1, "MD1": 2, "IP1": 2, "EF1": 1},
        "S15": {"AL": 2, "MD1": 1, "IP1": 2, "SN": 1},
        "S16": {"AL": 1, "MD1": 2, "IP1": 2, "EF1": 1},
        "S17": {"AL": 2, "MD1": 1, "IP1": 2, "ICI1": 1},
    },
    2: {  # 2do año Habana – only Miércoles
        "S13": {"M1": 1, "IP2": 2, "MD2": 2, "EP": 1},
        "S14": {"M1": 2, "IP2": 2, "MD2": 1, "PID1": 1},
        "S15": {"M1": 1, "IP2": 2, "MD2": 2, "EP": 1},
        "S16": {"M1": 2, "IP2": 2, "MD2": 1, "ICI2": 1},
        "S17": {"M1": 1, "IP2": 2, "MD2": 2, "FGO": 1},
    },
    3: {
        "S13": {"M3": 2, "ED2": 2, "AC": 1, "ECTS": 1},
        "S14": {"M3": 2, "ED2": 2, "AC": 2},
        "S15": {"M3": 2, "ED2": 2, "AC": 2},
        "S16": {"M3": 2, "ED2": 2, "AC": 1, "PID2": 1},
        "S17": {"M3": 2, "ED2": 2, "AC": 2},
    },
    4: {
        "S13": {"ISW2": 2, "IA": 2, "PW": 1, "IO": 1},
        "S14": {"ISW2": 2, "IA": 2, "PW": 1, "PID4": 1},
        "S15": {"ISW2": 2, "IA": 2, "PW": 2},
        "S16": {"ISW2": 2, "IA": 2, "PW": 1, "IO": 1},
        "S17": {"ISW2": 2, "IA": 2, "RSI": 2},
    },
}

# ---------------------------------------------------------------------------
# Frequency for 2do Provincias (Mon-Fri) – from Frecuencia ... Provincia
# S12 already happened; remaining S13-S15 roughly (3 weeks says remaining 3 weeks)
# ---------------------------------------------------------------------------
FREQ_PROV_2DO = {
    "S13": {  # example distribution – coordinators can adjust
        "Lunes":     {"M1": 1, "IP2": 2, "MD2": 2, "ICI2": 1},
        "Martes":    {"M1": 2, "IP2": 2, "MD2": 1, "FGO": 1},
        "Miércoles": {"M1": 1, "IP2": 2, "MD2": 2, "EP": 1},
        "Jueves":    {"M1": 2, "IP2": 2, "MD2": 1, "FGO": 1},
        "Viernes":   {"M1": 1, "IP2": 2, "MD2": 2, "ICI2": 1},
    },
    "S14": {
        "Lunes":     {"M1": 2, "IP2": 2, "MD2": 1, "FGO": 1},
        "Martes":    {"M1": 1, "IP2": 2, "MD2": 2, "EP": 1},
        "Miércoles": {"M1": 2, "IP2": 2, "MD2": 1, "PID1": 1},
        "Jueves":    {"M1": 1, "IP2": 2, "MD2": 2, "EP": 1},
        "Viernes":   {"M1": 2, "IP2": 2, "MD2": 1, "FGO": 1},
    },
    "S15": {
        "Lunes":     {"M1": 1, "IP2": 2, "MD2": 2, "PID1": 1},
        "Martes":    {"M1": 2, "IP2": 2, "MD2": 1, "EP": 1},
        "Miércoles": {"M1": 1, "IP2": 2, "MD2": 2, "PID1": 1},
        "Jueves":    {"M1": 2, "IP2": 2, "MD2": 1, "EP": 1},
        "Viernes":   {"M1": 1, "IP2": 2, "MD2": 2, "PID1": 1},
    },
}

DAYS_ORDER = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]
