"""Conforming red/green refinement of a selected triangle set.
Original index order is a prefix. Barycentric interpolation belongs to
the parent triangle, including its own UV seams.  A point operator can
also be used to carry displacements from neighbouring native controls.
"""
import numpy as np

def normals(v,f):
    n=np.zeros_like(v,dtype=float)
    a,b,c=v[f].transpose(1,0,2)
    t=np.cross(b-a,c-a)
    for i in range(3):np.add.at(n,f[:,i],t)
    n/=np.maximum(np.linalg.norm(n,axis=1),1.e-12)[:,None]
    return n

def refine(v,f,uv,g,threshold=0.,tangent=1.):
    v=np.asarray(v,float)
    f=np.asarray(f,int)
    if v.shape!=(len(g),3) or f.ndim!=2 or f.shape[1]!=3:raise ValueError('dimensions')
    uv=np.asarray(uv,float).reshape(len(f),3,2)
    # local order 0,1,2 followed by midpoints 01,12,20
    a=f.ravel();b=f[:,[1,2,0]].ravel()
    key=np.minimum(a,b)*len(v)+np.maximum(a,b)
    codes,inv=np.unique(key,return_inverse=True)
    edges=np.c_[codes//len(v),codes%len(v)]
    lengths=np.linalg.norm(v[edges[:,0]]-v[edges[:,1]],axis=1)
    inside=np.maximum(*g[edges].T)
    take=(inside>.0001)&(lengths>threshold)
    if not take.any():raise ValueError('No selected edges')
    ix=np.full(len(edges),-1,int)
    cut=edges[take]
    ix[take]=np.arange(len(cut))+len(v)
    marks=ix[inv].reshape(-1,3)
    bits=((marks>=0)*[1,2,4]).sum(1)
    # Incoming order is retained.  At a green boundary with two split
    # edges choose the shorter diagonal in the unsplit quadrilateral.
    child=[];tex=[];owner=[]
    triangles=np.c_[f,marks]
    uv6=np.concatenate([uv,.5*(uv+uv[:,[1,2,0]])],axis=1)
    def add(k,t):
        if len(k)==0:return
        q=np.array(t)
        child.append(triangles[k][:,q].reshape(-1,3))
        tex.append(uv6[k][:,q].reshape(-1,3,2))
        owner.append(np.repeat(k,len(q)))
    add(np.flatnonzero(bits==0),[[0,1,2]])
    add(np.flatnonzero(bits==7),[[0,3,5],[3,1,4],[5,4,2],[3,4,5]])
    i,j=cut.T
    m=.5*(v[i]+v[j])
    linear=np.vstack([v,m])
    for r in range(3):
        a,b,c=r,(r+1)%3,(r+2)%3
        e,h=3+a,3+b
        add(np.flatnonzero(bits==(1<<r)),[[a,e,c],[e,b,c]])
        rows=np.flatnonzero(bits==((1<<a)+(1<<b)))
        four=linear[triangles[rows][:,[a,e,h,c]]]
        left=np.linalg.norm(four[:,0]-four[:,2],axis=1)<np.linalg.norm(four[:,1]-four[:,3],axis=1)
        add(rows[left],[[e,b,h],[a,e,h],[a,h,c]])
        add(rows[~left],[[e,b,h],[a,e,c],[e,h,c]])
    t=np.concatenate(child)
    parent=np.concatenate(owner)
    inside=inside[take]
    # Endpoint-preserving Hermite midpoint from the two tangent planes.
    d=np.zeros_like(m)
    if tangent:
        n=normals(v,f)
        e=v[j]-v[i]
        def normal(k):return (n[k]*e).sum(1)[:,None]*n[k]
        d=.125*(normal(j)-normal(i))*np.clip(inside[:,None],0.,1.)*tangent
        # Sharp overhangs and slivers must not flip.
        for _ in range(10):
            proposed=np.vstack([v,m+d])
            a,b,c=proposed[t].transpose(1,0,2)
            A,B,C=linear[t].transpose(1,0,2)
            n0=np.cross(B-A,C-A);n1=np.cross(b-a,c-a)
            bad=(n1*n0).sum(1)<.45*(n0*n0).sum(1)
            if not bad.any():break
            reduce=np.unique(t[bad]);reduce=reduce[reduce>=len(v)]-len(v)
            d[reduce]*=.5
        else:raise ValueError('Inverted child')
    return np.vstack([v,m+d]),t,np.concatenate(tex),cut,parent

def lift(data,cut):
    return np.concatenate([data,(data[cut[:,0]]+data[cut[:,1]])*.5])

def replay(data,cuts):
    for cut in cuts:data=lift(data,cut)
    return data

def layers(v,f,uv,g,steps,tangent=1.):
    parent=np.arange(len(f))
    scalar=g.copy()
    cuts=[]
    for step in steps:
        v,f,uv,ab,p=refine(v,f,uv,scalar,step,tangent)
        parent=parent[p];cuts.append(ab)
        scalar=lift(scalar,ab)
    return v,f,uv,scalar,cuts,parent
