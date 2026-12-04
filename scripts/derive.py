"""Recompute every derived section of the Season 5 dashboard payload.

Input: base dict with match_explorer, player_round_scores, current_hcps (start_raw, is_lady, role, team),
auction_players, par_per_hole, rounds_played. Output: full payload dict (same keys as the dashboard).
"""
import json
from collections import defaultdict, OrderedDict
from common import ALIAS, PAR, r80, table


def band_table(before_raw, lady):
    t = table(before_raw)
    if lady and t == [1, 2, 2]:
        t = [1, 1, 2]
    return t


def short(team):
    return team


def derive(base):
    ME = base['match_explorer']
    PRS = base['player_round_scores']
    roster = base['current_hcps']  # start_raw, role, is_lady, team (title case), player
    rkey = {c['player']: c for c in roster}
    prs = {(r['round'], r['name']): r for r in PRS}

    # ---------- team stats / standings ----------
    teams = OrderedDict()
    for m in ME:
        for t in (m['team_a'], m['team_b']):
            teams.setdefault(t, dict(name=t, pts=0, bb_pts=0, sc_pts=0, bb_W=0, bb_D=0, bb_L=0, sc_W=0, sc_D=0, sc_L=0,
                                     fb_W=0, fb_D=0, fb_L=0, match_W=0, match_D=0, match_L=0))
    match_pts = defaultdict(lambda: defaultdict(int))
    for m in ME:
        for side, t in (('a', m['team_a']), ('b', m['team_b'])):
            me, op = (m['a_pts'], m['b_pts']) if side == 'a' else (m['b_pts'], m['a_pts'])
            o = 'W' if me > op else 'L' if me < op else 'D'
            x = teams[t]
            f = 'bb' if m['format'] == 'BB' else 'sc'
            x['pts'] += me; x[f + '_pts'] += me; x[f + '_' + o] += 1; x['fb_' + o] += 1
            match_pts[(m['round'], m['team_a'], m['team_b'])][t] += me
    for k, v in match_pts.items():
        a, b = k[1], k[2]
        pa, pb = v[a], v[b]
        for t, me, op in ((a, pa, pb), (b, pb, pa)):
            teams[t]['match_' + ('W' if me > op else 'L' if me < op else 'D')] += 1

    # ---------- players ----------
    players = OrderedDict()
    for r in PRS:
        p = players.setdefault(r['name'], dict(name=r['name'], team=r['team'], hcp=None, fb_W=0, fb_D=0, fb_L=0,
                                                bb_W=0, bb_D=0, bb_L=0, sc_W=0, sc_D=0, sc_L=0, rounds_played=0,
                                                fourballs_played=0, gross_total=0, net_total=0, par_total=0,
                                                holes_played=0, front_gross=0, back_gross=0, front_holes=0,
                                                back_holes=0, front_par=0, back_par=0, pob_strokeholes=0,
                                                strokeholes_total=0, pob_nonstroke=0, nonstroke_total=0))
        p['hcp'] = r['hcp_in_fb'] if p['hcp'] is None else min(p['hcp'], r['hcp_in_fb'])
        p['rounds_played'] += 1
        for i, h in enumerate(r['holes']):
            if not h or h.get('gross') is None:
                continue
            g, n = h['gross'], h['net']
            p['gross_total'] += g; p['net_total'] += n; p['par_total'] += PAR[i]; p['holes_played'] += 1
            fb = 'front' if i < 9 else 'back'
            p[fb + '_gross'] += g; p[fb + '_holes'] += 1; p[fb + '_par'] += PAR[i]
            if h.get('stroke'):
                p['strokeholes_total'] += 1
                if n <= PAR[i]:
                    p['pob_strokeholes'] += 1
            else:
                p['nonstroke_total'] += 1
                if g <= PAR[i]:
                    p['pob_nonstroke'] += 1
    for m in ME:
        for side in ('a', 'b'):
            me, op = (m['a_pts'], m['b_pts']) if side == 'a' else (m['b_pts'], m['a_pts'])
            o = 'W' if me > op else 'L' if me < op else 'D'
            f = 'bb' if m['format'] == 'BB' else 'sc'
            for nm in m[side + '_players']:
                if nm in players:
                    players[nm]['fb_' + o] += 1; players[nm][f + '_' + o] += 1; players[nm]['fourballs_played'] += 1
    for p in players.values():
        p['front_to_par'] = p['front_gross'] - p['front_par']
        p['back_to_par'] = p['back_gross'] - p['back_par']
        p['total_to_par'] = p['gross_total'] - p['par_total']
        p['net_to_par'] = p['net_total'] - p['par_total']
        p['pob_strokehole_pct'] = round(100 * p['pob_strokeholes'] / p['strokeholes_total'], 1) if p['strokeholes_total'] else None

    # ---------- partnerships ----------
    part = OrderedDict()
    for m in ME:
        for side, t in (('a', m['team_a']), ('b', m['team_b'])):
            me, op = (m['a_pts'], m['b_pts']) if side == 'a' else (m['b_pts'], m['a_pts'])
            o = 'W' if me > op else 'L' if me < op else 'D'
            pair = sorted(m[side + '_players'])
            k = (t, tuple(pair))
            x = part.setdefault(k, dict(pair=pair, games=0, W=0, D=0, L=0, team=t))
            x['games'] += 1; x[o] += 1

    # ---------- low / high hole wins ----------
    lh = OrderedDict()
    for m in ME:
        for side, t in (('a', m['team_a']), ('b', m['team_b'])):
            key = t + '||' + m['format']
            x = lh.setdefault(key, dict(low_wins=0, high_wins=0))
            rs = [prs.get((m['round'], nm)) for nm in m[side + '_players']]
            rs = [r for r in rs if r]
            if len(rs) != 2:
                continue
            lo, hi = sorted(rs, key=lambda r: (r['hcp_in_fb'], (rkey.get(ALIAS.get(r['name'], r['name'])) or {}).get('start_raw', 99)))
            for i, res in enumerate(m['hole_results']):
                won = res == ('W' if side == 'a' else 'L')
                if not won:
                    continue
                nl = lo['holes'][i]['net'] if lo['holes'][i] else None
                nh = hi['holes'][i]['net'] if hi['holes'][i] else None
                if nl is None and nh is None:
                    continue
                if nh is None or (nl is not None and nl <= nh):
                    x['low_wins'] += 1
                else:
                    x['high_wins'] += 1

    # ---------- targets ----------
    def pair_stats(m, side):
        rs = [prs.get((m['round'], nm)) for nm in m[side + '_players']]
        rs = [r for r in rs if r]
        g = n = p = h = pob = 0
        for i in range(18):
            hs = [r['holes'][i] for r in rs if r['holes'][i] and r['holes'][i].get('gross') is not None]
            if not hs:
                continue
            gg = min(x['gross'] for x in hs); nn = min(x['net'] for x in hs)
            g += gg; n += nn; p += PAR[i]; h += 1
            if nn <= PAR[i]:
                pob += 1
        return dict(holes_played=h, gross_to_par=g - p, net_to_par=n - p, net_pob=pob)

    per_round = []
    allbb, allsc = [], []
    for rd in base['rounds_played']:
        det = []
        for m in [m for m in ME if m['round'] == rd['num']]:
            if m['a_pts'] == m['b_pts']:
                continue
            side = 'a' if m['a_pts'] > m['b_pts'] else 'b'
            d = dict(matchup=m['team_a'] + ' vs ' + m['team_b'], fb=m['fb'], format=m['format'],
                     winner=m['team_' + side], result=m['result'])
            d.update(pair_stats(m, side))
            det.append(d)
        per_round.append(dict(round=rd['num'], date=rd['date'], **summ(det), details=det))
        allbb += [d for d in det if d['format'] == 'BB']; allsc += [d for d in det if d['format'] != 'BB']
    cumulative = summ(allbb + allsc)

    # ---------- handicap cuts ----------
    auction = {a['name'] for a in base['auction_players']}
    cur = {c['player']: c['start_raw'] for c in roster}
    wins = defaultdict(int)
    red = []
    for m in sorted(ME, key=lambda m: (m['round'], m['team_a'], m['fb'])):
        if m['a_pts'] == m['b_pts']:
            continue
        side = 'a' if m['a_pts'] > m['b_pts'] else 'b'
        for nm in m[side + '_players']:
            rn = ALIAS.get(nm, nm)
            c = rkey.get(rn)
            role = c['role'] if c else 'unknown'
            b = cur.get(rn)
            e = dict(round=m['round'], fb=m['fb'], team=m['team_' + side], player=nm, role=role)
            if c is None:
                e.update(before_raw=None, before=None, reduction_raw=0, reduction=0, after_raw=None, after=None,
                         note='player not found in roster')
            elif role != 'draft':
                e.update(win_number=1, before_raw=b, before=r80(b), reduction_raw=0, reduction=0, after_raw=b,
                         after=r80(b), note='auction — no reduction')
            else:
                wins[rn] += 1
                w = wins[rn]
                if w > 3:
                    e.update(win_number=w, before_raw=b, before=r80(b), reduction_raw=0, reduction=0, after_raw=b,
                             after=r80(b), note='capped — no further reduction after 3 wins')
                    red.append(e)
                    continue
                t = band_table(b, c.get('is_lady'))
                cut = t[w - 1] if w <= 3 else 0
                e.update(win_number=w, is_lady=bool(c.get('is_lady')), before_raw=b, before=r80(b))
                if w <= 3:
                    e['cuts_table'] = t
                e.update(reduction_raw=cut, reduction=r80(b) - r80(b - cut), after_raw=b - cut, after=r80(b - cut))
                cur[rn] = b - cut
            red.append(e)
    cur_hcps = []
    for c in roster:
        c2 = dict(c)
        c2['current_raw'] = cur[c['player']]
        c2['current_hcp'] = r80(cur[c['player']])
        c2['career_wins_so_far'] = wins.get(c['player'], 0)
        cur_hcps.append(c2)

    stand = sorted(teams.values(), key=lambda x: (-x['pts'], -x['fb_W']))
    standings = []
    for i, x in enumerate(stand):
        pos = 1 + sum(1 for y in stand if y['pts'] > x['pts'])
        standings.append(dict(team=x['name'], pts=x['pts'], fb_w=x['fb_W'], fb_d=x['fb_D'], fb_l=x['fb_L'],
                              match_W=x['match_W'], match_D=x['match_D'], match_L=x['match_L'],
                              match_result=f"{x['match_W']}W-{x['match_D']}D-{x['match_L']}L", pos=pos))
    return dict(standings=standings, team_stats=teams, players=list(players.values()),
                partnerships=list(part.values()), low_high_wins=lh, hcp_reductions=red, current_hcps=cur_hcps,
                targets=dict(per_round=per_round, cumulative=cumulative,
                             notes='Winning-team average per fourball across all played rounds. Halved fourballs excluded.'))


def summ(det):
    bb = [d for d in det if d['format'] == 'BB']
    sc = [d for d in det if d['format'] != 'BB']
    av = lambda xs, k: round(sum(d[k] for d in xs) / len(xs), 2) if xs else None
    return dict(bb_count=len(bb), sc_count=len(sc), bb_gross_tp_avg=av(bb, 'gross_to_par'),
                sc_gross_tp_avg=av(sc, 'gross_to_par'), bb_net_tp_avg=av(bb, 'net_to_par'),
                sc_net_tp_avg=av(sc, 'net_to_par'), bb_pob_avg=av(bb, 'net_pob'), sc_pob_avg=av(sc, 'net_pob'))
