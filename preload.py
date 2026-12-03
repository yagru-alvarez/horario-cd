"""
Precarga del horario a largo plazo (S13–S17).

- Habana: secuencia del horario tipo (1er año con EF1/SN ya intercambiados).
- 2do año Provincias (L–V): se reparten los turnos requeridos de cada día en la secuencia habitual
  (dobles seguidos en mañana/tarde); IDFT204 invierte mañana/tarde para no coincidir en laboratorio.
- Si el turno 3 y el 4 coinciden en asignatura (partiría la clase el almuerzo), se reordena el día
  conservando la dosificación.
- Locales: se intenta el local por defecto del grupo y, si está ocupado en ese turno, el siguiente libre.
- No toca grupos que ya tengan asignaturas esa semana (nunca pisa lo que editó un coordinador).
- El profesor NO se copia al turno: se resuelve desde la tabla `staff`; así, asignar un profesor
  a una asignatura sin profesor se propaga a todas las semanas.
"""
from itertools import permutations
from typing import Dict, List, Optional

from data import FREQ_PROV_2DO, GROUPS, SUBJECTS, TIPO_HABANA, group_active, locked_turnos
from db import get_assignments, upsert_assignments

LAB_SUBJECTS = {"IP2", "ED1", "ED2"}
LAB_PREF = {"IDFT201": "Lab.104", "IDFT202": "Lab.104", "IDFT203": "Lab.101", "IDFT204": "Lab.101",
            "IDFT205": "Lab.102", "IDFT301": "L-101"}
LABS = ["Lab.101", "Lab.102", "Lab.104", "L-101", "L-102"]
CLASSROOMS = ["A-201", "A-203", "A-204", "A-205", "A-102", "S-201", "S-202", "S-301", "S-302"]


def swap_halves(seq: List[Optional[str]]) -> List[Optional[str]]:
    return seq[3:] + seq[:3]


def avoid_lunch_split(seq: List[Optional[str]]) -> List[Optional[str]]:
    """Si el turno 3 y el 4 son la misma asignatura (la clase quedaría partida por el almuerzo),
    reordena los turnos del día SIN cambiar cuántos turnos tiene cada asignatura (dosificación).
    Entre las ordenaciones válidas elige la que menos dobles separe y menos cambie respecto al original."""
    if not (seq[2] and seq[2] == seq[3]):
        return seq

    def split_doubles(q):
        n = 0
        for c in {x for x in q if x}:
            pos = [i for i, x in enumerate(q) if x == c]
            if len(pos) == 2 and pos[1] - pos[0] != 1:
                n += 1
        return n

    best, best_key = seq, None
    for q in set(permutations(seq)):
        if q[2] and q[2] == q[3]:
            continue
        # desempate: si hay que partir una asignatura, que sea en los turnos 3 y 6 (como en el horario tipo)
        tidy = 0 if all(q[2] == c and q[5] == c for c in {x for x in q if x and q.count(x) == 2
                                                           and abs(q.index(x) - (5 - q[::-1].index(x))) != 1}) else 1
        key = (split_doubles(q), sum(a != b for a, b in zip(q, seq)), tidy, q)
        if best_key is None or key < best_key:
            best, best_key = list(q), key
    return best


def day_sequence(counts: Dict[str, int]) -> List[Optional[str]]:
    """Reparte los turnos de un día en 6 posiciones: dobles seguidos (1-2 y 4-5), sencillos en 3 y 6."""
    doubles = sorted((c for c, n in counts.items() if n >= 2), key=lambda c: (c not in LAB_SUBJECTS, c))
    singles = [c for c, n in counts.items() if n == 1]
    seq: List[Optional[str]] = [None] * 6
    if len(doubles) >= 3:
        pairs, spots = [(0, 1), (2, 3), (4, 5)], []
    else:
        pairs, spots = [(0, 1), (3, 4)], [2, 5]
    for c, (i, j) in zip(doubles, pairs):
        seq[i] = seq[j] = c
    free = [i for i in (spots + [k for k in range(6) if k not in spots]) if seq[i] is None]
    for c, i in zip(singles, free):
        seq[i] = c
    return seq


def sequence_for(gid: str, week: str, day: str) -> List[Optional[str]]:
    g = GROUPS[gid]
    if g["type"] == "Provincia":
        seq = day_sequence(FREQ_PROV_2DO.get(week, {}).get(day, {}))
        seq = swap_halves(seq) if gid == "IDFT204" else seq
    else:
        seq = list(TIPO_HABANA[g["year"]][week])
        seq = swap_halves(seq) if gid == "IDFT202" else seq
    # con turnos predefinidos la secuencia ya viene fijada: no se reordena
    if any(locked_turnos(gid, week, d) for d in g["days"]):
        return seq
    return avoid_lunch_split(seq)


def pick_room(gid: str, subj: str, occupied: set) -> str:
    default = GROUPS[gid]["default_room"]
    if subj in LAB_SUBJECTS:
        cands = [LAB_PREF.get(gid)] + LABS
    else:
        cands = [default] + CLASSROOMS
    for r in cands:
        if r and r not in occupied:
            return r
    return cands[0] or default


def build_rows(week: str, only_if_empty: bool = True, existing: Optional[List[Dict]] = None,
               only_group: Optional[str] = None) -> List[Dict]:
    existing = existing if existing is not None else get_assignments(week)
    filled = {a["group_id"] for a in existing if a.get("subject_code")}   # grupos que ya tienen turnos esta semana
    occupied: Dict[tuple, set] = {}
    for a in existing:
        if only_group and a["group_id"] == only_group:      # lo que se va a reemplazar no ocupa locales
            continue
        if a.get("room") and a.get("subject_code") and (not only_if_empty or a["group_id"] in filled):
            occupied.setdefault((a["day"], a["turno"]), set()).add(a["room"])
    rows = []
    for gid, g in GROUPS.items():
        if not group_active(gid, week) or (only_group and gid != only_group):
            continue
        if only_if_empty and gid in filled:   # dosificación semanal: no se repuebla lo que un coordinador movió o vació
            continue
        for day in g["days"]:
            seq = sequence_for(gid, week, day)
            if not any(seq):
                continue
            for t, code in enumerate(seq, 1):
                room = None
                if code:
                    room = pick_room(gid, code, occupied.get((day, t), set()))
                    occupied.setdefault((day, t), set()).add(room)
                rows.append({"week": week, "group_id": gid, "day": day, "turno": t,
                             "subject_code": code, "room": room, "professor": None})
    return rows


def preload_week(week: str, only_if_empty: bool = True) -> int:
    rows = build_rows(week, only_if_empty)
    upsert_assignments(rows)
    return sum(1 for r in rows if r["subject_code"])


def preload_all(weeks: List[str], only_if_empty: bool = True) -> Dict[str, int]:
    return {w: preload_week(w, only_if_empty) for w in weeks}


def rebuild_group_week(gid: str, week: str) -> int:
    """Reemplaza TODO lo programado de un grupo en una semana por la secuencia de la precarga."""
    rows = build_rows(week, only_if_empty=False, only_group=gid)
    upsert_assignments(rows)
    return sum(1 for r in rows if r["subject_code"])
