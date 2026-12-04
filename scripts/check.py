import json
from derive import derive
S=json.load(open(__import__('sys').argv[1] if len(__import__('sys').argv)>1 else 'season5/season5_data.json'))
base={k:S[k] for k in ('match_explorer','player_round_scores','auction_players','rounds_played','par_per_hole')}
base['current_hcps']=[{k:c[k] for k in ('team','player','role','is_lady','start_raw','start_hcp')} for c in S['current_hcps']]
D=derive(base)
def cmp(name,a,b,key=None,lim=5):
    if key: a={key(x):x for x in a}; b={key(x):x for x in b}
    if isinstance(a,dict):
        ks=set(a)|set(b); bad=[k for k in ks if a.get(k)!=b.get(k)]
        print(f'{name}: {len(ks)} items, {len(bad)} differ')
        for k in bad[:lim]: print('  ',k,'\n   mine',json.dumps(a.get(k))[:400],'\n   dash',json.dumps(b.get(k))[:400])
cmp('team_stats',D['team_stats'],S['team_stats'])
cmp('standings',D['standings'],S['standings'],key=lambda x:x['team'])
cmp('players',D['players'],S['players'],key=lambda x:x['name'])
cmp('partnerships',D['partnerships'],S['partnerships'],key=lambda x:(x['team'],tuple(x['pair'])))
cmp('low_high',D['low_high_wins'],S['low_high_wins'])
cmp('hcp_red',D['hcp_reductions'],S['hcp_reductions'],key=lambda x:(x['round'],x['fb'],x['team'],x['player']))
cmp('cur_hcps',D['current_hcps'],S['current_hcps'],key=lambda x:x['player'])
cmp('targets_cum',{'c':D['targets']['cumulative']},{'c':S['targets']['cumulative']})
for a,b in zip(D['targets']['per_round'],S['targets']['per_round']):
    cmp('targets_r%s'%a['round'],{(d['matchup'],d['fb']):d for d in a['details']},{(d['matchup'],d['fb']):d for d in b['details']},lim=2)
    ka={k:v for k,v in a.items() if k!='details'}; kb={k:v for k,v in b.items() if k!='details'}
    if {k:ka.get(k) for k in kb}!=kb: print('  summary differs',ka,kb)
