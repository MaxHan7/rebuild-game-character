"""Compare ordered geometry in the same frame. Does not fit or align inputs."""
import argparse,json
from pathlib import Path
import numpy as np
def load(path):
    p=Path(path)
    a=np.load(p,allow_pickle=False) if p.suffix.lower()=='.npy' else np.fromfile(p,'<f4').reshape(-1,3)
    if a.ndim!=2 or a.shape[1]!=3 or not len(a) or not np.isfinite(a).all():
        raise ValueError(f'Expected finite non-empty N x 3 vertices in {path}')
    return a.astype(np.float64)
def stats(a):
    if not len(a):return None
    return dict(n=len(a),rms=float(np.mean(a**2)**.5),p95=float(np.percentile(a,95)),maximum=float(a.max()))
def compare(start,target,result,ids,mm,outside):
    if start.shape!=target.shape or result.shape!=target.shape:raise ValueError('Vertex arrays have different shape')
    if not np.isfinite(mm) or mm<=0 or not np.isfinite(outside) or outside<0:raise ValueError('Invalid units or threshold')
    want=(target-start)*mm
    got=(result-start)*mm
    norm=lambda a:np.linalg.norm(a,axis=-1)
    errors=norm(got-want)
    mask=norm(want)>outside
    rec=[]
    for i in ids:
        if not 0<=i<len(start):raise ValueError(f'Invalid index {i}')
        denom=float(want[i]@want[i])
        proj=float(got[i]@want[i]/denom) if denom>1.e-16 else None
        rec.append(dict(index=i,target_mm=float(norm(want[i])),moved_mm=float(norm(got[i])),direction_ratio=proj,error_mm=float(errors[i])))
    return dict(vertex_count=len(start),points=rec,threshold_mm=outside,changed_error_mm=stats(errors[mask]),outside_motion_mm=stats(norm(got[~mask])),all_error_mm=stats(errors))
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for s in ('start','target','result'):a.add_argument(s)
    a.add_argument('--points',default='')
    a.add_argument('--mm',required=True,type=float)
    a.add_argument('--outside-mm',required=True,type=float)
    p=a.parse_args()
    ids=[int(k) for k in p.points.split(',') if k.strip()]
    print(json.dumps(compare(load(p.start),load(p.target),load(p.result),ids,p.mm,p.outside_mm),allow_nan=False,indent=2))
