"""Build the Season 5 (2026) CSV exports from season5/season5_data.json.

Usage: python3 scripts/build_exports.py [OUT_DIR]

Writes three files used by the "Jeena Strategy Desk" page and the DLF Golf League
Claude project:
  fourballs.csv   one row per fourball
  scores.csv      one row per player per round (gross g1-g18, stroke flags s1-s18)
  handicaps.csv   one row per squad player (start, current, 80% playing, wins)

season5_data.json is the {"as_of_round": ...} object embedded in the dashboard's
index.html, with player_round_scores included.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "season5", "season5_data.json")


def write(path, header, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    S = json.load(open(SRC))
    A = S["player_round_scores"]

    # (round, player) -> fourball context
    idx = {}
    for m in S["match_explorer"]:
        for pl, team, opp in ((m["a_players"], m["team_a"], m["team_b"]),
                              (m["b_players"], m["team_b"], m["team_a"])):
            for p in pl:
                idx[(m["round"], p)] = (m, opp, [x for x in pl if x != p])

    rows = []
    for m in sorted(S["match_explorer"], key=lambda m: (m["round"], m["team_a"], m["fb"])):
        holes = "".join(x or "-" for x in m["hole_results"])
        rows.append([m["round"], m["date"], m["team_a"], m["team_b"], m["fb"], m["format"],
                     *m["a_players"], *m["b_players"], m["result"], m["a_pts"], m["b_pts"], holes])
    write(os.path.join(out_dir, "fourballs.csv"),
          ["round", "date", "team_a", "team_b", "fb", "format", "a_player1", "a_player2",
           "b_player1", "b_player2", "result", "a_pts", "b_pts",
           "hole_results_team_a (W/L/T per hole 1-18, - = not played)"], rows)

    rows, missing = [], []
    for r in sorted(A, key=lambda r: (r["round"], r["team"], r["name"])):
        ctx = idx.get((r["round"], r["name"]))
        if ctx:
            m, opp, partner = ctx
            fb, fmt, pt = m["fb"], m["format"], (partner[0] if partner else "")
        else:
            missing.append((r["round"], r["name"]))
            fb = fmt = opp = pt = ""
        g = ["" if (h is None or h.get("gross") is None) else h["gross"] for h in r["holes"]]
        s = ["" if (h is None or h.get("gross") is None) else (1 if h.get("stroke") else 0) for h in r["holes"]]
        rows.append([r["round"], r["date"], r["team"], opp, fb, fmt, r["name"], pt, r["hcp_in_fb"], *g, *s])
    write(os.path.join(out_dir, "scores.csv"),
          ["round", "date", "team", "opponent", "fb", "format", "player", "partner", "strokes_in_fb"]
          + [f"g{i}" for i in range(1, 19)] + [f"s{i}" for i in range(1, 19)], rows)

    rows = [[c["team"], c["player"], c["role"], "Y" if c.get("is_lady") else "", c["start_raw"],
             c["current_raw"], c["current_hcp"], c["career_wins_so_far"]]
            for c in sorted(S["current_hcps"], key=lambda c: (c["team"].lower(), c["player"]))]
    write(os.path.join(out_dir, "handicaps.csv"),
          ["team", "player", "role", "lady", "start_hcp", "current_hcp",
           "current_80pct_playing_hcp", "fourball_wins_so_far"], rows)

    print(f"Round {S['as_of_round']} ({S['as_of_date']}): {len(S['match_explorer'])} fourballs, "
          f"{len(A)} player rounds, {len(S['current_hcps'])} players. Unmatched rounds: {len(missing)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "season5", "out"))
