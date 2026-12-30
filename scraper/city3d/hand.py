"""Downtown buildings modelled by hand over the 1 ft survey and the 2026 photo. Heights left as None are read from the survey."""
import numpy as np,pickle,dt,hi,tower
from shapely.geometry import Polygon
from rasterio import features
P,K,M=hi.P,tower.K,tower.M
def cell(i,sz=440):
    b=dt.S[i]['p'].bounds;r=max(b[2]-b[0],b[3]-b[1])/2+14;cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
    return lambda x,y:(cx-r+x/sz*2*r,cy+r-y/sz*2*r)
def sig(x,y):
    cx,cy=hi.mx(-86.16045),hi.my(39.76365);r=95/.7686;return (cx-r+x/1000*2*r,cy+r-y/1000*2*r)
def med(H,ring,q=50):
    p=Polygon(ring).buffer(-1.5/K)
    if p.is_empty:p=Polygon(ring)
    b=p.bounds;j0,j1=int((b[0]-hi.X0)/P),int((b[2]-hi.X0)/P)+1;i0,i1=int((hi.Y1-b[3])/P),int((hi.Y1-b[1])/P)+1
    from rasterio.transform import from_origin
    m=features.geometry_mask([p],(i1-i0,j1-j0),from_origin(hi.X0+j0*P,hi.Y1-i0*P,P,P),invert=True);return round(float(np.percentile(np.asarray(H[i0:i1,j0:j1])[m],q)),1)
def build(H,auto):
    out={}
    def add(i,f,pts,h=None,b=0,z=None,top=None,q=50):
        r=[f(*a) for a in pts];h=med(H,r,q) if h is None and z is None else h
        d=dict(p=Polygon(r),b=b,h=h if z is None else max(z));
        if z is not None:d['z']=z
        if top is not None:d['top']=Polygon([f(*a) for a in top])
        out.setdefault(i,[]).append(d);return d['h']
    # Salesforce Tower: shaft, shoulders, hipped crown, twin masts (published: roof 701 ft, tip 811 ft)
    i=207137;f=cell(i)
    add(i,f,[(33,73),(140,76),(138,177),(31,177)],q=40);add(i,f,[(306,80),(409,82),(406,188),(303,186)],q=30);add(i,f,[(299,187),(407,188),(401,367),(292,364)])
    a=[c for c in auto[i] if c.get('top')];c=a[0] if a else None
    R=np.array(c['p'].exterior.coords)[:4] if c else None
    print('salesforce cap',c and (c['b'],c['h']))
    g=lambda u,v:tuple((R[0]*(1-u)*(1-v)+R[1]*u*(1-v)+R[2]*u*v+R[3]*(1-u)*v))
    rect=lambda s,t:[g(s,t),g(1-s,t),g(1-s,1-t),g(s,1-t)];E=c['b']
    out[i]+=[dict(p=Polygon(rect(-.035,.10)),b=0,h=round(E-14,1)),dict(p=Polygon(rect(.07,-.06)),b=0,h=round(E-14,1)),dict(p=Polygon(rect(0,0)),b=0,h=E),dict(p=Polygon(rect(0,0)),b=E,h=213.7,top=Polygon(rect(.30,.44)))]
    for u in(.35,.65):
        m=np.array(g(u,.5));w=lambda k:Polygon([m+k*np.array(d)/K for d in((-1,-1),(1,-1),(1,1),(-1,1))]);out[i].append(dict(p=w(1.1),b=205,h=247.2,top=w(.25)))
    # OneAmerica: flat roof with a slanted south-east face
    i=211087;f=cell(i);out[i]=[q for q in auto[i] if q['h']<60]
    hh=med(H,[f(*a) for a in[(235,345),(300,275),(350,275),(270,390)]])
    add(i,f,[(218,333),(301,255),(371,256),(371,290),(262,405),(218,405)],h=hh);add(i,f,[(371,290),(371,333),(300,405),(262,405)],z=[hh,hh-14,hh-14,hh])
    # Signia: opened Dec 2026, so the 2025 survey caught it unfinished. Published height 441 ft; the east slab's roof is an estimate.
    i=195859;f=sig
    add(i,f,[(222,192),(392,197),(395,245),(440,250),(440,436),(250,430),(250,385),(225,300)],h=19)
    add(i,f,[(157,385),(250,385),(250,430),(500,445),(508,536),(560,536),(556,828),(302,826),(302,860),(150,858)])
    add(i,f,[(40,745),(150,745),(150,858),(38,855)]);add(i,f,[(395,245),(446,250),(444,385),(390,380)],h=26)
    add(i,f,[(448,201),(553,178),(563,235),(567,310),(565,390),(557,460),(440,436),(444,330)],h=134.4)
    add(i,f,[(566,295),(604,292),(609,352),(608,430),(596,538),(508,536),(502,470),(500,450),(557,460),(565,390)],h=126)
    # 300 N Meridian: long wing with an octagonal turret
    i=212304;f=cell(i);w=[(84,165),(376,163),(376,308),(80,308)]
    lo=add(i,f,w,q=12);m1=med(H,[f(*a) for a in[(120,190),(215,190),(215,275),(120,275)]]);add(i,f,[(104,170),(250,170),(250,290),(104,290)],h=m1)
    c0=(305,234);oc=lambda r:[(c0[0]+r*np.cos(np.pi/8+k*np.pi/4),c0[1]+r*np.sin(np.pi/8+k*np.pi/4)) for k in range(8)]
    m2=med(H,[f(*a) for a in oc(58)],8);m3=med(H,[f(*a) for a in oc(16)],80);add(i,f,oc(66),h=m2);add(i,f,oc(66),b=m2,h=m3,top=oc(18));print('300N',lo,m1,m2,m3)
    # JW Marriott: a curved slab beside a big ballroom block and a lower hotel
    i=201414;f=cell(i)
    print('JW',add(i,f,[(324,86),(366,98),(358,140),(351,190),(348,240),(350,288),(306,294),(302,240),(305,180),(313,130)]),add(i,f,[(92,205),(300,205),(303,240),(306,294),(350,290),(372,300),(380,349),(90,350)]),add(i,f,[(24,148),(100,144),(114,108),(130,86),(155,86),(152,184),(22,183)]),
      add(i,f,[(168,132),(300,148),(302,205),(170,205)]),add(i,f,[(24,184),(82,185),(92,205),(75,240),(75,215),(24,212)]),add(i,f,[(349,189),(388,189),(390,256),(350,258)]))
    # Lucas Oil: a true gable between two lower wings
    i=189473;f=cell(i);A,B,C,D=(218,23),(366,98),(216,415),(68,342);mid=lambda p,q:((p[0]+q[0])/2,(p[1]+q[1])/2);r1,r2=mid(A,B),mid(D,C)
    foot=dt.S[i]['p'].simplify(3);wing=med(H,[f(*a) for a in[(330,170),(380,200),(260,400),(230,390)]]);out[i]=[dict(p=foot,b=0,h=wing)]
    ev=med(H,[f(*a) for a in[(205,45),(222,53),(95,325),(80,318)]],25);rg=med(H,[f(*a) for a in[(285,90),(295,95),(155,375),(145,370)]],70);print('lucas',wing,ev,rg)
    add(i,f,[A,r1,r2,D],z=[ev,rg,rg,ev]);add(i,f,[r1,B,C,r2],z=[rg,ev,ev,rg])
    return out
if __name__=='__main__':
    H=np.load('hiH.npy',mmap_mode='r');C=np.load('hiC.npy',mmap_mode='r');A=pickle.load(open('towers.pkl','rb'));h=build(H,A);A={**A,**h};pickle.dump(A,open('models.pkl','wb'))
    it=[(i,Polygon(dt.S[i]['p']) if i!=195859 else Polygon([sig(0,150),sig(700,150),sig(700,870),sig(0,870)]),A[i],'by hand') for i in h];tower.sheet(it,H,C,'s_h.png');print({i:[(q['b'],q['h']) for q in v] for i,v in h.items()})
