"""Additional per-layer checks after the ordinary anonymous comparison."""
import argparse
import json
import math
from pathlib import Path
from compare_pair import compare
from blind_sets import read_json


def assess(result, plan):
    config = plan.get('face_layer', {})
    stage = config.get('stage')
    if stage not in ('identity', 'structure', 'tissue', 'precision'):
        raise ValueError('Unknown face layer')
    guards = config.get('guards', {})
    target = config.get('target')
    if not isinstance(guards, dict) or not {'cross_section', 'held_view', 'protected'} <= guards.keys():
        raise ValueError('Missing protection axes')
    names = [target, *guards.values()]
    if not all(isinstance(k, str) and k.strip() for k in names) or len(set(names)) != len(names):
        raise ValueError('Use distinct metrics')
    metrics = plan['comparison'].get('metrics', {})
    missing, changes, losses = [], {}, []
    for name in names:
        row = metrics.get(name, {})
        if not all(k in row for k in ('base', 'new', 'best', 'tolerance')):
            missing.append(name)
            continue
        a, b, tol = (row[k] for k in ('base', 'new', 'tolerance'))
        if not all(type(x) in (int, float) and math.isfinite(x) for x in (a, b, tol)):
            raise ValueError('Invalid measurement')
        if tol < 0 or row['best'] not in ('min', 'max'):
            raise ValueError('Invalid tolerance or direction')
        gain = a - b if row['best'] == 'min' else b - a
        changes[name] = gain
        if gain < -tol:
            losses.append(name)
    action = result['action']
    improved = target in changes and changes[target] > metrics[target]['tolerance']
    if losses:
        action = 'revert'
    elif action == 'local_candidate' and (missing or not improved):
        action = 'hold'
    return dict(action=action, stage=stage, gains=changes, missing=missing,
                regressions=losses, target_improved=improved, comparison=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    report = read_json(args.report)
    outcome = assess(compare(args.root, report), report)
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(0 if outcome['action'] == 'local_candidate' else 2)
