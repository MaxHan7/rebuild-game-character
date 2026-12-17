"""Test a local edit against its zero-strength control and protected
vertices, without rigid registration. All three inputs share the same
vertex order, topology and frame. Supply coordinates as N x 3 .npy or
packed little-endian float32 triples. Protected mask is a boolean .npy.
"""
import argparse, hashlib, json
import numpy as np
from shape_delta import load, stats

def audit(start,zero,edited,protected,mm,noise_mm):
    xyz=[]
    for x in (start,zero,edited):
        a=np.asarray(x)
        if (a.ndim!=2 or a.shape[1]!=3 or not a.shape[0] or
            a.dtype.kind not in 'fiu' or not np.isfinite(a).all()):
            raise ValueError('Expected finite N x 3 numeric coordinates')
        xyz.append(a.astype('<f8'))
    a,b,c=xyz
    mask=np.asarray(protected)
    if a.shape!=b.shape or a.shape!=c.shape:raise ValueError('Vertex count mismatch')
    if mask.shape!=(len(a),) or mask.dtype.kind!='b' or not mask.any() or mask.all():
        raise ValueError('Need a non-empty boolean mask and an editable region')
    if not np.isfinite(mm) or mm<=0 or not np.isfinite(noise_mm) or noise_mm<0:
        raise ValueError('Invalid units or tolerance')
    def digest(x):
        return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()
    def measure(x,subset):
        ids=np.flatnonzero(subset)
        d=(x[ids]-a[ids])*mm
        e=np.linalg.norm(d,axis=1)
        if not np.isfinite(e).all():raise ValueError('Overflow measuring displacements')
        i=int(e.argmax())
        return dict(stats(e),over=int((e>noise_mm).sum()),index=int(ids[i]),delta_mm=d[i].tolist())
    off=measure(b,np.ones(len(a),bool))
    other=measure(c,mask)
    active=measure(c,~mask)
    errors=[]
    if off['over']:errors.append('zero_drift')
    if other['over']:errors.append('protected_motion')
    if not active['over']:errors.append('no_effect')
    return dict(ok=not errors,errors=errors,mm_per_unit=mm,noise_mm=noise_mm,
                zero=off,protected=other,active=active,
                sha256={k:digest(x) for k,x in zip(('start','zero','edited','mask'),(a,b,c,mask))})
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('start','zero','edited','mask'):p.add_argument(key)
    p.add_argument('--mm',required=True,type=float)
    p.add_argument('--noise-mm',required=True,type=float)
    x=p.parse_args()
    result=audit(load(x.start),load(x.zero),load(x.edited),
                 np.load(x.mask,allow_pickle=False),x.mm,x.noise_mm)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))
    raise SystemExit(0 if result['ok'] else 2)
