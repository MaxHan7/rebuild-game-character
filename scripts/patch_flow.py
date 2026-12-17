"""Fair a bounded, irregular triangle patch with surface-area
weights and a screened cotangent Laplacian. The displacement-only
variant leaves the surface untouched with a zero input field.
"""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
def fem(x,t):
    a,b,c=t.T
    n=len(x)
    r=x[b]-x[a];s=x[c]-x[a]
    da=np.linalg.norm(np.cross(r,s),axis=1)
    if da.min()<1.e-11:raise ValueError('Collapsed triangle')
    mass=np.bincount(t.ravel(),np.repeat(da/6.,3),minlength=n)
    row=[];col=[];val=[]
    for _ in range(3):
        w=.5*((x[b]-x[a])*(x[c]-x[a])).sum(1)/da
        row.extend((b,c));col.extend((c,b));val.extend((-w,-w))
        a,b,c=b,c,a
    K=sp.coo_matrix((np.hstack(val),(np.hstack(row),np.hstack(col))),shape=(n,n)).tocsr()
    K=K+sp.diags(-K@np.ones(n))
    return K,mass

def flow(v,t,w,target=None,r=.076,order=1,relax=1.):
    # r is an approximate surface radius in cm. Explicitly distinguish
    # intentional fairing of the original (target=None) from filtering
    # the attempted edit. Zero displacement remains exactly zero.
    # In target mode the outside boundary is prescribed by target. To
    # freeze a protected region, supply the original positions there.
    if v.ndim!=2 or v.shape[1]!=3 or not np.issubdtype(v.dtype,np.floating) or not np.isfinite(v).all():
        raise ValueError('Need finite floating point positions')
    if (t.ndim!=2 or t.shape[1]!=3 or not len(t) or not np.issubdtype(t.dtype,np.integer)
        or t.min()<0 or t.max()>=len(v)):raise ValueError('Invalid triangles')
    if w.shape!=(len(v),) or not np.isfinite(w).all() or w.min()<0:raise ValueError('Mask')
    if not np.isfinite(r) or r<=0 or order not in (1,2) or not np.isfinite(relax):
        raise ValueError('Check radius, order and relaxation')
    if target is not None and (target.shape!=v.shape or not np.issubdtype(target.dtype,np.floating)
                                or not np.isfinite(target).all()):raise ValueError('Invalid target')
    ids=w>1.e-3
    L,m=fem(v,t)
    bad=np.flatnonzero(ids & (m<=0))
    if len(bad):raise ValueError(f'{len(bad)} active vertices not on the patch, first is {bad[0]}')
    if not ids.any():return (v if target is None else target).copy()
    if order==2:L=L@sp.diags(1./np.maximum(m,1.e-7))@L
    M=sp.diags(m/np.maximum(w*r,1.e-5)**(2*order))
    A=(L+M)[ids,:][:,ids].tocsc()
    z=v if target is None else target-v
    move=splu(A).solve((-L@z)[ids])
    v1=(v if target is None else target).copy()
    v1[ids]+=relax*move
    return v1

def arc(v,t,g,steps=(.079,.063),mode=1):
    q=v.copy()
    for r in steps:q=flow(q,t,g,r=r,order=mode)
    return q
