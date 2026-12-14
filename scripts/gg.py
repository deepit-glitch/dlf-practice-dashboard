"""Scrape one DLF Golf League Season 5 round from Golf Genius.

Usage: python3 scripts/gg.py ROUND_NUMBER OUT.json

Output: {"round": n, "date": "YYYY-MM-DD", "fourballs": [...], "player_rounds": [...]} in the same shape as
the dashboard payload's match_explorer and player_round_scores entries.
"""
import json
import re
import sys
import urllib.request
from datetime import datetime

from bs4 import BeautifulSoup

BASE = "https://dgacc-dlfgolfleagueseason5.golfgenius.com"
LEAGUE = "13236917734937239026"
SKIPPED = []
UNFINISHED = []
PAR = [4, 4, 3, 5, 3, 4, 4, 5, 4, 4, 4, 3, 4, 4, 5, 3, 4, 5]


def get(url):
    req = urllib.request.Request(url if url.startswith("http") else BASE + url,
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def soup(url):
    return BeautifulSoup(get(url), "html.parser")


def rounds():
    s = soup(f"/leagues/{LEAGUE}/widgets/tournament_results?shared=false")
    out = []
    for o in s.select("select#round option"):
        m = re.match(r"Round (\d+) \((\w+), (\w+)\s+(\d+)\)", " ".join(o.text.split()))
        if m:
            out.append(dict(num=int(m[1]), id=o["value"], label=" ".join(o.text.split())))
    return out


def results_id(round_id):
    s = soup(f"/leagues/{LEAGUE}/widgets/tournament_results?shared=false&round={round_id}")
    for a in s.find_all("a"):
        t = " ".join(a.text.split())
        if t.startswith("All Golfers (") and "Aggregate" not in t:
            return a["href"].split("?")[0]
    raise SystemExit("No results link for round " + round_id)


def norm_team(t):
    return " ".join(t.split()).upper()


def parse_detail(html):
    s = BeautifulSoup(html, "html.parser")
    table = s.find_all("table")[1]
    rows = table.find_all("tr")
    hdr = next(r for r in rows if r.get("class") == ["header_row"])
    m = re.match(r"^(.*?)\s*\((.*?)\)\s*vs\.\s*(.*?)\s*\((.*?)\)\s*$", " ".join(hdr.get_text(" ").split()))
    if not m:  # opponent not entered yet (e.g. "TEAM (p1 + p2) vs Unknown")
        return None
    top_team, bot_team = norm_team(m[1]), norm_team(m[3])
    players, nets, start = [], [], None
    for r in rows:
        cls = r.get("class") or []
        tds = r.find_all("td")
        if "net-line" in cls:
            name = re.sub(r"\s*\(.*\)\s*$", "", " ".join(tds[0].get_text(" ").split()))
            hm = re.search(r"\((-?\d+)\)", tds[0].get_text())
            cells = tds[1:10] + tds[11:20]
            holes = []
            for i, c in enumerate(cells):
                dots = c.select_one(".handicap-dots")
                nd = dots.get_text().count("●") if dots else 0
                box = c.select_one(".score_box")
                txt = (box.get_text() if box else c.get_text()).replace("●", "").strip()
                if "starting_hole_mark" in (c.get("class") or []):
                    start = i + 1
                holes.append((nd, txt))
            players.append(dict(name=name, hcp=int(hm[1]) if hm else 0, holes=holes))
        elif "net_score" in cls:
            cells = tds[1:10] + tds[11:20]
            nets.append([c.get_text().strip() for c in cells])
    return top_team, bot_team, players, nets, start


SCHED = {1: "2v1 3v12 4v11 5v10 6v9 7v8", 2: "12v2 1v7 10v4 9v5 8v6 11v3", 3: "5v8 4v9 12v1 2v11 3v10 6v7",
         4: "8v2 9v12 10v11 1v5 6v4 7v3", 5: "12v8 2v7 3v6 4v5 10v1 11v9", 6: "4v2 5v12 6v11 7v10 8v9 1v3",
         7: "8v1 9v7 10v6 11v5 12v4 2v3", 8: "9v3 6v1 7v5 8v4 11v12 10v2", 9: "4v7 5v6 1v11 12v10 2v9 3v8",
         10: "5v3 8v11 9v10 4v1 7v12 6v2", 11: "11v7 3v4 10v8 12v6 1v9 2v5"}
TEAMNO = {"INDUS": 1, "MAVERICKS": 2, "ISOPURE": 3, "WAVE": 4, "IPL": 5, "JEENA": 6, "MARVEL": 7, "GLENFIDDICH": 8,
          "SULTANS": 9, "BOGEY": 10, "TRAVEL": 11, "COAL": 11, "DSV": 12}


def team_no(name):
    for k, v in TEAMNO.items():
        if k in name.upper():
            return v
    raise SystemExit("Unknown team " + name)


def first_listed(num, t1, t2):
    n1 = team_no(t1)
    for fx in SCHED[num].split():
        a, b = map(int, fx.split("v"))
        if n1 in (a, b):
            return t1 if n1 == a else t2
    return t1


def build_round(num, dates_by_round=None):
    rs = {r["num"]: r for r in rounds()}
    if num not in rs:
        raise SystemExit(f"Round {num} is not published on Golf Genius yet")
    rid = rs[num]["id"]
    res = results_id(rid)
    listing = soup(res)
    m = re.search(r"\((\w+), (\w+)\s+(\d+)\)", rs[num]["label"])
    date = datetime.strptime(f"{m[2]} {m[3]} 2026", "%B %d %Y").strftime("%Y-%m-%d")
    seen, links = set(), []
    for a in listing.select("a.open-aggregate-details"):
        path = a["href"].split("?")[0]
        if path in seen:
            continue
        seen.add(path)
        tr = a.find_parent("tr")
        pts = [float(td.get_text().strip() or 0) for td in tr.select("td.points")]
        score = " ".join(tr.select_one("td.score:not(.hidden-web)").get_text().split()) if tr.select_one(
            "td.score:not(.hidden-web)") else ""
        links.append((a["href"], pts, score))
    fourballs, player_rounds, fbn, done = [], [], {}, set()
    for href, pts, score in links:
        parsed = parse_detail(get(href))
        if parsed is None:
            SKIPPED.append(f"R{num} {href.split('?')[0]}")
            continue
        top, bot, players, nets, start = parsed
        if not any(txt for p in players for _, txt in p["holes"]):
            SKIPPED.append(f"R{num} {top} v {bot} (no scores)")
            continue
        pset = frozenset(p["name"] for p in players)
        if pset in done:  # each fourball is listed once from each side
            continue
        done.add(pset)
        key = (top, bot)
        fbn[key] = fbn.get(key, 0) + 1
        fb = fbn[key]
        fmt = "BB" if fb <= 2 else "Scramble"
        # team_a = first-listed team in the schedule fixture
        if first_listed(num, top, bot) == top:
            a_pl, b_pl, ta, tb = players[0:2], players[2:4], top, bot
        else:
            a_pl, b_pl, ta, tb = players[2:4], players[0:2], bot, top
        a_net = b_net = [""] * 18

        def holes_for(p, team_net):
            out = []
            for i, (nd, txt) in enumerate(p["holes"]):
                if txt.upper() == "X":
                    g = PAR[i] + 3
                elif txt.lstrip("-").isdigit():
                    g = int(txt)
                else:
                    out.append(dict(gross=None, stroke=nd > 0, net=None))
                    continue
                out.append(dict(gross=g, stroke=nd > 0, net=g - nd))
            return out

        hs = {}
        for p in a_pl + b_pl:
            hs[p["name"]] = holes_for(p, None)
        hr = []
        for i in range(18):
            an = [hs[p["name"]][i]["net"] for p in a_pl if hs[p["name"]][i]["net"] is not None]
            bn = [hs[p["name"]][i]["net"] for p in b_pl if hs[p["name"]][i]["net"] is not None]
            if not an and not bn:
                hr.append("")
            elif not bn or (an and min(an) < min(bn)):
                hr.append("W")
            elif not an or min(bn) < min(an):
                hr.append("L")
            else:
                hr.append("T")
        # play holes in order from the starting hole; stop once the match is decided
        order = [(start - 1 + k) % 18 for k in range(18)] if start else list(range(18))
        lead, done_at = 0, None
        for k, i in enumerate(order):
            lead += {"W": 1, "L": -1}.get(hr[i], 0)
            if abs(lead) > 17 - k:
                done_at = k
                break
        # scores entered after the match was decided are kept (as in the dashboard payload)
        a_pts, b_pts = (3, 0) if lead > 0 else (0, 3) if lead < 0 else (1, 1)
        if "THRU" in score.upper():  # unfinished on Golf Genius: count as halved until it is completed
            a_pts, b_pts = 1, 1
            UNFINISHED.append(f"R{num} {ta} v {tb} FB{fb}: {score}")
        for p, team in [(x, ta) for x in a_pl] + [(x, tb) for x in b_pl]:
            player_rounds.append(dict(name=p["name"], team=team, round=num, date=date, hcp_in_fb=p["hcp"],
                                      holes=hs[p["name"]]))
        fourballs.append(dict(round=num, date=date, team_a=ta, team_b=tb, fb=fb, format=fmt,
                              a_players=[p["name"] for p in a_pl], b_players=[p["name"] for p in b_pl],
                              result=score, a_pts=a_pts, b_pts=b_pts, hole_results=hr, start_hole=start))
    return dict(round=num, date=date, fourballs=fourballs, player_rounds=player_rounds)


if __name__ == "__main__":
    out = build_round(int(sys.argv[1]))
    json.dump(out, open(sys.argv[2], "w"))
    print(f"Round {out['round']} ({out['date']}): {len(out['fourballs'])} fourballs, "
          f"{len(out['player_rounds'])} player rounds")
