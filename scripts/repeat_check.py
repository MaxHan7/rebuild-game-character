"""Diagnostic scoring of masked repeat renders. Does not approve models."""
from __future__ import annotations
from collections import Counter
import json
from pathlib import Path
from blind_sets import read_json

def check(groups,reports):
    """groups maps blocks to verified per-reader maps of A/B/C to mesh IDs."""
    table={};result={}
    if not isinstance(groups,dict) or not groups:raise ValueError('No calibration')
    for name,batch in groups.items():
        if not isinstance(batch,dict) or len(batch)<3 or len(batch)%3!=0:raise ValueError('Unbalanced block')
        source=None
        for packet,row in batch.items():
            if packet in table or not packet or set(row)!=set('ABC'):raise ValueError('Non-unique or missing image labels')
            if not all(isinstance(x,str) and x.strip() for x in row.values()):raise ValueError('Missing geometry')
            if source is None:source=Counter(row.values())
            if source!=Counter(row.values()):raise ValueError('Mixed stimuli in block')
            table[packet]=(name,row)
        for key in 'ABC':
            if Counter(row[key] for row in batch.values())!={k:v*(len(batch)//3) for k,v in source.items()}:
                raise ValueError('Unbalanced positions')
        result[name]=dict(distinct_geometry=len(source),reports=0,fully_correct=0,
            same_pairs=0,different_pairs=0,false_differences=0,missed_changes=0,
            uncertain=0,grade_disagreements_on_same=0,preferences_on_identical_block=0,choice={})
    people=set()
    for row in reports:
        person=row['reviewer'].strip().casefold()
        if not person or person in people:raise ValueError('Require independent readers')
        people.add(person)
        if row['packet'] not in table:raise ValueError('Wrong or repeated packet')
        group,key=table.pop(row['packet'])
        data=result[group]
        if not row['evidence'].strip():raise ValueError('Missing evidence')
        if set(row['pairs'])!={'AB','AC','BC'} or set(row['pairs'].values())-{'same','different','unsure'}:
            raise ValueError('Supply all pair outcomes')
        g=row['grades']
        if set(g)!=set('ABC') or any(set(r)!={'volume','closeup'} or set(r.values())-{'pass','fail','unsure'} for r in g.values()):
            raise ValueError('Supply absolute ratings')
        pref=row['preference']
        if pref not in ['A','B','C','AB','AC','BC','tie','unsure']:raise ValueError('Preference')
        if pref not in ('tie','unsure'):
            choices={key[k] for k in pref}
            if len(choices)!=1:raise ValueError('Mixed preferences should be a tie')
            if data['distinct_geometry']==1:data['preferences_on_identical_block']+=1
            pref=choices.pop()
        choices=data['choice']
        choices[pref]=choices.get(pref,0)+1
        data['reports']+=1
        all_good=True
        for (a,b),guess in row['pairs'].items():
            same=key[a]==key[b]
            data['same_pairs' if same else 'different_pairs']+=1
            data['grade_disagreements_on_same']+=int(same and g[a]!=g[b])
            right='same' if same else 'different'
            if guess!=right:
                all_good=False
                if guess=='unsure':data['uncertain']+=1
                elif same:data['false_differences']+=1
                else:data['missed_changes']+=1
        data['fully_correct']+=int(all_good)
    if table:return {'state':'pending','missing':len(table)}
    return dict(state='observed',blocks=result,limit='Repeated images calibrate visibility. Preferences and release are separate questions.')
if __name__=='__main__':
    import sys
    print(json.dumps(check(*[read_json(Path(p)) for p in sys.argv[1:]]),indent=2))
