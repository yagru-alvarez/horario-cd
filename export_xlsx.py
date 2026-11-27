"""
Export the current week schedule to a multi-sheet XLSX
following the same template style used in previous deliveries.
"""

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter
from typing import Dict, List
import logic
from data import GROUPS, SUBJECTS, TURNOS, DAYS_ORDER, WEEKS, group_active
from db import get_assignments, get_staff


def _styles():
    return {
        "title": Font(name="Arial", bold=True, size=11, color="FFFFFF"),
        "header": Font(name="Arial", bold=True, size=8, color="FFFFFF"),
        "sub": Font(name="Arial", bold=True, size=9, color="FFFFFF"),
        "small": Font(name="Arial", size=8),
        "note": Font(name="Arial", size=8, italic=True, color="666666"),
        "header_fill": PatternFill("solid", fgColor="1F4E79"),
        "group_fill": PatternFill("solid", fgColor="2E75B6"),
        "year_fill": PatternFill("solid", fgColor="548235"),
        "wed_fill": PatternFill("solid", fgColor="C65911"),
        "tue_fill": PatternFill("solid", fgColor="7030A0"),
        "prov_fill": PatternFill("solid", fgColor="548235"),
        "lunch": PatternFill("solid", fgColor="FFF2CC"),
        "ok": PatternFill("solid", fgColor="C6EFCE"),
        "alert": PatternFill("solid", fgColor="FFC7CE"),
        "hab_f": PatternFill("solid", fgColor="E8DAEF"),
        "mie_f": PatternFill("solid", fgColor="FCE4D6"),
        "thin": Border(
            left=Side(style="thin", color="B0B0B0"),
            right=Side(style="thin", color="B0B0B0"),
            top=Side(style="thin", color="B0B0B0"),
            bottom=Side(style="thin", color="B0B0B0"),
        ),
        "center": Alignment(horizontal="center", vertical="center", wrap_text=True),
        "left": Alignment(horizontal="left", vertical="center", wrap_text=True),
    }


def export_week(week: str, path: str) -> str:
    styles = _styles()
    wb = Workbook()
    # remove default
    wb.remove(wb.active)

    assignments = get_assignments(week)
    staff = get_staff()
    # index: (group_id, day, turno) -> assignment
    idx = {(a["group_id"], a["day"], a["turno"]): a for a in assignments}

    week_info = WEEKS.get(week, {"label": week})

    # Group by year for sheets
    years = sorted(set(g["year"] for g in GROUPS.values()))

    for year in years:
        groups_of_year = [gid for gid, g in GROUPS.items() if g["year"] == year and group_active(gid, week)]
        if not groups_of_year:
            continue

        ws = wb.create_sheet(f"{year}er Ano" if year == 1 else f"{year}do Ano" if year == 2 else f"{year}er Ano" if year == 3 else "4to Ano")
        # simple rename
        if year == 1:
            ws.title = "1er Ano"
        elif year == 2:
            ws.title = "2do Ano"
        elif year == 3:
            ws.title = "3er Ano"
        else:
            ws.title = "4to Ano"

        for col in range(1, 10):
            ws.column_dimensions[get_column_letter(col)].width = 12 if col > 1 else 6
        ws.column_dimensions["H"].width = 32

        # Title
        ws.merge_cells("A1:H1")
        ws["A1"] = f"{ws.title} — {week_info.get('label', week)}  |  Horario generado"
        ws["A1"].font = styles["title"]
        ws["A1"].fill = styles["year_fill"]
        ws["A1"].alignment = styles["center"]
        ws.row_dimensions[1].height = 20

        row = 3
        for gid in groups_of_year:
            ginfo = GROUPS[gid]
            is_habana = ginfo["type"] == "Habana"
            fill = styles["tue_fill"] if (is_habana and year == 1) else styles["wed_fill"] if is_habana else styles["prov_fill"]

            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
            ws.cell(row, 1, f"{gid}  |  {ginfo['type']}  |  Días: {', '.join(ginfo['days'])}")
            ws.cell(row, 1).font = styles["sub"]
            ws.cell(row, 1).fill = fill
            ws.cell(row, 1).alignment = styles["center"]
            row += 1

            # headers
            headers = ["Turno", "Hora"] + DAYS_ORDER + ["Asignatura / Profesor"]
            for c, h in enumerate(headers, 1):
                cell = ws.cell(row, c, h)
                cell.font = styles["header"]
                cell.fill = styles["header_fill"]
                cell.alignment = styles["center"]
                cell.border = styles["thin"]
            row += 1

            for t in range(1, 7):
                # subject row
                ws.cell(row, 1, t).border = styles["thin"]
                ws.cell(row, 1).alignment = styles["center"]
                ws.cell(row, 2, TURNOS[t]["hora"]).border = styles["thin"]
                ws.cell(row, 2).alignment = styles["center"]

                subjects_in_row = []
                for di, day in enumerate(DAYS_ORDER):
                    a = idx.get((gid, day, t))
                    val = ""
                    if a and a["subject_code"]:
                        subj = SUBJECTS.get(a["subject_code"], {}).get("name", a["subject_code"])
                        val = subj
                        subjects_in_row.append(a)
                    cell = ws.cell(row, 3 + di, val)
                    cell.border = styles["thin"]
                    cell.alignment = styles["center"]
                    if day == "Martes" and val:
                        cell.fill = styles["hab_f"]
                    if day == "Miércoles" and val:
                        cell.fill = styles["mie_f"]
                # professor column (take first non-empty)
                parts = []
                for a_ in subjects_in_row:
                    p_ = logic.effective_prof(a_, staff)
                    parts.append(f"{a_['subject_code']}: {p_}" if p_ else f"{a_['subject_code']}: SIN PROFESOR")
                cell_p = ws.cell(row, 8, "\n".join(dict.fromkeys(parts)))
                cell_p.border = styles["thin"]
                cell_p.alignment = styles["left"]
                if any("SIN PROFESOR" in x for x in parts):
                    cell_p.fill = styles["alert"]
                row += 1

                # room row
                ws.cell(row, 1, "").border = styles["thin"]
                ws.cell(row, 2, "").border = styles["thin"]
                for di, day in enumerate(DAYS_ORDER):
                    a = idx.get((gid, day, t))
                    val = a["room"] if a and a["room"] else ""
                    cell = ws.cell(row, 3 + di, val)
                    cell.border = styles["thin"]
                    cell.alignment = styles["center"]
                    if day == "Martes" and val:
                        cell.fill = styles["hab_f"]
                    if day == "Miércoles" and val:
                        cell.fill = styles["mie_f"]
                ws.cell(row, 8, "").border = styles["thin"]
                row += 1

            row += 1  # space between groups

        ws.freeze_panes = "A3"

    # Hoja de alertas: colisiones de local y profesores duplicados
    wsR = wb.create_sheet("Resumen Colisiones")
    for col, w in enumerate([12, 8, 22, 40, 20], 1):
        wsR.column_dimensions[get_column_letter(col)].width = w
    wsR.merge_cells("A1:E1")
    wsR["A1"] = f"RESUMEN COLISIONES — {week_info.get('label', week)}"
    wsR["A1"].font = styles["title"]
    wsR["A1"].fill = PatternFill("solid", fgColor="C00000")
    wsR["A1"].alignment = styles["center"]
    for c, h in enumerate(["Día", "Turno", "Local / Profesor", "Grupos → Asignaturas", "Estado"], 1):
        cell = wsR.cell(3, c, h)
        cell.font, cell.fill, cell.alignment, cell.border = (
            styles["header"], styles["header_fill"], styles["center"], styles["thin"])
    found = ([(c, c["room"], "COLISIÓN DE LOCAL") for c in logic.room_collisions(assignments)] +
             [(c, c["professor"], "PROFESOR DUPLICADO") for c in logic.prof_conflicts(assignments, staff)])
    r = 4
    if not found:
        wsR.cell(r, 1, "Sin colisiones detectadas").fill = styles["ok"]
    for c_, who, state in found:
        for col, v in enumerate([c_["day"], c_["turno"], who,
                                 f"{', '.join(c_['groups'])} → {', '.join(c_['subjects'])}", state], 1):
            cell = wsR.cell(r, col, v)
            cell.border, cell.fill = styles["thin"], styles["alert"]
        r += 1

    # Hoja: turnos sin profesor conocido
    wsP = wb.create_sheet("Sin profesor")
    for col, w in enumerate([12, 14, 8, 36], 1):
        wsP.column_dimensions[get_column_letter(col)].width = w
    for c, h in enumerate(["Grupo", "Día", "Turno", "Asignatura"], 1):
        cell = wsP.cell(1, c, h)
        cell.font, cell.fill, cell.alignment = styles["header"], styles["header_fill"], styles["center"]
    pr = 2
    for a_ in sorted((x for x in assignments if logic.is_missing_prof(x, staff)),
                     key=lambda x: (x["group_id"], DAYS_ORDER.index(x["day"]), x["turno"])):
        for col, v in enumerate([a_["group_id"], a_["day"], a_["turno"],
                                 SUBJECTS.get(a_["subject_code"], {}).get("name", a_["subject_code"])], 1):
            wsP.cell(pr, col, v).border = styles["thin"]
        pr += 1
    if pr == 2:
        wsP.cell(2, 1, "Todos los turnos tienen profesor").fill = styles["ok"]

    wb.save(path)
    return path
