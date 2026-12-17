import unittest,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from adaptive_skin import layers,refine,replay
from patch_flow import flow
class Refinement(unittest.TestCase):
    def setUp(self):
        self.v=np.array([[0,0,0],[1,0,0],[0,1,0],[1,1,0]],float)
        self.f=np.array([[0,1,2],[2,1,3]])
        self.uv=self.v[self.f,:2]
        self.uv[1,:,0]+=2.
    def test_seam_and_area(self):
        w=np.array([0.,1.,0.,0.])
        v,t,u,g,cuts,own=layers(self.v,self.f,self.uv,w,[0.,.34],1.)
        self.assertTrue(np.array_equal(v,replay(self.v,cuts)))
        self.assertTrue(np.array_equal(v[t][:,:,1],u[:,:,1]))
        self.assertTrue(np.array_equal(v[t][:,:,0]+own[:,None]*2,u[:,:,0]))
        a,b,c=v[t].transpose(1,0,2);da=np.cross(b-a,c-a)[:,2]
        self.assertTrue((da>0).all())
        self.assertAlmostEqual(da.sum(),2.)
        edges=np.sort(np.stack([t,np.roll(t,1,axis=1)],axis=2).reshape(-1,2),axis=1)
        e,n=np.unique(edges,axis=0,return_counts=True)
        self.assertLessEqual(n.max(),2)
        for i,j in e[n==1]:
            self.assertTrue(any(v[i,a]==v[j,a] and v[i,a] in (0.,1.) for a in range(2)))
    def test_fixed_and_zero(self):
        w=np.array([1.,1.,0.,0.])
        self.assertTrue(np.array_equal(flow(self.v,self.f,w,self.v),self.v))
        self.assertTrue(np.array_equal(flow(self.v,self.f,w)[2:],self.v[2:]))
    def test_edit_must_touch_surface(self):
        v=np.vstack([self.v, [1.,1.,1.]])
        w=np.array([1.,1.,1.,1.,0.])
        self.assertTrue(np.array_equal(flow(v,self.f,w)[4],v[4]))
        w[-1]=.5
        for order in (1,2):
            with self.assertRaisesRegex(ValueError,'not on the patch'):
                flow(v,self.f,w,order=order)
    def test_empty_and_input_validation(self):
        n=np.zeros(4)
        self.assertTrue(np.array_equal(flow(self.v,self.f,n),self.v))
        for extra in ({'r':0.},{'order':3},{'target':np.zeros((1,3))},{'target':self.v*np.nan}):
            with self.assertRaises(ValueError):flow(self.v,self.f,n,**extra)
        for bad in (self.f[:0],self.f-1,self.f+1):
            with self.assertRaises(ValueError):flow(self.v,bad,n)
    def test_all_rotations(self):
        for r in range(3):
            for cap in (0.,1.05):
                v,f,u,c,p=refine(self.v,np.roll(self.f,r,axis=1),np.roll(self.uv,r,axis=1),np.ones(4),cap)
                a,b,d=v[f].transpose(1,0,2)
                area=np.cross(b-a,d-a)[:,2]
                self.assertTrue((area>0.).all())
                self.assertAlmostEqual(area.sum(),2.)

    def test_fit_correspondence_and_zero(self):
        from project_patch import project,expansion
        w=np.array([1.,1.,0.,0.])
        v,f,uv,g,cuts,owner=layers(self.v,self.f,self.uv,w,[0.,.3])
        self.assertTrue(np.allclose(expansion(4,cuts)@self.v,v))
        same,op=project(self.v,self.f,v,f,g,cuts)
        self.assertTrue(np.array_equal(same,self.v))
        y=self.v.copy();y[1,2]=.09
        result,_=project(self.v,self.f,op@y,f,g,cuts,0.,0.)
        self.assertTrue(np.allclose(result,y,atol=1.e-12))
        bad=v.copy();bad[2,2]=.13
        with self.assertRaises(ValueError):project(self.v,self.f,bad,f,g,cuts)
