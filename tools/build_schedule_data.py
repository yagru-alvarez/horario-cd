"""
Genera schedule_data.json a partir de los Excel de planificación.

Uso:
    python tools/build_schedule_data.py <carpeta_con_los_xlsx>

Lee:
  - Horario_tipo_Habana_1er_CD_por_año.xlsx          (secuencias por turno, Habana)
  - Frecuencia_asignaturas_por_semana_Habana_CD.xlsx (verificación cruzada)
  - Frecuencia_asignaturas_por_semana_2do_año_Provincia_1erp.xlsx (2do año provincias, L-V)

Aplica el intercambio EF1 <-> SN en 1er año (EF corresponde a S13).
Los profesores activos (semana 12) están en STAFF_S12 más abajo.
"""
import json, re, sys, unicodedata
from pathlib import Path
from openpyxl import load_workbook

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT = Path(__file__).resolve().parent.parent / "schedule_data.json"
WEEKS = ["S13", "S14", "S15", "S16", "S17"]
DAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]


def strip(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn")


def key(s):
    s = strip(s).lower().strip()
    s = re.sub(r"\s+", " ", s)
    for rom, ar in ((" iv", " 4"), (" iii", " 3"), (" ii", " 2"), (" i", " 1")):
        if s.endswith(rom):
            s = s[: -len(rom)] + ar
            break
    return s


CODES = {
    "algebra": "AL", "matematica discreta 1": "MD1", "intro. a la programacion 1": "IP1",
    "introduccion a la programacion 1": "IP1", "seguridad nacional": "SN", "educacion fisica 1": "EF1",
    "historia de cuba": "HC", "intro. cienc. informaticas 1": "ICI1",
    "introduccion a las ciencias informaticas 1": "ICI1", "matematica 1": "M1", "matematica discreta 2": "MD2",
    "intro. a la programacion 2": "IP2", "introduccion a la programacion 2": "IP2", "economia politica": "EP",
    "proyecto de invest. y desarrollo 1": "PID1", "proyecto de investigacion y desarrollo 1": "PID1",
    "fund. de gestion de organizaciones": "FGO", "fundamentos de gestion de organizaciones": "FGO",
    "intro. cienc. informaticas 2": "ICI2", "introduccion a las ciencias informaticas 2": "ICI2",
    "matematica 3": "M3", "estructura de datos 2": "ED2", "arquitectura de computadoras": "AC",
    "est. en ciencia, tecnologia y sociedad": "ECTS", "estudios en ciencia, tecnologia y sociedad": "ECTS",
    "educacion fisica 4": "EF4", "proyecto de invest. y desarrollo 2": "PID2",
    "proyecto de investigacion y desarrollo 2": "PID2", "ingenieria de software 2": "ISW2",
    "inteligencia artificial": "IA", "programacion web": "PW", "redes y seguridad informatica": "RSI",
    "investigacion de operaciones": "IO", "proyecto de invest. y desarrollo 4": "PID4",
    "pid 4": "PID4", "matematica 2": "M2", "estructura de datos 1": "ED1", "fisica": "FIS",
    "educacion fisica 2": "EF2", "educacion fisica 3": "EF3", "gestion de proceso de negocio": "GPN",
}


def code(name):
    k = key(name)
    if k not in CODES:
        raise KeyError(f"Asignatura sin código: {name!r} -> {k!r}")
    return CODES[k]


# ---------------------------------------------------------------- tipo Habana
def parse_tipo():
    wb = load_workbook(SRC / "Horario_tipo_Habana_1er_CD_por_año.xlsx", data_only=True)
    out = {}
    for ws, year in zip(wb.worksheets, (1, 2, 3, 4)):
        cur = None
        for row in ws.iter_rows(values_only=True):
            cells = [c for c in row if c not in (None, "")]
            for c in cells:
                m = re.match(r"Semana (\d+):", str(c))
                if m:
                    cur = f"S{m.group(1)}"
                    out.setdefault(year, {})[cur] = [None] * 6
            if cur and row[1] in (1, 2, 3, 4, 5, 6):
                subj = next((c for c in row[3:8] if c not in (None, "")), None)
                if subj:
                    out[year][cur][int(row[1]) - 1] = code(subj)
    return {y: {w: s for w, s in d.items() if w in WEEKS} for y, d in out.items()}


def parse_freq_habana():
    wb = load_workbook(SRC / "Frecuencia_asignaturas_por_semana_Habana_CD.xlsx", data_only=True)
    out = {}
    for ws, year in zip(wb.worksheets, (1, 2, 3, 4)):
        hdr = None
        for r in range(1, ws.max_row + 1):
            if ws.cell(r, 3).value == "Asignatura":
                hdr = {ws.cell(r, c).value: c for c in range(4, 20) if ws.cell(r, c).value}
        for r in range(1, ws.max_row + 1):
            if ws.cell(r, 2).value in ("Presencial", "Distancia") and ws.cell(r, 3).value:
                vals = [ws.cell(r, hdr[w]).value for w in WEEKS]
                if not any(isinstance(v, (int, float)) and v for v in vals):
                    continue  # asignaturas sin turnos en S13-S17 (p. ej. optativas)
                c_ = code(ws.cell(r, 3).value)
                for w in WEEKS:
                    v = ws.cell(r, hdr[w]).value
                    if isinstance(v, (int, float)) and v:
                        out.setdefault(year, {}).setdefault(w, {})[c_] = int(v)
    return out


# ------------------------------------------------------------ provincia 2do
def parse_prov():
    wb = load_workbook(SRC / "Frecuencia_asignaturas_por_semana_2do_año_Provincia_1erp.xlsx", data_only=True)

    def grid(ws):
        g = {}
        for r in range(7, ws.max_row + 1):
            if ws.cell(r, 2).value in ("Presencial", "Distancia") and ws.cell(r, 3).value:
                c_ = code(ws.cell(r, 3).value)
                for col in range(4, 24):
                    v = ws.cell(r, col).value
                    if isinstance(v, (int, float)) and v:
                        wk = f"S{12 + (col - 4) // 5}"
                        g.setdefault(wk, {}).setdefault(DAYS[(col - 4) % 5], {})[c_] = int(v)
        return g

    master, p2 = grid(wb["Frecuencias"]), grid(wb["Frecuencias 2P"])
    notes = []
    out = {}
    for w in ("S13", "S14", "S15"):
        src = p2 if w in ("S14", "S15") else master      # 2P es la hoja coherente para el 2.º periodo
        out[w] = {d: src.get(w, {}).get(d, {}) for d in DAYS}
    # Anomalías detectadas
    if master.get("S15", {}).get("Martes") != p2.get("S15", {}).get("Martes"):
        notes.append("S15 Mar/Jue: la pestaña Frecuencias dice GPN, pero se carga EF3 (hoja Segundo Período), "
                     "por decisión del vicedecano: EF3 tiene su espacio y alterna con PID2.")
    for w in ("S13", "S14", "S15"):
        for d in DAYS:
            t = sum(out[w][d].values())
            if t != 6:
                notes.append(f"{w} {d}: suma {t} de 6 turnos (queda libre/incompleto).")
    return out, notes


# --------------------------------------------------- profesores semana 12
TOK = {"lopez": "López", "rodriguez": "Rodríguez", "hernandez": "Hernández", "perez": "Pérez", "nunez": "Núñez",
       "padron": "Padrón", "diaz": "Díaz", "garcia": "García", "gonzalez": "González", "benitez": "Benítez",
       "sanchez": "Sánchez", "jimenez": "Jiménez", "martinez": "Martínez", "leon": "León", "felix": "Félix",
       "aime": "Aimé", "maria": "María", "jose": "José", "lazaro": "Lázaro", "adan": "Adán"}


def acc(name):
    return " ".join(TOK.get(t.lower(), t) if t.lower() in TOK else t for t in name.split(" "))


S12 = {  # fuente: Horario_Semana_23-27_Nov_2026_Completo.xlsx (columna Asignaturas/Profesores)
    ("IDFT101", "IDFT102"): {
        "AL": "Yusdeny Pileta Serrano",
        "MD1": "Frank Adivel Valero Lopez / Aime Maria Cordero Cabrera",
        "IP1": "Angel Fabra Torres / Felix Dariel Hernandez Perez",
        "SN": "Armando Leyva Perez"},
    ("IDFT201", "IDFT202"): {
        "M1": "Frank Ernesto Cortiñas Peña", "MD2": "Frank Adivel Valero Lopez",
        "IP2": "Yenisel Rodriguez Camacho", "EP": "Maily Andrea Santos Sanchez",
        "PID1": "Dinnay Alba Castellanos"},
    ("IDFT203",): {
        "M1": "Robelkis Zayas Prades", "MD2": "Frank Adivel Valero Lopez",
        "IP2": "Leonides Rodriguez Martinez", "ICI2": "Jose Carlos Balmaseda Carrazana",
        "FGO": "Leilanis Perez Aguilar"},
    ("IDFT204",): {
        "M1": "Robelkis Zayas Prades", "MD2": "Frank Adivel Valero Lopez",
        "IP2": "Cristian Francisco Tamayo Frometa", "ICI2": "Yordany Ponce Alderete",
        "FGO": "Leilanis Perez Aguilar"},
    ("IDFT205",): {
        "M1": "Robelkis Zayas Prades", "MD2": "Frank Adivel Valero Lopez",
        "IP2": "Lazaro Alain Jimenez Alcantara", "ICI2": "Melissa Ymbert Jimenez",
        "FGO": "Arian Martinez Camejo"},
    ("IDFT301",): {
        "M3": "Luis Eduardo Benitez Oliva",
        "ED2": "Sandy Nunez Padron / Julio Emanuel Galera Adan",
        "ECTS": "Maria Elina Diaz Gonzalez", "AC": "Adianis Mayra Garcia Vieito"},
    ("IDFT401",): {
        "PW": "Yurisleidy Hernandez Moya",
        "IA": "Yusniel Hidalgo Delgado / Stefanni de la C. Lopez Gonzalez",
        "ISW2": "Yoisbel Tabares Leon", "RSI": "Ruth Y. Vega / Yorjendy Rodriguez"},
}
# Profesores de semanas anteriores (data.py anterior) para asignaturas NO operativas en S12.
# Solo sirven de sugerencia: la asignatura queda "sin profesor" hasta que alguien la asigne.
HINTS = {
    "EF1": ["Alexander Sedeño Puig"], "HC": ["Yordanys Llovera López"], "ICI1": ["Arturo Orellana García"],
    "IO": ["Ruth Y. Vega"], "PID4": ["Liuba Maria Alfonso Torres / Yamilka Gómez León"],
    "M1": ["José Angel Matos Duvergel"], "EP": ["José Germán Sánchez"],
}


# Ajustes de dosificación posteriores a los Excel (vicedecano). El día 9 de diciembre (S14) y el 16 (S15) de 3.er año
# cambian; los dos primeros turnos son PREDEFINIDOS y nadie puede cambiarlos ni moverlos desde la app.
OVERRIDES = {
    (3, "S14"): ["AC", "AC", "M3", "ED2", "ED2", "EF4"],     # M3 1, ED2 2, AC 2 (primero), virtual (EF4) 1
    (3, "S15"): ["ED2", "ED2", "AC", "M3", "M3", "M3"],      # M3 3, ED2 2 (primero), AC 1
}
LOCKED = {"IDFT301": {"S14": {"Miércoles": [1, 2]}, "S15": {"Miércoles": [1, 2]}}}


def build_staff():
    seed = {}
    for groups, subs in S12.items():
        for g in groups:
            seed[g] = {s: acc(p) if "ñ" not in p else acc(p) for s, p in subs.items()}
    return seed


def main():
    tipo = parse_tipo()
    freq = parse_freq_habana()
    swap = {"SN": "EF1", "EF1": "SN"}
    tipo[1] = {w: [swap.get(c, c) for c in seq] for w, seq in tipo[1].items()}

    # verificación cruzada: tipo (con swap) vs tabla de frecuencias
    problems = []
    for y in (1, 2, 3, 4):
        for w in WEEKS:
            counts = {}
            for c in tipo[y][w]:
                if c:
                    counts[c] = counts.get(c, 0) + 1
            exp = dict(freq[y][w])
            if y == 1:  # la tabla Excel trae SN/EF1 sin intercambiar
                exp = {swap.get(k, k): v for k, v in exp.items()}
            if counts != exp:
                problems.append(f"año {y} {w}: tipo={counts} frecuencia={exp}")
    for (y, w), seq in OVERRIDES.items():      # tras la verificación cruzada con los Excel
        tipo[y][w] = seq
    prov, prov_notes = parse_prov()
    data = {
        "tipo_habana": {str(y): s for y, s in tipo.items()},
        "prov2": prov,
        "staff_seed": build_staff(),
        "hints": HINTS,
        "locked": LOCKED,
        "notes": {"tipo_vs_frecuencia": problems or "coinciden en las 20 combinaciones año×semana",
                  "provincia": prov_notes, "swap": "EF1 y SN intercambiados en 1er año (EF1 = S13)",
                  "ajustes": "3er año S14 y S15 con dosificación ajustada; turnos 1-2 predefinidos"},
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("OK ->", OUT)
    print("tipo vs frecuencia:", data["notes"]["tipo_vs_frecuencia"])
    for n in prov_notes:
        print("PROV:", n)


if __name__ == "__main__":
    main()
