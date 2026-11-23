"""
Export the current week schedule to a multi-sheet XLSX
following the same template style used in previous deliveries.
"""

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter
from typing import Dict, List
from data import GROUPS, SUBJECTS, TURNOS, DAYS_ORDER, WEEKS
from db import get_assignments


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
    # index: (group_id, day, turno) -> assignment
    idx = {(a["group_id"], a["day"], a["turno"]): a for a in assignments}

    week_info = WEEKS.get(week, {"label": week})

    # Group by year for sheets
    years = sorted(set(g["year"] for g in GROUPS.values()))

    for year in years:
        groups_of_year = [gid for gid, g in GROUPS.items() if g["year"] == year]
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
                prof = ""
                if subjects_in_row:
                    prof = subjects_in_row[0].get("professor") or ""
                ws.cell(row, 8, prof).border = styles["thin"]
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

    # Summary collisions sheet
    from db import detect_collisions
    collisions = detect_collisions(week)
    wsR = wb.create_sheet("Resumen Colisiones")
    for col, w in enumerate([12, 8, 12, 40, 12], 1):
        wsR.column_dimensions[get_column_letter(col)].width = w

    wsR.merge_cells("A1:E1")
    wsR["A1"] = f"RESUMEN COLISIONES — {week_info.get('label', week)}"
    wsR["A1"].font = styles["title"]
    wsR["A1"].fill = PatternFill("solid", fgColor="C00000")
    wsR["A1"].alignment = styles["center"]

    headers = ["Día", "Turno", "Local", "Grupos / Asignaturas", "Estado"]
    for c, h in enumerate(headers, 1):
        cell = wsR.cell(3, c, h)
        cell.font = styles["header"]
        cell.fill = styles["header_fill"]
        cell.alignment = styles["center"]
        cell.border = styles["thin"]

    r = 4
    if not collisions:
        wsR.cell(r, 1, "Sin colisiones detectadas").fill = styles["ok"]
    else:
        for col in collisions:
            wsR.cell(r, 1, col["day"]).border = styles["thin"]
            wsR.cell(r, 2, col["turno"]).border = styles["thin"]
            wsR.cell(r, 3, col["room"]).border = styles["thin"]
            wsR.cell(r, 4, f"{', '.join(col['groups'])} → {', '.join(col['subjects'])}").border = styles["thin"]
            wsR.cell(r, 5, "COLISIÓN").border = styles["thin"]
            for c in range(1, 6):
                wsR.cell(r, c).fill = styles["alert"]
            r += 1

    wb.save(path)
    return path
