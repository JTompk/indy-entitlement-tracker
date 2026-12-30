import warnings;warnings.filterwarnings('ignore')
import json,math,pickle,glob
from shapely.geometry import Polygon,MultiPolygon,box,Point,mapping
from shapely.ops import unary_union,transform
from shapely.strtree import STRtree
from shapely import affinity
geo,pr=pickle.load(open('lots.pkl','rb'));G=json.load(open('geo.json'))
def loc(x,y):
    K=math.cos(math.radians(y))*111320;M=111132
    return (lambda a,b,z=None:((a-x)*K,(b-y)*M)),(lambda a,b,z=None:(x+a/K,y+b/M))
def lots(*ids):return unary_union([g.buffer(1e-7) for g,p in zip(geo,pr) if str(p['PARCEL_C']) in ids])
def vol(c,r,h,b=0):  # c center, r list of xy or polygon in metres
    p=r if hasattr(r,'geom_type') else Polygon(r);f=loc(*c)[1];return [transform(f,q) for q in getattr(p,'geoms',[p])],h,b
def rect(x0,y0,x1,y1):return box(min(x0,x1),min(y0,y1),max(x0,x1),max(y0,y1))
GAR=10.0;FL=3.2;OF=4.2
V={};S={}
def P(k,site=None,v=()):S[k]=site;V[k]=[(q,h,b) for ps,h,b in v for q in ps]
g=lambda k:tuple(G[k][:2])
c=g('ritz');P('ritz',lots('1016729').union(transform(loc(*c)[1],rect(-30,-35,30,-77))),[vol(c,rect(-28,34,28,-2),11),vol(c,rect(-27,33,27,13),4.5*2+13*3.5+1,11),vol(c,rect(-28,-4,27,-74),21)])
c=(-86.1535,39.7660);s_=[q for q,p in zip(geo,pr) if q.contains(Point(-86.15396,39.76593))];s_=min(s_,key=lambda q:q.area);f,b_=loc(*c);print('fever lot',transform(f,s_).bounds);P('fever',s_,[vol(c,transform(f,s_).buffer(-.6).simplify(.4),17)])
# IU Health, from the 2025 state survey (metres above ground), three bars on a stepped base, joined by a spine
c=(-86.1622,39.7873);IU=[vol(c,rect(-46,101,57,-79),34.5),vol(c,rect(-40,95,54,-75),43,34.5),vol(c,rect(-44,87,61,56),86,43),vol(c,rect(-44,30,61,0),86,43),vol(c,rect(-46,-26,61,-58),86,43),vol(c,rect(-10,56,19,30),86,43),vol(c,rect(-10,0,19,-26),86,43),vol(c,rect(-4,68,12,-42),93.5,86)]
P('iuh',transform(loc(*c)[1],rect(-52,106,64,-150)),IU)
c=(-86.1809,39.7847);P('iulab',lots('1108211'),[vol(c,Polygon([(-34,50),(27.4,-1.4),(4.9,-28.2),(-56.5,23.2)]),24),vol(c,Polygon([(-28,40),(16,3),(2,-13.6),(-42,23.2)]),28.5,24)])
c=(-86.13585,39.86896);P('zinkan',lots('8029310'),[vol(c,Polygon([(-40,4),(41,-13),(41,-31),(-22,-18),(-22,-46),(-40,-46)]),4*FL+1.5)])
P('chastain',lots('1065684'))
c=(-86.14665,39.8693);m=transform(loc(*c)[0],lots('8018335')).buffer(-3);P('marko',lots('8018335'),[vol(c,m.simplify(.5),GAR+6.8,GAR)])
c=(-86.1684,39.7754);P('purdue',transform(loc(*c)[1],rect(-15,-46,55,-105)),[vol(c,rect(-13,-48,53,-102),11),vol(c,rect(-13,-50,53,-75),15*4,11)])
c=(-86.1712,39.7698);P('arena',transform(loc(*c)[1],rect(-46,62,76,-30)),[vol(c,rect(-41,55,62,-12),17),vol(c,rect(-41,-12,40,-26),10)])
c=(-86.1706,39.7718);P('stem',transform(loc(*c)[1],rect(-20,54,30,3)),[vol(c,rect(-17,52,8,9),15),vol(c,rect(8,45,20,9),11)])
c=(-86.1666,39.7571);s=lots('1017001','1076951','1023795','1007991','1007972');f,b=loc(*c);m=transform(f,s).buffer(-3);m=max(getattr(m,'geoms',[m]),key=lambda q:q.area);print('mccarty',m.bounds,m.area*10.76)
P('mccarty',s,[vol(c,m.difference(m.buffer(-17)).simplify(.5),6*FL+1.5)])
c=(-86.1590,39.7568);P('resinn',transform(loc(*c)[1],Polygon([(-9,-38),(66,-40),(66,-84),(-9,-83)])),[vol(c,Polygon([(-8,-40),(12,-40),(12,-64),(50,-65),(50,-83),(-8,-82)]),7*FL+1.5)])
c=g('tempo');s=lots('1067356');f,b=loc(*c);print('tempo',transform(f,s).bounds);P('tempo',s,[vol(c,transform(f,s).buffer(-1),10*FL+2)])
c=g('virginia21');s=lots('1018269');f,b=loc(*c);P('virginia21',s,[vol(c,transform(f,s).buffer(-1).simplify(.5),9*FL+1.5)])
c=(-86.1424,39.7808);P('icemiller',lots('1106193'),[vol(c,Polygon([(-62,-15),(3,-15),(3,17),(-30,17),(-62,6)]),6*3.2),vol(c,rect(-55,-14,2,13),6*3.2+5*OF,6*3.2)])
c=g('del408');P('del408',lots('1086011'),[vol(c,rect(-28,13,30,-15),19),vol(c,rect(-22,11,26,-12),80.8,19)])
c=(-86.1882,39.7702)
P('astor',transform(loc(*c)[1],rect(-46,3,122,67)),[vol(c,Polygon([(40,5),(118,5),(118,65),(40,65),(40,48),(101,48),(101,22),(40,22)]),4*FL+1),vol(c,Polygon([(40,22),(-26,22),(-26,48),(40,48),(40,65),(-43,65),(-43,5),(40,5)]),3*FL+1)])
for k,ids in dict(iudorm=['1101539'],oldcity=['1097670'],central=['1002217'],kite=['8061587'],traction=['1102250'],kimpton=['1090348'],motto=['1079974'],circletower=['1088934'],moxy=['1047401'],gold=['1042179'],market=['1097671'],renaissance=['1097651'],anthem=['1090350'],pembroke=['1076486'],sabey=['2006374'],metrobloks=['1098703'],dcblox=['7048484'],i501=['1073494'],hhc=['8052690'],cole=['1027152'],claybrooke=['3020772'],eleven=['1027884'],signia=['1100882'],tech16=['1105559']).items():P(k,lots(*ids) if ids else None)
c=(-86.1634,39.7487);S['central']=transform(loc(*c)[1],Polygon([(-70,99),(-19,99),(-19,42),(55,42),(52,-14),(58,-74),(-70,-76)]))
c=(-86.1600,39.7649);S['traction']=transform(loc(*c)[1],MultiPolygon([rect(-77,-50,-14,77),rect(13,-52,139,72)]))
c=g('oldcity');S['oldcity']=lots('1097670').union(transform(loc(*c)[1],rect(-17,85,24,36)))
c=(-86.1742,39.7609);P('bridge',None,[vol(c,Polygon([(-100,-2),(-50,-7),(0,-14),(50,-24),(90,-32),(132,-38),(130,-52),(88,-46),(48,-38),(-2,-30),(-52,-24),(-100,-20)]),9,7.4)]);S['bridge']=None
# buildings: which stand on the site
B=json.load(open('/home/claude/indy-entitlement-tracker/docs/data/towers.json'))
F=pickle.load(open('/home/claude/w3d/foot.pkl','rb'));R=20037508.342789244
def m2ll(p):return p[0]/R*180,math.degrees(math.atan(math.sinh(p[1]/R*math.pi)))
fp=[];fi=[]
for rows in F.values():
    for i,rs in rows:
        try:q=Polygon([m2ll(p) for p in rs[0]]).buffer(0)
        except Exception:continue
        if q.is_empty:continue
        fp.append(q);fi.append(i)
T=STRtree(fp)
def on(area,frac):
    return sorted({int(fi[j]) for j in T.query(area) if fp[j].intersection(area).area>frac*fp[j].area})
out={}
rd=lambda g:[[[round(x,6),round(y,6)] for x,y in r.coords][:-1] for r in [g.exterior,*g.interiors]]
for k in S:
    o={};s=S[k]
    if s is not None:
        s=s.buffer(2e-6).buffer(-2e-6).simplify(3e-6);o['site']=[rd(q) for q in getattr(s,'geoms',[s]) if q.area>1e-10]
        q=s.representative_point();cc=s.centroid;q=cc if s.contains(cc) else q;o['at']=[round(q.x,6),round(q.y,6)]
    if V[k]:
        o['build']=[{'r':rd(p),'b':round(b,1),'h':round(h,1)} for p,h,b in V[k]];o['clear']=on(unary_union([p for p,_,_ in V[k]]).buffer(1e-6),.25)
    elif s is not None:
        a=on(s,.45)
        if k in G:
            q=Point(G[k][0],G[k][1])
            a=sorted(set(a)|{int(fi[j]) for j in T.query(q.buffer(4e-5)) if fp[j].contains(q)})
        o['stand']=a
    if k=='marko':o['clear']=[]
    if k=='bridge':o['at']=[-86.1742,39.76075]
    out[k]=o;print(k,o.get('at'),len(o.get('site',[])),'clear',o.get('clear'),'stand',(o.get('stand') or [])[:12])
json.dump(out,open('geo_out.json','w'))
print([t.get('name') for t in B if t['id'] in sum([o.get('stand') or [] for o in out.values()],[])])
