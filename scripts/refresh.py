"""Refresh Data: rebuild season5/season5_data.json from Golf Genius.

Usage:
  python3 scripts/refresh.py                 # scrape every published round, rebuild, write season5_data.json
  python3 scripts/refresh.py --inject PATH   # also put the new payload into a dashboard index.html (r26_payload)

Every round is re-scraped each time, because Golf Genius scores are sometimes corrected after the day.
Existing fourballs keep their team_a/team_b orientation and result wording; new ones follow the schedule order.
Roster data (current_hcps start values, roles, ladies, auction players) is carried over from the existing file.
"""
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(__file__))
import gg  # noqa: E402
from common import ALIAS  # noqa: E402
from derive import derive  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "season5", "season5_data.json")
SHORT = {"TRAVEL JOY | COAL CLEAN BEAUTY": "TJ", "WAVE MAGNUS": "WM", "IPL ECO-WARRIORS": "IPL",
         "BOGEY BUDDIES": "Bogey", "MAVERICKS": "Mavericks", "DSV TITANS": "DSV", "ISOPURE ACES": "Isopure",
         "JEENA LEGENDS": "Jeena", "GLENFIDDICH ANTLERS": "Glen", "MARVEL AVENGERS": "Marvel",
         "INDUS STRIKERS": "Indus", "SULTANS OF SWING": "Sultans"}
FLIP = {"W": "L", "L": "W", "T": "T", "": ""}
canon = lambda n: ALIAS.get(n, n)  # noqa: E731
UNALIAS = {v: k for k, v in ALIAS.items()}


def key(f):
    return f["round"], frozenset(canon(n) for n in f["a_players"] + f["b_players"])


def result_text(f):
    if f["a_pts"] == f["b_pts"]:
        return "tied F"
    w = f["team_a"] if f["a_pts"] > f["b_pts"] else f["team_b"]
    margin = f["result"]
    margin = re.sub(r"^\D*?(?=\d)", "", margin) if margin else ""
    margin = re.sub(r"\s+F$", "", margin)
    return f"{SHORT.get(w, w.title())} {margin}".strip()


def flip(f):
    g = dict(f)
    g["team_a"], g["team_b"] = f["team_b"], f["team_a"]
    g["a_players"], g["b_players"] = f["b_players"], f["a_players"]
    g["a_pts"], g["b_pts"] = f["b_pts"], f["a_pts"]
    g["hole_results"] = [FLIP[x] for x in f["hole_results"]]
    return g


def main():
    old = json.load(open(DATA))
    published = sorted(r["num"] for r in gg.rounds())
    with ThreadPoolExecutor(max_workers=6) as ex:
        scraped = list(ex.map(gg.build_round, published))
    prev = {key(m): m for m in old["match_explorer"]}
    ME, PRS, changed = [], [], []
    for rd in scraped:
        for f in rd["fourballs"]:
            p = prev.get(key(f))
            if p and canon(p["team_a"]) != canon(f["team_a"]):
                f = flip(f)
            f.pop("start_hole", None)
            if p and (p["a_pts"], p["b_pts"]) == (f["a_pts"], f["b_pts"]) and not re.search(r"\d.*\sF$", p["result"]):
                f["result"] = p["result"]
            else:
                f["result"] = result_text(f)
                if p:
                    changed.append(f"R{f['round']} {f['team_a']} v {f['team_b']} FB{f['fb']}: "
                                   f"{p['a_pts']}-{p['b_pts']} -> {f['a_pts']}-{f['b_pts']}")
            ME.append(f)
        PRS.extend(rd["player_rounds"])
    # all fourballs of one match must share the same team_a (use the majority orientation)
    from collections import Counter
    votes = Counter((f["round"], f["team_a"], f["team_b"]) for f in ME)
    for i, f in enumerate(ME):
        if votes[(f["round"], f["team_b"], f["team_a"])] > votes[(f["round"], f["team_a"], f["team_b"])]:
            ME[i] = flip(f)
    base = dict(match_explorer=ME, player_round_scores=PRS, auction_players=old["auction_players"],
                par_per_hole=old["par_per_hole"],
                rounds_played=[{"num": r["round"], "date": r["date"]} for r in scraped])
    base["current_hcps"] = [{k: c[k] for k in ("team", "player", "role", "is_lady", "start_raw", "start_hcp")}
                            for c in old["current_hcps"]]
    D = derive(base)
    out = {"as_of_round": scraped[-1]["round"], "as_of_date": scraped[-1]["date"]}
    for k in old:
        if k not in out:
            out[k] = D.get(k, base.get(k, old[k]))
    json.dump(out, open(DATA, "w"), ensure_ascii=False)
    new_rounds = [r for r in published if r > old["as_of_round"]]
    print(f"Rounds on Golf Genius: {published}; new since last refresh: {new_rounds or 'none'}")
    print(f"{len(ME)} fourballs, {len(PRS)} player rounds; result changes vs previous file: {len(changed)}")
    for c in changed:
        print("  " + c)
    if gg.SKIPPED:
        print(f"Skipped {len(gg.SKIPPED)} fourballs not yet scored on Golf Genius:")
        for x in gg.SKIPPED:
            print("  " + x)
    if "--inject" in sys.argv:
        inject(sys.argv[sys.argv.index("--inject") + 1], out)


def inject(path, payload):
    html = open(path, encoding="utf-8").read()
    pat = re.compile(r'(<script id="r26_payload" type="application/json">)(.*?)(</script>)', re.S)
    if not pat.search(html):
        raise SystemExit("r26_payload block not found in " + path)
    blob = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    html = pat.sub(lambda m: m[1] + blob + m[3], html, count=1)
    open(path, "w", encoding="utf-8").write(html)
    print("Injected payload into " + path)


if __name__ == "__main__":
    main()
