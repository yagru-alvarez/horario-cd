"""Lógica pura de horarios (sin Streamlit ni base de datos): fácil de probar."""
import re
import unicodedata
from typing import Dict, List, Optional

from data import GROUPS, LOCKED, STAFF_HINTS, SUBJECTS, TIPO_HABANA, WEEKS, group_active, required_week


def norm(s: Optional[str]) -> str:
    s = unicodedata.normalize("NFD", s or "")
    return re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip().lower()


def split_profs(s: Optional[str]) -> List[str]:
    return [p.strip() for p in re.split(r"\s*/\s*|\s*;\s*", s or "") if p.strip()]


def staff_prof(staff: Dict, gid: str, subj: Optional[str]) -> str:
    """Profesor asignado a (grupo, asignatura); '*' = todos los grupos."""
    if not subj:
        return ""
    return staff.get((gid, subj)) or staff.get(("*", subj)) or ""


def effective_prof(a: Dict, staff: Dict) -> str:
    """Profesor puntual del turno (sustitución) o, si no hay, el asignado a la asignatura."""
    return a.get("professor") or staff_prof(staff, a["group_id"], a.get("subject_code"))


def is_missing_prof(a: Dict, staff: Dict) -> bool:
    return bool(a.get("subject_code")) and not effective_prof(a, staff)


def _slot_key(a):
    return (a["day"], a["turno"])


def room_collisions(assignments: List[Dict]) -> List[Dict]:
    """Mismo local, día y turno con asignaturas distintas. Misma asignatura = clase conjunta (no es colisión)."""
    occ: Dict[tuple, List[Dict]] = {}
    for a in assignments:
        if a.get("room") and a.get("subject_code"):
            occ.setdefault((*_slot_key(a), a["room"]), []).append(a)
    out = []
    for (day, turno, room), items in occ.items():
        if len({i["subject_code"] for i in items}) > 1:
            out.append({"day": day, "turno": turno, "room": room,
                        "groups": [i["group_id"] for i in items],
                        "subjects": [i["subject_code"] for i in items]})
    return sorted(out, key=lambda c: (c["day"], c["turno"]))


def prof_conflicts(assignments: List[Dict], staff: Dict) -> List[Dict]:
    """Un mismo profesor en dos asignaturas distintas a la misma hora (misma asignatura = clase conjunta)."""
    occ: Dict[tuple, List[Dict]] = {}
    for a in assignments:
        if not a.get("subject_code"):
            continue
        for p in split_profs(effective_prof(a, staff)):
            occ.setdefault((*_slot_key(a), norm(p)), []).append({**a, "_p": p})
    out = []
    for (day, turno, _), items in occ.items():
        if len({i["subject_code"] for i in items}) > 1:
            out.append({"day": day, "turno": turno, "professor": items[0]["_p"],
                        "groups": [i["group_id"] for i in items],
                        "subjects": [i["subject_code"] for i in items]})
    return sorted(out, key=lambda c: (c["day"], c["turno"]))


def affectations_hit(assignments: List[Dict], staff: Dict, requests: List[Dict]) -> List[Dict]:
    """Turnos asignados a un profesor que reportó una afectación abierta en ese día/turno."""
    aff = [r for r in requests if r.get("kind") == "afectacion" and r.get("status") == "abierta"]
    out = []
    for a in assignments:
        if not a.get("subject_code"):
            continue
        names = {norm(p) for p in split_profs(effective_prof(a, staff))}
        for r in aff:
            if (norm(r.get("professor")) in names and r.get("week") == a["week"]
                    and r.get("day") == a["day"] and r.get("turno") in (None, 0, a["turno"])):
                out.append({"day": a["day"], "turno": a["turno"], "group_id": a["group_id"],
                            "subject": a["subject_code"], "professor": r["professor"],
                            "reason": r.get("note", "")})
    return out


def coverage_week(assignments: List[Dict], gid: str, week: str) -> Dict[str, tuple]:
    """{asignatura: (programados, requeridos)} para todo el grupo en la semana."""
    need = required_week(gid, week)
    have: Dict[str, int] = {}
    for a in assignments:
        if a["group_id"] == gid and a.get("subject_code"):
            have[a["subject_code"]] = have.get(a["subject_code"], 0) + 1
    return {c: (have.get(c, 0), need.get(c, 0)) for c in dict.fromkeys([*need, *have])}


def over_dosage(assignments: List[Dict], gid: str, week: str) -> Dict[str, tuple]:
    """Asignaturas del grupo con más turnos en la semana de los que le corresponden: {código: (tiene, necesita)}."""
    if not required_week(gid, week):
        return {}
    return {c: (h, n) for c, (h, n) in coverage_week(assignments, gid, week).items() if h > n}


def coverage_gaps(assignments: List[Dict], week: str) -> List[Dict]:
    """Grupos donde lo programado en la semana no coincide con la dosificación semanal."""
    out = []
    for gid in GROUPS:
        if not required_week(gid, week):
            continue
        for c, (h, n) in coverage_week(assignments, gid, week).items():
            if h != n:
                out.append({"group_id": gid, "subject": c, "have": h, "need": n})
    return out


def locked_violations(assignments: List[Dict], week: str) -> List[Dict]:
    """Turnos predefinidos cuya asignatura no coincide con la fijada (no deberían poder cambiarse)."""
    idx = {(a["group_id"], a["day"], a["turno"]): a for a in assignments}
    out = []
    for gid, weeks in LOCKED.items():
        for day, turnos in weeks.get(week, {}).items():
            for t in turnos:
                want = TIPO_HABANA[GROUPS[gid]["year"]][week][t - 1]
                got = (idx.get((gid, day, t)) or {}).get("subject_code")
                if got != want:
                    out.append({"group_id": gid, "day": day, "turno": t, "esperada": want, "actual": got or "—"})
    return out


def known_professors(staff: Dict, assignments: List[Dict]) -> List[str]:
    names = {}
    for v in staff.values():
        for p in split_profs(v):
            names.setdefault(norm(p), p)
    for a in assignments:
        for p in split_profs(a.get("professor")):
            names.setdefault(norm(p), p)
    return sorted(names.values(), key=norm)


def suggest_profs(gid: str, subj: str, staff: Dict) -> List[str]:
    """Profesores de la misma asignatura en otros grupos y, al final, los de semanas anteriores."""
    seen: List[str] = []
    for (g, s_), p in staff.items():
        if s_ == subj and g != gid and p not in seen:
            seen.append(p)
    return [*seen, *[h for h in STAFF_HINTS.get(subj, []) if h not in seen]]


def staff_rows(staff: Dict, assignments: List[Dict], years: List[int]) -> List[Dict]:
    """Todos los pares (grupo, asignatura) que importan: los que se imparten entre S13 y S17, los que ya tienen
    profesor guardado (aunque ya no se impartan) y los que están programados esta semana."""
    pairs: Dict[tuple, List[str]] = {}
    for gid in GROUPS:
        if GROUPS[gid]["year"] not in years:
            continue
        for w in WEEKS:
            if group_active(gid, w):
                for subj in required_week(gid, w):
                    pairs.setdefault((gid, subj), []).append(w)
    for (g, subj) in staff:
        if g in GROUPS and GROUPS[g]["year"] in years and subj in SUBJECTS:
            pairs.setdefault((g, subj), [])
    scheduled = set()
    for a in assignments:
        if a.get("subject_code") and a["group_id"] in GROUPS and GROUPS[a["group_id"]]["year"] in years:
            scheduled.add((a["group_id"], a["subject_code"]))
            pairs.setdefault((a["group_id"], a["subject_code"]), [])
    order = {g: i for i, g in enumerate(GROUPS)}
    rows = []
    for (gid, subj), weeks in sorted(pairs.items(), key=lambda kv: (order[kv[0][0]], kv[1][0] if kv[1] else "ZZ", kv[0][1])):
        prof = staff_prof(staff, gid, subj)
        rows.append({"group_id": gid, "subject": subj, "name": SUBJECTS[subj]["name"],
                     "weeks": ", ".join(weeks) if weeks else "— (sin turnos en S13–S17)",
                     "active": bool(weeks) or (gid, subj) in scheduled,
                     "professor": prof, "suggested": "" if prof else " / ".join(suggest_profs(gid, subj, staff)[:2])})
    return rows
