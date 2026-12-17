"""Compare scene renders using display-referred sRGB luminance. No alignment, tone adjustment, or image modification."""
import argparse,json
from PIL import Image
import numpy as np
def read(p):
    with Image.open(p) as im:
        if im.mode not in ['RGB','RGBA','L']:raise ValueError('Expected 8-bit RGB, opaque RGBA or grayscale')
        if im.mode=='RGBA' and im.getextrema()[3][0]!=255:raise ValueError('Composite over the intended background in the renderer first')
        v=np.asarray(im.convert('RGB'),dtype=np.float32)/255
    v=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
    return v@np.array([.2126,.7152,.0722],dtype=np.float32)
def measure(a,b,regions):
    if a.shape!=b.shape:raise ValueError('Frame sizes differ')
    h,w=a.shape
    out={'frame_size':[w,h],'regions':{}}
    def stats(x):return dict(median=float(np.median(x)),mean=float(np.mean(x)),p95=float(np.percentile(x,95)),p05=float(np.percentile(x,5)))
    for s in regions:
        name,box=s.split('=',1)
        if not name or name in out['regions']:raise ValueError('Region names must be distinct')
        x,y,r,d=map(int,box.split(','))
        if not (0<=x<r<=w and 0<=y<d<=h):raise ValueError('Box must fit both images')
        p,q=stats(a[y:d,x:r]),stats(b[y:d,x:r])
        out['regions'][name]=dict(box=[x,y,r,d],baseline=p,variant=q,delta_median=q['median']-p['median'])
    return out
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('baseline');a.add_argument('variant')
    a.add_argument('--region',action='append',required=True)
    p=a.parse_args()
    print(json.dumps(measure(read(p.baseline),read(p.variant),p.region),allow_nan=False,indent=2))
