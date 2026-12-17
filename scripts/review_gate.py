"""Recheck anonymous PNG packets after collecting independent verdicts.
This script checks recorded findings, it does not conduct a review.
The input supplies the required axes and candidate role for each packet set.
"""
from pathlib import Path
import argparse,json,re
from blind_sets import read_json, reveal

VALUES={'pass','fail','unsure'}

def names(values,field,allow_empty=False):
    if (not isinstance(values,list) or (not allow_empty and not values)
            or any(not isinstance(v,str) or not v or v!=v.strip() for v in values)
            or len(set(values))!=len(values)):
        raise ValueError('Supply unique, nonblank names for '+field)
    return values

def reviewer_id(value):
    if not isinstance(value,str) or not value.strip():raise ValueError('Missing reviewer')
    return value.strip().casefold()

def _grade(group,mapping,role):
    checks=group['checks']
    axes={key:[] for key in checks}
    missing=[]
    for row in group['reports']:
        code=row['packet']
        packet=mapping[code]
        heads={k for k in packet if not k[-1].isdigit()}
        targets={k for k in heads if packet[k]==role}
        if not targets or {k[:-1] for k in targets}!={k[:-1] for k in heads}:
            raise ValueError('Expected candidate in every set')
        # A2 follows A. Every arm of every numbered set needs an explicit grade.
        scores=row.get('scores',{})
        if scores is None:scores={}
        if not isinstance(scores,dict) or set(scores)-heads:raise ValueError('Unexpected score label')
        values={key:[] for key in checks}
        for label in sorted(heads):
            entry=scores.get(label,{})
            if entry is None:entry={}
            if not isinstance(entry,dict) or set(entry)-set(checks):
                raise ValueError('Unexpected score axis')
            for key in checks:
                grade=entry.get(key)
                if grade in (None,''):
                    missing.append(f'{code}/{label}/{key}')
                    grade='unsure'
                if not isinstance(grade,str) or grade not in VALUES:raise ValueError('Unknown grade for '+key)
                if label in targets:values[key].append(grade)
        for key,items in values.items():
            axes[key].append('fail' if 'fail' in items else 'unsure' if 'unsure' in items else 'pass')
    def classify(grades):
        if 'fail' in grades and 'pass' in grades:return 'split'
        if 'unsure' in grades:return 'unsure'
        return grades[0]
    results={k:classify(v) for k,v in axes.items()}
    passed=group['count']>=2 and not missing and set(results.values())=={'pass'}
    out=dict(state='pass' if passed else 'hold',checks=results,grades=axes)
    if missing:out['missing_scores']=missing
    if group['count']<2:out['single_reader']=True
    return out

def _review(root,plan,paired_group=None):
    report={}
    groups=plan['groups']
    if not groups:raise ValueError('No review groups')
    prior=plan.get('prior_reviewers',[])
    if not isinstance(prior,list):raise ValueError('Expected prior reviewer list')
    used={reviewer_id(r) for r in prior}
    seen_packets=set()
    pair_key=None
    for name,group in groups.items():
        if not re.fullmatch('[a-zA-Z0-9_-]+',group['round']):raise ValueError('Bad trial id')
        names(group['checks'],'checks')
        count=group['count']
        if type(count)!=int or count<1:raise ValueError('Bad reviewer count')
        rows=group.get('reports',[])
        if not isinstance(rows,list) or len(rows)>count:raise ValueError('Unexpected report count')
        codes=set()
        for r in rows:
            judge=reviewer_id(r.get('reviewer'))
            packet=r.get('packet')
            if judge in used:raise ValueError('Duplicate reviewer')
            if not packet or packet in seen_packets:raise ValueError('Duplicate or missing packet')
            if not r.get('evidence','').strip():raise ValueError('Missing evidence')
            used.add(judge);seen_packets.add(packet);codes.add(packet)
        if len(rows)<count:
            report[name]=dict(state='pending',need=count,have=len(rows))
            continue
        mapping=reveal(Path(root),group['round'],paired=name==paired_group)
        if set(mapping)!=codes:raise ValueError('Packet set differs from verdicts')
        report[name]=_grade(group,mapping,group['role'])
        if name==paired_group:pair_key=mapping
    return report,pair_key

def evaluate(root,plan):
    report,_=_review(root,plan)
    return dict(accepted=all(r['state']=='pass' for r in report.values()),groups=report)

def paired_grades(root,plan,group,baseline):
    """Verify one A/B packet set once and score both roles against the same key."""
    arm=plan['groups'][group]
    report,key=_review(root,plan,group)
    current=report[group]
    if current['state']=='pending':return current,None,None
    if not baseline or baseline==arm['role']:raise ValueError('Supply two different roles')
    count=len(next(iter(key.values())))//2
    if 'views' in arm and len(names(arm['views'],'views'))!=count:
        raise ValueError('Number of views differs from packet')
    for packet in key.values():
        if {packet['A'],packet['B']}!={baseline,arm['role']}:
            raise ValueError('Expected the declared A/B roles')
    first=sum(packet['A']==baseline for packet in key.values())
    if abs(2*first-len(key))>1:raise ValueError('Unbalanced A/B order')
    return current,_grade(arm,key,baseline),key

def comparison_checks(current,baseline,required):
    checks=current['checks']
    needed=set(required)|{'identity','support','volume'}
    missing=[k for k in checks if k in needed and checks[k]!='pass']
    uncertain=[k for k in checks if {checks[k],baseline['checks'][k]} & {'unsure','split'}]
    lost=[k for k in checks if baseline['checks'][k]=='pass' and checks[k]=='fail'
          and not current.get('single_reader')]
    return missing,uncertain,lost

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('plan',type=Path)
    ns=p.parse_args()
    answer=evaluate(ns.root,read_json(ns.plan))
    print(json.dumps(answer,ensure_ascii=False,indent=2))
    raise SystemExit(0 if answer['accepted'] else 2)
