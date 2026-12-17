"""Score an image-coverage experiment against premeasured differences.

The caller first verifies a balanced, anonymous comparison with identical
models across conditions. Its records must come from independent humans
or agents. Answers and confidence are supplied, never generated, here.
"""
from __future__ import annotations
from collections import Counter
import argparse,json
from blind_sets import read_json

CONDITIONS=('original','angles','guides')
def check(orders,targets,reports,primary,control):
    if set(orders)!=set(CONDITIONS):raise ValueError('Separate original, angles and guides')
    if primary==control or targets.get(control)!='same' or not targets.get(primary):
        raise ValueError('Bad detection question or control')
    if targets[primary] in ('same','unsure'):raise ValueError('Use a measured difference')
    arms=None
    size=len(orders['original'])
    if size<2 or size%2:raise ValueError('Use balanced groups with even reader counts')
    packets={}
    for condition in CONDITIONS:
        assignments=orders[condition]
        if len(assignments)!=size:raise ValueError('Equal group sizes required')
        signs=Counter()
        for code,k in assignments.items():
            if not code or code in packets or set(k)!=set('AB') or not all(k.values()):
                raise ValueError('Packet or pair')
            a=set(k.values())
            if len(a)!=2 or a&{'same','unsure'}:raise ValueError('Bad candidate roles')
            if arms is None:arms=a
            if a!=arms:raise ValueError('Models differ between conditions')
            signs[k['A']]+=1
            packets[code]=condition
        if set(signs.values())!={size//2}:raise ValueError('Unbalanced pair order')
    if set(targets.values())-arms-{'same'}:raise ValueError('Answer key is inconsistent with model labels')
    total={c:{'records':0,'correct':dict.fromkeys(targets,0),'detected':0,'false_alarm':0,'uncertain_control':0}for c in CONDITIONS}
    used=set()
    for row in reports:
        name=row['reviewer'].strip().casefold()
        if not name or name in used:raise ValueError('Missing or repeated reviewer')
        used.add(name)
        code=row['packet']
        group=row['condition']
        if not code or packets.pop(code,None)!=group:raise ValueError('Unknown, repeated or misplaced packet')
        verdict=row['scores']
        if not row['evidence'].strip() or set(verdict)!=set(targets):raise ValueError('Incomplete review')
        if set(verdict.values())-{'A','B','same','unsure'}:raise ValueError('Invalid judgement')
        tally=total[group];tally['records']+=1
        matches={k:(orders[group][code].get(ans,ans)==targets[k]) for k,ans in verdict.items()}
        for k,hit in matches.items():tally['correct'][k]+=int(hit)
        tally['detected']+=int(matches[primary] and matches[control])
        tally['false_alarm']+=int(verdict[control] in ('A','B'))
        tally['uncertain_control']+=int(verdict[control]=='unsure')
    if packets:return dict(state='pending',missing=len(packets))
    def comparison(a,b):
        score=total[b]['detected']-total[a]['detected']
        alarms=total[b]['false_alarm']-total[a]['false_alarm']
        return dict(increment=score,more_false_alarms=alarms,
            advantage_observed=bool(score>0 and alarms<=0),
            ceiling=bool(total[a]['detected']==size))
    return dict(state='observed',per_group=size,results=total,
        extra_angles=comparison('original','angles'),extra_guides=comparison('angles','guides'),
        limit='Descriptive only. Confirm on other problems and test actual revisions separately.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence')
    q=read_json(p.parse_args().evidence)
    print(json.dumps(check(**q),ensure_ascii=False,indent=2))
