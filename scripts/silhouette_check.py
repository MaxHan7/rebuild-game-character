"""Signed distances in pixels along normals to open drawing arcs.
Inputs are preprojected visible-region triangles and a hand annotated rim.
Positive means the mesh projects outside the guide. Omit eyes/hair/occluding
neck before projection. Never treats the last mesh edge as a skin boundary
when the usable ray window was left: out-of-window samples are missing.
"""
import numpy as np

def arc_normals(xy,side=1):
    a=np.asarray(xy,dtype='d')
    if a.ndim!=2 or a.shape[1]!=2 or len(a)<2 or not np.all(np.isfinite(a)):
        raise ValueError('Supply a polyline in pixels')
    if side not in (-1,1):raise ValueError('Specify outward side +1 or -1')
    d=np.diff(a,axis=0)
    if np.any(np.linalg.norm(d,axis=1)<1.e-8):raise ValueError('Remove repeated points')
    d/=np.linalg.norm(d,axis=1,keepdims=True)
    tangents=np.vstack([d[0],d[1:]+d[:-1],d[-1]])
    length=np.linalg.norm(tangents,axis=1,keepdims=True)
    if np.min(length)<1.e-8:raise ValueError('Split the turning point')
    return side*tangents[:,::-1]*[1.,-1.]/length

def edges(tris):
    t=np.asarray(tris)
    if t.ndim!=2 or t.shape[1]!=3 or not np.issubdtype(t.dtype,np.integer) or np.any(t<0):
        raise ValueError('Expected triangle indices')
    return np.unique(np.sort(np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),axis=1),axis=0)

def measure(xy,edges,guide,normals,radius=28.):
    p=np.asarray(xy,dtype=float)
    if p.ndim!=2 or p.shape[1]!=2 or not np.isfinite(p).all():raise ValueError('2D pixel coordinates only')
    edges=np.asarray(edges)
    if (edges.ndim!=2 or edges.shape[1]!=2 or not np.issubdtype(edges.dtype,np.integer)
            or np.any(edges<0) or np.any(edges>=len(p))):
        raise ValueError('Expected valid pairs of vertex indices')
    guide=np.asarray(guide,dtype='d');normals=np.asarray(normals,dtype='d')
    if (guide.ndim!=2 or guide.shape[1]!=2 or guide.shape!=normals.shape
            or not np.isfinite(guide).all() or not np.allclose(np.linalg.norm(normals,axis=1),1.)):
        raise ValueError('Provide one unit normal per guide point')
    if not np.isfinite(radius) or radius<=0:raise ValueError('Specify positive search radius')
    a=p[edges[:,0]];b=p[edges[:,1]];delta=b-a
    out=np.full(len(guide),np.nan)
    for i,(g,n) in enumerate(zip(guide,normals)):
        tangent=np.array([-n[1],n[0]])
        v=(a-g)@tangent
        d=delta@tangent
        crossing=(abs(d)>1.e-10)&(np.minimum(v,v+d)<1.e-8)&(np.maximum(v,v+d)>-1.e-8)
        if not crossing.any():continue
        r=a[crossing]-g-delta[crossing]*(v[crossing]/d[crossing])[:,None]
        distance=(r@n).max()
        if abs(distance)<=radius:out[i]=distance
    return out

def summary(d):
    a=np.array(d,float)
    ok=np.isfinite(a)
    if not ok.any():raise ValueError('No guide samples in range')
    return {'valid':int(ok.sum()),'missing':int((~ok).sum()),
            'mean_abs_px':float(np.mean(abs(a[ok]))),'worst_abs_px':float(np.max(abs(a[ok]))),
            'signed_px':np.where(ok,np.round(a,3).astype(object),None).tolist()}

if __name__=='__main__':
    import argparse,json
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('sample',help='NPZ with xy, t, guide, side and optional radius, in original image pixels')
    s=cli.parse_args()
    with np.load(s.sample,allow_pickle=False)as z:
        d=measure(z['xy'],edges(z['t']),z['guide'],arc_normals(z['guide'],z['side'].item()),float(z.get('radius',28)))
    print(json.dumps(summary(d),allow_nan=False,indent=2))
