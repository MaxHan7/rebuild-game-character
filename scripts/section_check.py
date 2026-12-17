"""Probe comparable surface envelopes in a fixed frame, without fitting.
Input NPZs have v (N,3) and t (M,3), in a common orthonormal coordinate
system. Choose the intended outer skin triangles only. A probe plane
contains a fan of rays. Positive angle turns from side towards front.
"""
import argparse,json
from pathlib import Path
import numpy as np

def unit(a):
    a=np.asarray(a,float)
    if a.shape!=(3,) or not np.isfinite(a).all() or np.linalg.norm(a)<1.e-10:
        raise ValueError('invalid direction')
    return a/np.linalg.norm(a)

def fan(v,t,origin,side,front,levels,degrees):
    v=np.asarray(v,float);t=np.asarray(t)
    if v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all():raise ValueError('bad coordinates')
    if t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in 'ui' or t.size==0 or t.min()<0 or t.max()>=len(v):raise ValueError('bad triangles')
    s=unit(side);f=unit(front);u=unit(np.cross(s,f))
    if abs(f@s)>1e-5:raise ValueError('side and front must be perpendicular')
    origin=np.asarray(origin,float)
    if origin.shape!=(3,) or not np.isfinite(origin).all():raise ValueError('bad origin')
    levels=np.asarray(levels,float);degrees=np.asarray(degrees,float)
    if not all(a.ndim==1 and len(a) and np.isfinite(a).all() for a in (levels,degrees)):raise ValueError('bad section grid')
    a=np.deg2rad(degrees)
    rays=np.c_[np.cos(a),np.sin(a)]
    points=(v-origin)@np.stack([s,f,u],axis=1)
    z=points[:,2]
    edges=t[:,[0,1,2,0]]
    out=np.full((len(levels),len(degrees)),np.nan)
    low,high=z[t].min(1),z[t].max(1)
    for j,h in enumerate(levels):
        # Half-open ownership for vertices in a sampling plane.
        part=edges[(low<=h)&(high>h)]
        if not len(part):continue
        inside=z[part]<=h
        r,c=np.where(inside[:,:-1]!=inside[:,1:])
        i,k=part[r,c],part[r,c+1]
        f0=(h-z[i])/(z[k]-z[i])
        intersections=points[i,:2]+f0[:,None]*(points[k,:2]-points[i,:2])
        p,q=intersections.reshape(-1,2,2).transpose(1,0,2)
        e=q-p
        det=rays[None,:,0]*e[:,1,None]-rays[None,:,1]*e[:,0,None]
        good=abs(det)>1.e-11
        det=np.where(good,det,1.)
        length=(p[:,0]*e[:,1]-p[:,1]*e[:,0])[:,None]/det
        t1=(p[:,0,None]*rays[None,:,1]-p[:,1,None]*rays[None,:,0])/det
        hit=good&(t1>=-1.e-7)&(t1<=1.+1.e-7)&(length>0.)
        out[j]=np.where(hit.any(0),np.where(hit,length,-np.inf).max(0),np.nan)
    return out

def report(a,b,scale):
    if not np.isfinite(scale) or scale<=0.:raise ValueError('scale must be positive')
    if a.shape!=b.shape:raise ValueError('incompatible sections')
    d=(b-a)*scale
    hit=np.isfinite(d)
    if not hit.any():raise ValueError('no common hits')
    i,j=np.unravel_index(np.nanargmin(d),d.shape)
    as_list=lambda q:np.where(np.isfinite(q),q.round(4).astype(object),None).tolist()
    return dict(valid=int(hit.sum()),missing=int((~hit).sum()),worst_loss_index=[int(i),int(j)],
                min_change_mm=float(np.nanmin(d)),max_change_mm=float(np.nanmax(d)),
                from_mm=as_list(a*scale),to_mm=as_list(b*scale),change_mm=as_list(d))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('first',type=Path);cli.add_argument('second',type=Path)
    cli.add_argument('grid',type=Path,help='JSON with origin, side, front, levels, degrees and mm_per_unit')
    arg=cli.parse_args()
    obj=json.loads(arg.grid.read_text(encoding='utf-8-sig'))
    mm=obj.pop('mm_per_unit')
    def get(p):
        with np.load(p,allow_pickle=False)as data:return fan(data['v'],data['t'],**obj)
    print(json.dumps(dict(grid=obj,result=report(get(arg.first),get(arg.second),mm)),allow_nan=False,indent=2))
