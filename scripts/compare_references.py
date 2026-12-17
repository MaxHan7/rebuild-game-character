"""Fold explicit, independent A/B judgements back onto anonymous packets.
This reads completed trial reports. It cannot score a face or release an asset.
"local_candidate" never means the absolute close-up gate has been passed.
"""
from pathlib import Path
import argparse
import json
from blind_sets import read_json
from review_gate import comparison_checks, names, paired_grades

def compare(root,plan,group="trial"):
    if group not in plan['groups']:
        raise ValueError('Missing trial')
    trial=plan['groups'][group]
    grade,baseline,key=paired_grades(root,plan,group,trial.get('baseline'))
    if grade['state']=='pending':
        return {'action':'pending','absolute':grade}
    if not trial['hypothesis'].strip():
        raise ValueError('Explain the proposed observation')
    axes,views=names(trial['axes'],'axes'),trial['views']
    classifications=[names(trial[k],k,allow_empty=True) for k in ('known','held_out','adjacent')]
    all_views=[x for block in classifications for x in block]
    if sorted(views)!=sorted(all_views):
        raise ValueError('Classify each view exactly once')
    if set(views).intersection(names(trial['auxiliary'],'auxiliary')):
        raise ValueError('An auxiliary view cannot count as a test')
    if trial['regression'] not in ('pass','fail','unsure'):
        raise ValueError('Invalid adjacent region grade')
    if not trial['regression_evidence'].strip():
        raise ValueError('Record observed regressions or confirm absence')
    votes={a:[] for a in axes}
    for report in trial['reports']:
        pack=key[report['packet']]
        preference=report.get('preference',{})
        if not isinstance(preference,dict) or set(preference)-set(axes):
            raise ValueError('Unexpected comparison axis')
        for a in axes:
            value=preference.get(a,'unsure')
            if value not in ('A','B','tie','unsure'):
                raise ValueError('Answer A/B/tie/unsure for each comparison')
            if value in ('A','B'):
                value='extra' if pack[value]==trial['role'] else 'base'
            votes[a].append(value)
    consensus={a:v[0] if len(set(v))==1 else 'split' for a,v in votes.items()}
    missing,uncertain,lost=comparison_checks(grade,baseline,[])
    blockers=[]
    if trial['count']<2: blockers.append('single_reader')
    if not trial['held_out']:blockers.append('no_unseen_view')
    if not trial.get('crosscheck','').strip():blockers.append('needs_independent_crosscheck')
    if trial['regression']!='pass':blockers.append('regression_or_uncertainty')
    if grade['checks'].get('identity')!='pass':blockers.append('identity_unverified')
    if 'support' in missing:blockers.append('support_unverified')
    if 'volume' in missing:blockers.append('volume_unverified')
    if uncertain:blockers.append('inconclusive_grades')
    if lost:blockers.append('lost_pass')
    if set(consensus.values())!={'extra'}:blockers.append('no_joint_advantage')
    return dict(action='diagnosis_only' if blockers else 'local_candidate',
                votes=votes,consensus=consensus,blockers=blockers,uncertain=uncertain,
                lost=lost,baseline=baseline,absolute=grade)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('plan',type=Path)
    p.add_argument('--group',default='trial')
    ns=p.parse_args()
    result=compare(ns.root,read_json(ns.plan),ns.group)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['action']=='local_candidate' else 2)
