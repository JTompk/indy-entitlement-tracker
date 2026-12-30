"""One z14 tile: footprints + measured heights -> roofs, tiers and trees (web mercator)."""
import numpy as np,json,gzip,glob,sys,os,math,time,pickle
from rasterio import features
from rasterio.transform import from_origin
from scipy import ndimage as nd
from shapely.geometry import Polygon,shape,MultiPolygon
from shapely import affinity,make_valid,set_precision
from shapely.strtree import STRtree
import ras
R,T,M,N,RES=ras.R,ras.T,ras.M,ras.N,ras.RES
K=math.cos(math.radians(39.77))          # metres per mercator unit here
PX=RES*K
_f=None
def feet():
    global _f
    if _f is None:
        if not os.path.exists('foot.pkl'):
            by={}
            for f in sorted(glob.glob('foot/*.gz')):
                for i,rs in json.load(gzip.open(f,'rt')):
                    r=[np.array(q,'f8') for q in rs if len(q)>3]
                    if not r:continue
                    c=(r[0].min(0)+r[0].max(0))/2
                    by.setdefault((int((c[0]+R)//T),int((R-c[1])//T)),[]).append((i,r))
            pickle.dump(by,open('foot.pkl','wb'))
        _f=pickle.load(open('foot.pkl','rb'))
    return _f
def frame(p):
    """angle of the building's main axis: length-weighted edge direction, folded to 90 degrees"""
    c=np.asarray(p.exterior.coords);d=np.diff(c,axis=0);l=np.hypot(*d.T);a=np.arctan2(d[:,1],d[:,0])
    s=(l**2*np.exp(4j*a)).sum();t=np.angle(s)/4
    u,v=np.array([math.cos(t),math.sin(t)]),np.array([-math.sin(t),math.cos(t)])
    q=c@np.stack([u,v],1);w=np.ptp(q,axis=0)
    return t if w[0]>=w[1] else t+math.pi/2
def square(p,t):
    """straighten a traced outline to the building's own axes"""
    o=p.centroid;q=affinity.rotate(p,-t,origin=o,use_radians=True).simplify(1.5/K)
    if q.is_empty or q.geom_type!='Polygon':return None
    c=np.asarray(q.exterior.coords)[:-1];n=len(c)
    if n<4:return None
    e=np.roll(c,-1,0)-c;ang=np.degrees(np.arctan2(e[:,1],e[:,0]))
    kind=[('H' if min(abs(a)%180,180-abs(a)%180)<24 else 'V' if abs(abs(a)-90)<24 else 'D') for a in ang]
    out=[]
    for i in range(n):
        a,b=kind[i-1],kind[i];p0,p1,p2=c[i-1],c[i],c[(i+1)%n]
        lo=lambda k,s,f:(s[1]+f[1])/2 if k=='H' else (s[0]+f[0])/2
        if a==b!='D':
            m0,m1=lo(a,p0,p1),lo(b,p1,p2)
            if abs(m0-m1)<1.2/K:continue
            out+=[(p1[0],m0),(p1[0],m1)] if a=='H' else [(m0,p1[1]),(m1,p1[1])]
        else:
            x,y=p1
            for k,s,f in((a,p0,p1),(b,p1,p2)):
                if k=='H':y=lo(k,s,f)
                if k=='V':x=lo(k,s,f)
            out.append((x,y))
    if len(out)<4:return None
    r=Polygon(out)
    if not r.is_valid:r=r.buffer(0)
    if r.geom_type!='Polygon' or r.is_empty or abs(r.area/q.area-1)>.35:r=q
    return affinity.rotate(r,t,origin=o,use_radians=True)
def roof(X,Y,h,t,wt):
    """best of flat / gable along / gable across / hip, fitted to the measured surface"""
    u=X*math.cos(t)+Y*math.sin(t);v=-X*math.sin(t)+Y*math.cos(t)
    uc,L=(u.min()+u.max())/2,np.ptp(u)/2+RES/2;vc,W=(v.min()+v.max())/2,np.ptp(v)/2+RES/2
    a,b=abs(u-uc),abs(v-vc);best=None
    shp=(None,1-b/W,1-a/L,np.minimum(1-b/W,(L-a)/W));half=(1,W,L,W)
    for m,s in enumerate(shp):
        w=wt.copy();e,d,r=float(np.median(h)),0.,h-np.median(h)
        for _ in range(4):
            sw=w.sum()
            if sw<1e-3*len(h):break
            hm=(w*h).sum()/sw
            if s is None:e,d=hm,0.
            else:
                sm=(w*s).sum()/sw;d=(w*(s-sm)*(h-hm)).sum()/max(1e-6,(w*(s-sm)**2).sum());d=min(max(d,0),1.2*half[m]*K);e=hm-d*sm
            r=h-e-(d*s if s is not None else 0);k=max(.35,1.5*np.median(abs(r)));w=wt/(1+(np.where(r>0,2*r,r)/k)**2)   # what sticks up is a tree
        sc=np.minimum(abs(r),1.5).mean()+(.12 if s is not None else 0)+(.03 if m==3 else 0)
        if s is not None and d/(half[m]*K)<.12:sc+=1
        if best is None or sc<best[0]:best=(sc,m,e,d)
    return best
def run(x,y):
    B=feet().get((x,y),[]);z=np.load(f'ras/{x}_{y}.npz');H=z['h'].astype('f4')/50;C=z['c'];nod=H<-50;H[nod]=0
    b=ras.box(x,y);tr=from_origin(b[0],b[3],RES,RES)
    P=[]
    for i,r in B:
        p=Polygon(r[0],[q for q in r[1:]])
        if not p.is_valid:
            p=make_valid(p)
            if p.geom_type!='Polygon':
                g=[q for q in getattr(p,'geoms',[]) if q.geom_type=='Polygon']
                if not g:continue
                p=max(g,key=lambda q:q.area)
        P.append((i,p))
    lab=features.rasterize([(p,n+1) for n,(i,p) in enumerate(P)],(N,N),transform=tr,dtype='int32') if P else np.zeros((N,N),'i4')
    med=nd.median_filter(H,5);mean=nd.uniform_filter(H,5);rough=np.sqrt(np.maximum(0,nd.uniform_filter(H*H,5)-mean**2))
    lap=nd.uniform_filter(abs(H-nd.uniform_filter(H,3)),3)
    green=(C[1].astype('i2')*2-C[0]-C[2])
    inner=nd.minimum_filter(lab,3)==nd.maximum_filter(lab,3)
    out=[];sl=nd.find_objects(lab)
    for n,(i,p) in enumerate(P):
        s=sl[n] if n<len(sl) else None
        area=p.area*K*K
        if s is None or area<9:continue
        ms=(lab[s]==n+1);mi=ms&inner[s]
        if mi.sum()<6:mi=ms
        yy,xx=np.nonzero(mi);h=med[s][mi]
        md=float(np.median(h))
        if nod[s][mi].mean()>.4:                                        # outside the survey: keep it, height guessed
            rgb=[int(np.median(C[c][s][mi])) for c in range(3)];t=frame(p);hs=area<420
            e,d,m=(2.6,1.2,1) if area<60 else (3.6,2.2,1) if hs else (5.5,0,0)
            out.append(dict(i=i,c=rgb,a=round(math.degrees(t)%180,1),A=round(area),p=p,b=0,h=e+d,e=e,r=d,m=m,g=1));continue
        if md<1.7 or (h>1.7).mean()<.5:continue                       # gone by the 2025 survey
        rgb=[int(np.median(C[c][s][mi])) for c in range(3)]
        t=frame(p);X=b[0]+(xx+s[1].start+.5)*RES;Y=b[3]-(yy+s[0].start+.5)*RES;ox,oy=p.centroid.coords[0]
        base=dict(i=i,c=rgb,a=round(math.degrees(t)%180,1),A=round(area))
        p90=float(np.percentile(h,90));ruf=float(np.median(lap[s][mi]))
        tree=ruf>.32 and area<700
        la=math.degrees(2*math.atan(math.exp(oy/R*math.pi))-math.pi/2);lo=ox/R*180
        dt=39.7585<la<39.7815 and -86.1725<lo<-86.145
        thin=not dt and area<330 and md>8.3 and md/area**.5>.8 and not (ruf<.12 and np.ptp(np.percentile(h,(20,80)))<.8)   # a house under a tall tree
        if thin or area<520 and np.percentile(h,40)<13:
            wt=1/(1+(lap[s][mi]/.25)**2)
            hh=H[s][mi]
            q25,q75=np.percentile(h,(25,75))
            if thin or (tree and q25>7.5) or (area<380 and md>8.3 and (ruf>.13 or q75-q25>2.2)) or (area<75 and md>5.5):                      # canopy hides the roof: use a plain guess
                hsh=(i*2654435761)%97/97;e,d,m=(2.7,1.6,1) if area<60 else (3.4+2.2*(hsh>.55),2.3,1);g=1
            else:
                sc,m,e,d=roof(X-ox,Y-oy,hh,t,wt);g=0
                if e<2.1:d=max(0,d-(2.1-e));e=2.1
                if (e+d>13 and tree) or (area<380 and e>8.3 and sc>.45) or (area<75 and e>4.6):e,d,m=(2.7,1.5,1) if area<75 else (3.6,2.3,1);g=1
            out.append(dict(base,p=p,b=0,h=e+d if m else e,e=e,r=d if m else 0,m=m if d>.35 else 0,g=g));continue
        # bigger buildings: stack of level tiers wherever the roof steps
        step=2.6 if p90<40 else 4.5
        hs=np.sort(h);bins=np.arange(1.5,hs[-1]+1.5,.5);ct,_=np.histogram(h,bins);sm=nd.gaussian_filter1d(ct.astype('f4'),1.2);need=max(45/PX**2,.03*len(h)) if p90<40 else max(60/PX**2,.012*len(h))
        lv=[]
        for q in np.argsort(-sm):
            v=bins[q]+.25
            if ((h>v-step/2)&(h<v+step/2)).sum()<need:continue
            if all(abs(v-w)>=step for w in lv):lv.append(v)
            if len(lv)>=(4 if p90<40 else 7):break
        lv=sorted(v for v in lv if v>=2.4) or [max(2.6,md)]
        lv=[float(np.median(h[abs(h-v)<step/2])) if (abs(h-v)<step/2).any() else v for v in lv]
        pad=2;W=np.pad(np.where(ms,med[s],-1),pad,constant_values=-1);tt=from_origin(b[0]+(s[1].start-pad)*RES,b[3]-(s[0].start-pad)*RES,RES,RES)
        out.append(dict(base,p=p.simplify(.4/K),b=0,h=lv[0],e=lv[0],r=0,m=0,g=0));prev=lv[0];cnt=0
        for lo,hi in zip(lv,lv[1:]):
            q=W>(lo+hi)/2;q=nd.binary_closing(nd.binary_opening(q,iterations=1),iterations=1)
            for g,v in features.shapes(q.astype('u1'),q,transform=tt):
                g=shape(g);ga=g.area*K*K
                if ga<(26 if p90<40 else 40):continue
                g=Polygon(g.exterior,[k for k in g.interiors if Polygon(k).area*K*K>60])
                g2=square(Polygon(g.exterior),t)
                if g2 is None:continue
                hol=[square(Polygon(k),t) for k in g.interiors]
                for k in hol:
                    if k is not None:
                        d=g2.difference(k)
                        if d.geom_type=='Polygon':g2=d
                if ga<.02*area and hi-lo<3:continue
                kk=make_valid(g2.intersection(p.buffer(.6/K)))
                g2=max([k for k in getattr(kk,'geoms',[kk]) if k.geom_type=='Polygon'],key=lambda k:k.area,default=None)
                if g2 is None:continue
                yy2=features.geometry_mask([g2],W.shape,tt,invert=True)&(W>lo)
                rc=[int(np.median(np.pad(C[c][s],pad)[yy2])) for c in range(3)] if yy2.any() else rgb
                out.append(dict(base,p=g2.simplify(.5/K),b=prev,h=hi,e=hi,r=0,m=0,g=0,c=rc));cnt+=1
                if cnt>14:break
            prev=hi
    # trees: rough, tall and not a building
    blk=nd.maximum_filter(lab,5)>0
    can=(H>3)&(H<42)&~blk&(rough>.45)&(lap>.12)
    can=nd.binary_opening(can,iterations=2)
    bh=nd.maximum_filter(np.where(lab>0,med,0),15);can&=~((bh>13)&(H>9)&(H<bh*1.02))        # smeared edges of tall buildings, not trees
    S=nd.gaussian_filter(np.where(can,H,0),1.6);mx=nd.maximum_filter(S,footprint=np.hypot(*np.ogrid[-5:6,-5:6])<=5)
    py,px=np.nonzero((S==mx)&(S>3)&can);hh=nd.maximum_filter(np.where(can,H,0),3)[py,px]
    order=np.argsort(-hh);G=np.zeros((N,N),bool);TR=[]
    for q in order:
        i,j,t=py[q],px[q],hh[q]
        if G[i,j]:continue
        r=min(6.5,max(1.3,.17*t+.9));k=int(r*.95/PX);G[max(0,i-k):i+k+1,max(0,j-k):j+k+1]|=(np.hypot(*np.ogrid[-min(i,k):min(N-i,k+1),-min(j,k):min(N-j,k+1)])<=k)
        X,Y=b[0]+(j+.5)*RES,b[3]-(i+.5)*RES
        if b[0]+M<=X<b[2]-M and b[1]+M<=Y<b[3]-M:TR.append((X,Y,float(t),r))
    return out,TR
if __name__=='__main__':
    os.makedirs('out',exist_ok=True)
    for a in sys.argv[1:]:
        x,y=map(int,a.split('_'));t=time.time();o,tr=run(x,y);pickle.dump((o,tr),open(f'out/{x}_{y}.pkl','wb'));print(a,len(feet().get((x,y),[])),'footprints ->',len({q['i'] for q in o}),'buildings',len(o),'solids',len(tr),'trees',round(time.time()-t,1),'s',flush=True)
