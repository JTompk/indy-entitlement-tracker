"""Rebuild the big downtown buildings from the 1 ft surface: crisp tiers plus sloped caps."""
import numpy as np,math,pickle,json,sys
from scipy import ndimage as nd
from rasterio import features
from rasterio.transform import from_origin
from shapely.geometry import Polygon,shape,box as sbox
from shapely import affinity,make_valid
import hi,dt
P=hi.P;K=math.cos(math.radians(39.769));M=P*K
def outline(p,t,tol=1.0):
    """trace -> clean outline; snapped square only where the shape really is square"""
    o=p.centroid;q=affinity.rotate(p,-t,origin=o,use_radians=True).simplify(tol/K)
    c=np.asarray(q.exterior.coords)[:-1]
    if len(c)<4:return p.simplify(tol/K)
    e=np.roll(c,-1,0)-c;l=np.hypot(*e.T);a=np.abs(np.degrees(np.arctan2(e[:,1],e[:,0])))%90;off=np.minimum(a,90-a)
    if l[off<13].sum()/l.sum()<.86:return affinity.rotate(q,t,origin=o,use_radians=True)
    import proc
    r=proc.square(p,t)
    return r if r is not None and abs(r.area/p.area-1)<.12 else affinity.rotate(q,t,origin=o,use_radians=True)
def comps(q,tt,amin):
    out=[]
    for g,v in features.shapes(q.astype('u1'),q,transform=tt):
        g=shape(g);a=g.area*K*K
        if a>=amin:out.append(Polygon(g.exterior,[r for r in g.interiors if Polygon(r).area*K*K>70]))
    return sorted(out,key=lambda g:-g.area)
def frame(p):
    import proc;return proc.frame(p)
def cap(h,mask,t,tt,poly):
    """hipped / pyramid / flat-topped cap on the rectangle that fits this piece"""
    yy,xx=np.nonzero(mask);X=tt.c+(xx+.5)*P;Y=tt.f-(yy+.5)*P;o=poly.centroid
    u=((X-o.x)*math.cos(t)+(Y-o.y)*math.sin(t))*K;v=(-(X-o.x)*math.sin(t)+(Y-o.y)*math.cos(t))*K;z=h[yy,xx]
    u0,u1=np.percentile(u,(.7,99.3));v0,v1=np.percentile(v,(.7,99.3));L,W=(u1-u0)/2,(v1-v0)/2;uc,vc=(u0+u1)/2,(v0+v1)/2
    d=np.minimum(L-abs(u-uc),W-abs(v-vc)).clip(0);ok=d>.8;z,d=z[ok],d[ok]
    if len(z)<50:return None
    best=None
    for s in np.r_[np.arange(.2,1.2,.1),np.arange(1.2,4.1,.2)]:
        for f in(.25,.4,.55,.7,.85,1.):
            c=s*f*min(L,W);m=np.minimum(s*d,c);z0=np.median(z-m);e=np.minimum(abs(z-z0-m),6).mean()
            if best is None or e<best[0]:best=(e,s,c,z0)
    flat=np.minimum(abs(z-np.median(z)),6).mean();e,s,c,z0=best
    r=lambda i:[((o.x+((uc+a*(L-i))*math.cos(t)-(vc+b*(W-i))*math.sin(t))/K),(o.y+((uc+a*(L-i))*math.sin(t)+(vc+b*(W-i))*math.cos(t))/K)) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]
    return dict(err=e,flat=flat,z0=z0,rise=c,r0=r(0),r1=r(min(c/s,min(L,W)-.05)),fill=mask.sum()*M*M/(4*L*W))
def crisp(h):
    """the survey smears a tall wall outward; hand those pixels back to the lower side"""
    gy,gx=np.gradient(nd.gaussian_filter(h,2),M);st=np.hypot(gx,gy)>3.2;st=nd.binary_opening(st,iterations=1)
    f=np.where(st,np.inf,h)
    for _ in range(90):
        un=np.isinf(f)
        if not un.any():break
        m=nd.minimum_filter(f,3);ok=un&(m<=h+.3)
        if not ok.any():break
        f[ok]=m[ok]
    f=np.where(np.isinf(f),h,f);up=nd.maximum_filter(f,int(1.3/M)|1);return np.where(st&(up-h<.35*np.maximum(up-f,1e-3)),up,f)
def tidy(g,t,lim=.80):
    """a roof piece as a plain shape: rectangle if it nearly is one, else a firm outline"""
    o=g.centroid;q=affinity.rotate(Polygon(g.exterior),-t,origin=o,use_radians=True);c=np.asarray(q.exterior.coords);a=q.area
    x=np.sort(np.concatenate([np.linspace(u,v,max(2,int(np.hypot(*(v-u))/.4))) for u,v in zip(c[:-1],c[1:])]),0)
    b=q.bounds;best=None
    for k in(0,.6,1.2,2.):
        R=sbox(b[0]+k,b[1]+k,b[2]-k,b[3]-k)
        if R.area>0:
            i=R.intersection(q).area/R.union(q).area
            if best is None or i>best[0]:best=(i,R)
    if best and best[0]>lim:return affinity.rotate(best[1],t,origin=o,use_radians=True)
    return outline(g,t,1.8)
def build(i,p,H,force={}):
    b=p.bounds;pad=12;j0=int((b[0]-hi.X0)/P)-pad;j1=int((b[2]-hi.X0)/P)+pad;i0=int((hi.Y1-b[3])/P)-pad;i1=int((hi.Y1-b[1])/P)+pad
    tt=from_origin(hi.X0+j0*P,hi.Y1-i0*P,P,P);h=crisp(nd.median_filter(np.asarray(H[i0:i1,j0:j1]),7))
    ms=features.geometry_mask([p.buffer(.5)],h.shape,tt,invert=True);t=frame(p);h=np.where(ms,h,-1);v=np.sort(h[ms&nd.binary_erosion(ms,iterations=3)])
    if len(v)<50:return None
    bins=np.arange(1.5,v[-1]+2,.5);ct,_=np.histogram(v,bins);sm=nd.gaussian_filter1d(ct.astype('f4'),1.4);step=3.;need=55/M**2
    lv=[]
    for q in np.argsort(-sm):
        a=bins[q]+.25
        if a<2.6 or ((v>a-1.5)&(v<a+1.5)).sum()<need:continue
        if all(abs(a-w)>=step for w in lv):lv.append(a)
        if len(lv)>=12:break
    lv=sorted(lv) or [float(np.median(v))]
    lv=[float(np.median(v[abs(v-a)<1.4])) for a in lv]
    parts=[dict(p=p.simplify(.35/K),b=0,h=lv[0])];gy,gx=np.gradient(nd.gaussian_filter(h,4),M);gr=np.hypot(gx,gy)
    def rise(region,k,base):
        """walk one piece of the building upward from level k"""
        if k>=len(lv):return
        q=region&(h>lv[k]-min(2.6,.45*(lv[k]-lv[k-1])));r=max(2,int(1.1/M));q=nd.binary_closing(nd.binary_opening(q,iterations=r),iterations=r)&region
        got=False
        for g in comps(q,tt,60):
            m=features.geometry_mask([g],h.shape,tt,invert=True)&q;inn=nd.binary_erosion(m,iterations=int(1.6/M))
            if inn.sum()<30:continue
            got=True;slope=float(((gr[inn]>.22)&(gr[inn]<3.5)).mean());top=np.percentile(h[inn],97)
            c=cap(h,m,t,tt,g) if slope>.42 and top-lv[k]>2.5 else None
            pg=tidy(g,t,.55 if p.area*K*K>20000 and np.median(h[inn])<30 else .80)
            if base+3.4>np.median(h[inn]) or ((g.area<.12*p.area and np.median(h[inn])-base<5 and lv[-1]>30) or (g.area<.05*p.area and np.median(h[inn])-base<7 and p.area*K*K>8000)):continue   # plant rooms and noise
            pg=pg.intersection(p.buffer(.8))
            if pg.is_empty:continue
            if not pg.is_valid:pg=pg.buffer(0)
            if pg.geom_type!='Polygon':pg=max([z for z in pg.geoms if z.geom_type=='Polygon'],key=lambda a:a.area)
            raw=Polygon(g.exterior);plain=len(pg.exterior.coords)<=5;ragged=(pg.area/pg.convex_hull.area<.74 and np.median(h[inn])-base<8) or (not plain and lv[-1]>30 and np.median(h[inn])-base<5.8 and pg.area<.6*p.area)
            if ragged:rise(m,k+1,base);continue
            if c and c['err']<max(1.1,.10*c['rise']) and c['err']<.5*c['flat'] and c['fill']>.78:
                parts.append(dict(p=pg,b=base,h=round(c['z0'],1)));parts.append(dict(p=Polygon(c['r0']),b=round(c['z0'],1),h=round(c['z0']+c['rise'],1),top=Polygon(c['r1'])));continue
            # is this piece mostly at this level, or already higher?
            hq=h[inn];kk=k
            while kk+1<len(lv) and (hq>lv[kk]+1.6).mean()>.93:kk+=1
            parts.append(dict(p=pg,b=base,h=round(lv[kk],1)));rise(m,kk+1,lv[kk])
        if not got:rise(region,k+1,base)
    rise(ms,1,lv[0]);return parts
def sheet(items,H,C,name,cols=2,sz=440):
    from PIL import Image,ImageDraw
    rows=math.ceil(len(items)/cols);W=Image.new('RGB',(cols*(2*sz+14),rows*(sz+24)),'white')
    for n,(i,p,parts,cap_) in enumerate(items):
        b=p.bounds;r=max(b[2]-b[0],b[3]-b[1])/2+14;cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2;j=int((cx-r-hi.X0)/P);k=int((hi.Y1-cy-r)/P);w=int(2*r/P)
        h=np.asarray(H[k:k+w,j:j+w]);g=np.gradient(h,M);s=np.clip(.62+.38*(-g[1]+g[0])/np.hypot(1.2,np.hypot(*g)),0,1);import matplotlib.cm as cm
        a=(cm.viridis(np.clip(h/max(q['h'] for q in parts),0,1))[...,:3]*s[...,None]*255).astype('u1')
        ims=[Image.fromarray(a).resize((sz,sz)),Image.fromarray(np.asarray(C[k:k+w,j:j+w])).resize((sz,sz))]
        for q,im in enumerate(ims):
            d=ImageDraw.Draw(im);f=lambda c:[((x-(cx-r))/(2*r)*sz,((cy+r)-y)/(2*r)*sz) for x,y in c]
            for z in parts:
                d.line(f(z['p'].exterior.coords),fill=(255,60,60) if not z.get('top') else (255,0,255),width=2)
                if z.get('top'):d.line(f(z['top'].exterior.coords),fill=(255,0,255),width=2)
                if q==0:
                    c=z['p'].representative_point();x,y=f([(c.x,c.y)])[0];d.text((x,y),str(round(z['h'])),fill='white')
            W.paste(im,(n%cols*(2*sz+14)+q*(sz+4),n//cols*(sz+24)+20))
        ImageDraw.Draw(W).text((n%cols*(2*sz+14)+4,n//cols*(sz+24)+4),f'{i}  {cap_}',fill='black')
    W.save(name)
if __name__=='__main__':
    H=np.load('hiH.npy',mmap_mode='r');C=np.load('hiC.npy',mmap_mode='r');L=sorted(dt.L,reverse=True);out={};it=[]
    for hh,i,A,n,la,lo in L:
        try:ps=build(i,dt.S[i]['p'],H)
        except Exception as e:print('skip',i,repr(e)[:80]);continue
        if ps:out[i]=ps;it.append((i,dt.S[i]['p'],ps,f'{hh} m  {la},{lo}  parts {len(ps)}'))
    pickle.dump(out,open('towers.pkl','wb'))
    it=[q for q in it if '-s' in sys.argv]
    for k in range(0,len(it),6):sheet(it[k:k+6],H,C,f's_{k//6}.png')
    print(len(out),sum(map(len,out.values())))
