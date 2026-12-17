"""Project an auxiliary high-resolution local sculpt onto the original
game skin, retaining the correspondence order and untouched vertices.
No correspondence is guessed. Every new point stores its two parents.
Distances quantify representation loss, not perceptual quality.
"""
from pathlib import Path
import hashlib,json
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from patch_flow import fem

def expansion(n,cuts):
    B=sp.eye(n,format='csr')
    for a in cuts:
        if a.ndim!=2 or a.shape[1]!=2 or a.min()<0 or a.max()>=B.shape[0]:
            raise ValueError('Invalid interpolation history')
        B=sp.vstack((B,(B[a[:,0]]+B[a[:,1]])*.5),format='csr')
    return B

def project(v,f,y,t,g,ab,radius=.042,edge=.031):
    B=expansion(len(v),ab)
    x=B@v
    if y.shape!=x.shape:raise ValueError('Vertex order')
    use=g[:len(v)]>0.
    lock=np.flatnonzero(~use)
    if np.any(np.linalg.norm((y-x)[g==0.],axis=1)>2.e-5):raise ValueError('Unrelated motion')
    ids=np.flatnonzero(use)
    # Bound the fit at the outer support of the mask. Primitive skin
    # seams and components that do not move are explicitly held fixed.
    S=B[:,ids]
    L0,_=fem(v,f)
    L,a=fem(x,t)
    w=sp.diags(a)+L*(edge*edge)
    K=S.T@w@S+radius*radius*L0[ids,:][:,ids]
    delta=splu(K.tocsc()).solve(S.T@(w@(y-x)))
    out=v.copy();out[ids]+=delta
    if not np.array_equal(out[lock],v[lock]):raise ValueError('Locked motion')
    return out,B

def measure(x,y,q,t,mask):
    def summary(v):
        return np.round(np.percentile(v,[50,90,95,99,100]),6).tolist()
    def normals(v):
        p=v[t];z=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        return z/np.maximum(np.linalg.norm(z,axis=1),1.e-16)[:,None]
    target=normals(y)
    ids=mask[t].min(1)>.25
    def one(a):
        d=np.linalg.norm((y-a)[mask>.25],axis=1)
        ang=np.rad2deg(np.arccos(np.clip((normals(a)[ids]*target[ids]).sum(1),-1.,1.)))
        return dict(distance_mm=summary(d*10),angle_deg=summary(ang),rms_mm=round(float(np.mean(d*d)**.5*10),5))
    return dict(percentiles=[50,90,95,99,100],before=one(x),after=one(q))

def fit(folder,f,**opts):
    p=folder/'sculpt.npz'
    doc=json.loads((folder/'patch.json').read_text())
    if hashlib.sha256(p.read_bytes()).hexdigest()!=doc['sha']:raise ValueError('Study digest')
    s=dict(np.load(p));v=s['control'].astype(float);y=s['v'].astype(float);g=s['mask'];t=s['t']
    ab=[s['cut'+str(i)]for i in range(int(s['count']))]
    out,B=project(v,f,y,t,g,ab,**opts)
    report=measure(B@v,y,B@out,t,g)
    report.update(base=str(s['base']),weights=opts,file_sha=doc['sha'])
    return out,g[:len(v)],report
