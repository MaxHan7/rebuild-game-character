"""Classify independent baseline vs candidate trials. Does not judge images.
A number alone can never authorise promotion. The ordinary absolute gate is
reported separately and is not replaced by a successful local comparison.
"""
from pathlib import Path
import argparse,json,math
from review_gate import comparison_checks, names, paired_grades
from blind_sets import read_json

def compare(root,plan,group='volume'):
    arm=plan['groups'][group]
    cfg=plan['comparison']
    base=cfg['baseline']
    intent=names(cfg['required'],'required')
    if not set(intent)<=set(arm['checks']):raise ValueError('Define minimum axes before the trial')
    current,other,key=paired_grades(root,plan,group,base)
    if current['state']=='pending':return {'action':'pending','absolute':current}
    preferences=[]
    for row in arm['reports']:
        ids=key[row['packet']]
        prefer=row.get('preference','unsure')
        if prefer not in ('A','B','tie','unsure'):raise ValueError('Invalid preference')
        preferences.append('new' if prefer in ids and ids[prefer]==arm['role'] else 'base' if prefer in ids else prefer)
    missing,uncertain,lost=comparison_checks(current,other,intent)
    gains=[]
    for k,m in cfg.get('metrics',{}).items():
        a,b=m['base'],m['new']
        if not all(type(x) in (int,float) and math.isfinite(x) for x in (a,b)) or m['best'] not in ('min','max'):
            raise ValueError('Invalid diagnostic metric')
        if a!=b and (b<a)==(m['best']=='min'):gains.append(k)
    status=cfg.get('assembly','unsure')
    neighborhood=cfg.get('adjacent','unsure')
    if any(x not in ('pass','fail','unsure')for x in [status,neighborhood]):raise ValueError('Invalid check')
    if status=='fail' or neighborhood=='fail' or lost or (len(preferences)>=2 and set(preferences)=={'base'}):
        action='revert'
    elif (status!='pass' or neighborhood!='pass' or missing or uncertain or
          len(preferences)<2 or set(preferences)!={'new'}):
        action='hold'
    else:action='local_candidate'
    return dict(action=action,preferences=preferences,lost=lost,not_passed=missing,uncertain=uncertain,
                metrics_improved=gains,metric_counterexample=bool(gains and action=='revert'),
                baseline=other,absolute=current)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('plan',type=Path)
    p.add_argument('--group',default='volume')
    opt=p.parse_args()
    data=read_json(opt.plan)
    result=compare(opt.root,data,opt.group)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['action']=='local_candidate' else 2)
