"""Build the Gross POB workbook (Data Requests format) from season5/season5_data.json.

Usage: python3 scripts/build_pob.py OUT_DIR   -> OUT_DIR/DLF_S5_2026_Gross_POB_R1-R<n>.xlsx
Sheets: POB by Round (formulas), Round Data (inputs), Starting HCP (inputs), Notes.
"""
import json
import os
import sys
from collections import OrderedDict
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(__file__))
from common import ALIAS, PAR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = "Arial"
HDR = Font(name=F, size=10, bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor="1F4E78")
BASE = Font(name=F, size=10)
INPUT = Font(name=F, size=10, color="0000FF")
BD = Border(*(Side(style="thin", color="BFBFBF"),) * 4)
FMT = {"BB": "Best Ball", "Scramble": "Scramble"}


def header(ws, cols, widths):
    ws.append(cols)
    for i, (c, w) in enumerate(zip(ws[1], widths), 1):
        c.font, c.fill, c.border = HDR, HFILL, BD
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


def main(out_dir):
    S = json.load(open(os.path.join(ROOT, "season5", "season5_data.json")))
    n = S["as_of_round"]
    roster = {c["player"]: c for c in S["current_hcps"]}
    fmt_of = {}
    for m in S["match_explorer"]:
        for p in m["a_players"] + m["b_players"]:
            fmt_of[(m["round"], p)] = FMT[m["format"]]
    rows = []  # round, date, team, format, name, pob, holes
    for pr in S["player_round_scores"]:
        name = ALIAS.get(pr["name"], pr["name"])
        team = roster[name]["team"] if name in roster else pr["team"].title()
        g = [h["gross"] for h in pr["holes"]]
        holes = sum(x is not None for x in g)
        pob = sum(x is not None and x <= PAR[i] for i, x in enumerate(g))
        if holes:
            rows.append([f"R{pr['round']}", datetime.strptime(pr["date"], "%Y-%m-%d"), team,
                         fmt_of[(pr["round"], pr["name"])], name, pob, holes])
    rows.sort(key=lambda r: (int(r[0][1:]), r[2], r[3], r[4]))

    wb = Workbook()
    main_ws = wb.active
    main_ws.title = "POB by Round"

    rd = wb.create_sheet("Round Data")
    header(rd, ["Round", "Date", "Team", "Format", "Name", "Gross POB", "Holes scored"], [8, 12, 30, 12, 26, 11, 12])
    for r in rows:
        rd.append(r)
        for c in rd[rd.max_row]:
            c.font, c.border = INPUT, BD
        rd.cell(rd.max_row, 2).number_format = "dd-mmm-yy"
    N = rd.max_row
    rd.auto_filter.ref = f"A1:G{N}"

    sh = wb.create_sheet("Starting HCP")
    header(sh, ["Name", "Team", "Role", "Starting HCP (official)"], [26, 30, 10, 14])
    for c in sorted(S["current_hcps"], key=lambda c: (c["team"], c["player"])):
        sh.append([c["player"], c["team"], c["role"], c["start_raw"]])
        for x in sh[sh.max_row]:
            x.font, x.border = INPUT, BD
        sh.cell(sh.max_row, 4).number_format = "0;+0"
    RN = sh.max_row
    sh.auto_filter.ref = f"A1:D{RN}"

    rnds = [f"R{i}" for i in range(1, n + 1)]
    cols = ["Name", "Team", "Format", "Starting HCP × 80%"] + [f"{r} Gross POB (per 18)" for r in rnds] + ["Avg POB"]
    header(main_ws, cols, [26, 30, 12, 12] + [11] * n + [10])
    keys = list(OrderedDict.fromkeys((r[2], r[4], r[3]) for r in rows))
    keys.sort()
    last = get_column_letter(4 + n)
    for i, (team, name, fmt) in enumerate(keys, 2):
        main_ws.append([name, team, fmt])
        main_ws[f"D{i}"] = (f"=IFERROR(INDEX('Starting HCP'!$D$2:$D${RN},MATCH(A{i},'Starting HCP'!$A$2:$A${RN},0))*0.8,\"\")")
        for k, rnd in enumerate(rnds):
            col = get_column_letter(5 + k)
            crit = (f"'Round Data'!$A$2:$A${N},\"{rnd}\",'Round Data'!$E$2:$E${N},$A{i},"
                    f"'Round Data'!$D$2:$D${N},$C{i}")
            main_ws[f"{col}{i}"] = (f"=IF(COUNTIFS({crit})=0,\"–\",SUMIFS('Round Data'!$F$2:$F${N},{crit})*18/"
                                    f"SUMIFS('Round Data'!$G$2:$G${N},{crit}))")
            main_ws[f"{col}{i}"].number_format = "0.0"
            main_ws[f"{col}{i}"].alignment = Alignment(horizontal="center")
        avg = get_column_letter(5 + n)
        main_ws[f"{avg}{i}"] = f'=IFERROR(AVERAGE(E{i}:{last}{i}),"")'
        for c in main_ws[i]:
            c.font, c.border = BASE, BD
        main_ws[f"{avg}{i}"].font = Font(name=F, size=10, bold=True)
        main_ws[f"{avg}{i}"].number_format = "0.0"
        main_ws[f"D{i}"].number_format = "0.0;+0.0"
        main_ws[f"D{i}"].alignment = Alignment(horizontal="center")
        if name in roster and roster[name]["role"] == "auction":
            main_ws[f"A{i}"].value = name
            main_ws[f"A{i}"].font = Font(name=F, size=10, italic=True)
    main_ws.auto_filter.ref = f"A1:{get_column_letter(5 + n)}{len(keys) + 1}"

    missing = sorted({k[1] for k in keys if k[1] not in roster})
    nt = wb.create_sheet("Notes")
    nt.column_dimensions["A"].width = 120
    dates = ", ".join(f"R{r['num']} {datetime.strptime(r['date'], '%Y-%m-%d'):%a %d %b}" for r in S["rounds_played"])
    notes = [
        f"Source: Golf Genius hole-by-hole scorecards, DLF Golf League Season 5 — {dates} 2026 "
        f"(all 12 teams, {len(S['match_explorer'])} fourballs). Rebuilt automatically by Refresh Data.",
        "Gross POB = holes where the player's gross score ≤ par (Gary Player course, par 72).",
        "X (pick-up) counts as a hole played, never as a POB.",
        "POB per 18 = POB × 18 ÷ holes with a score (or X). Holes left blank after a match ended are excluded.",
        "Format: fourballs 1–2 of each match = Best Ball, 3–4 = Modified Scramble.",
        "Starting HCP = official S5 player list, × 80% shown to 1 decimal; plus handicaps shown with + "
        "(e.g. +2 → +1.6). Auction players are in italics on POB by Round and marked 'auction' on Starting HCP.",
        "Players not on the official S5 list (no starting HCP): " + (", ".join(missing) or "none") + ".",
        "Blue figures on Round Data / Starting HCP are inputs; all other numbers are formulas. "
        "'–' = did not play that format in that round.",
    ]
    for t in notes:
        nt.append([t])
        nt.cell(nt.max_row, 1).font = BASE
        nt.cell(nt.max_row, 1).alignment = Alignment(wrap_text=True)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"DLF_S5_2026_Gross_POB_R1-R{n}.xlsx")
    wb.save(path)
    print(path, len(keys), "rows")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out")
