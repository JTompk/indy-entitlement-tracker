"""
The walking network and the places people need, used by 2_fifteen.py. Streets (no interstates) and built trails, at 3 miles
an hour. Busy streets with no sidewalk count as half again as long.
"""
import os,pathlib
DATA=str(pathlib.Path(__file__).resolve().parents[2]/'docs/data')+'/'      # run from the work folder; LOTS is the folder scraper/parcels.py works in
LOTS=os.environ.get('LOTS','../lots')
import json,math,gzip,collections,re,csv,pickle,time
import numpy as np, mapbox_vector_tile as mvt
from pmtiles.reader import Reader,MmapSource
from shapely import STRtree,LineString,Point,points,linestrings
from shapely.geometry import shape
from numba import njit
import heapq
LAT0,LNG0=39.77,-86.158;KY=111132.0;KX=111320.0*math.cos(math.radians(LAT0))
XY=lambda p:((p[0]-LNG0)*KX,(p[1]-LAT0)*KY)
L=lambda n:json.load(open(f'{n}.json'))
def lines(g):
    if not g:return []
    return [g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
t0=time.time()
# ---- walking network: streets you can walk along, and built trails
segs=[];big=[]
for f in L('center'):
    p=f['properties']
    if p['TFARE'] in('FREEWAY','EXPRESSWAY') or 'BUILT' not in(p['OPER_STATUS'] or '') or p['OPER_STATUS'].startswith('VACATED/L'):continue
    for l in lines(f['geometry']):
        if len(l)>1:segs.append(LineString([XY(q) for q in l]));big.append(p['TFARE'] in('PRIMARY ARTERIAL','SECONDARY ARTERIAL','PRIMARY COLLECTOR','SECONDARY COLLECTOR'))
ns=len(segs)
W=STRtree([LineString([XY(q) for q in l]) for f in L('walks') for l in lines(f['geometry']) if len(l)>1])
walked=np.ones(ns)
idx=[i for i in range(ns) if big[i]]
pts=[];own=[]
for i in idx:
    for t in(.15,.38,.62,.85):pts.append(segs[i].interpolate(t,normalized=True));own.append(i)
hit=np.zeros(len(pts),bool);hit[np.unique(W.query(pts,predicate='dwithin',distance=28)[0])]=True
c=np.zeros(ns);np.add.at(c,np.array(own),hit/4);bare=[i for i in idx if c[i]<.5]
slow=np.ones(ns);slow[bare]=1.5
print('streets',ns,'busy',len(idx),'busy without a sidewalk',len(bare),'miles',round(sum(segs[i].length for i in bare)/1609),'of',round(sum(segs[i].length for i in idx)/1609))
trail=[LineString([XY(q) for q in l]) for f in L('trails') if 'BUILT' in(f['properties']['OPER_STATUS'] or '') for l in lines(f['geometry']) if len(l)>1]
green=[LineString([XY(q) for q in l]) for f in L('trails') if 'BUILT' in(f['properties']['OPER_STATUS'] or '') and (f['properties']['NAME'] or 'UNNAMED')!='UNNAMED' for l in lines(f['geometry']) if len(l)>1]
A=[];Bn=[];C=[];node={}
def nd(x,y):
    k=(round(x),round(y))
    if k in node:return node[k]
    for dx in(-1,0,1):
        for dy in(-1,0,1):
            q=(k[0]+dx,k[1]+dy)
            if q in node:return node[q]
    node[k]=len(node);return node[k]
E=[]                                             # (a,b,cost metres, line index)
for i,s in enumerate(segs):
    a=nd(*s.coords[0]);b=nd(*s.coords[-1]);E.append((a,b,s.length*slow[i]))
nstreet=len(node)
# trails are cut every 60 m and tied to any street intersection or street line within 20 m
T=STRtree(segs);extra=[]
for s in trail:
    n=max(1,round(s.length/60));P=[s.interpolate(k/n,normalized=True) for k in range(n+1)];ids=[nd(p.x,p.y) for p in P]
    for k in range(n):extra.append((ids[k],ids[k+1],s.length/n))
    for p,i in zip(P,ids):
        j=T.query_nearest(p,max_distance=22)
        if len(j):
            q=segs[j[0]];d=q.project(p);dd=q.distance(p);extra.append((i,E[j[0]][0],dd+d*slow[j[0]]));extra.append((i,E[j[0]][1],dd+(q.length-d)*slow[j[0]]))
allE=E+extra;n=len(node);print('nodes',n,'edges',len(allE),round(time.time()-t0))
a=np.array([e[0] for e in allE]);b=np.array([e[1] for e in allE]);w=np.array([e[2] for e in allE])/80.5     # minutes at 3 mph
src=np.r_[a,b];dst=np.r_[b,a];ww=np.r_[w,w];o=np.argsort(src,kind='stable');src,dst,ww=src[o],dst[o],ww[o];ptr=np.searchsorted(src,np.arange(n+1))
comp=np.zeros(n,int)
from scipy.sparse import csr_matrix;from scipy.sparse.csgraph import connected_components
k,lab=connected_components(csr_matrix((ww,(src,dst)),shape=(n,n)));main=np.bincount(lab).argmax();print('connected share',round((lab==main).mean(),3))
good=[i for i in range(ns) if lab[E[i][0]]==main];GT=STRtree([segs[i] for i in good]);good=np.array(good)
def snap(xy,far=400):
    P=points(np.asarray(xy,float));q=GT.query_nearest(P,max_distance=far,all_matches=False);out=np.full((len(P),2),-1);off=np.full((len(P),2),1e9)
    for pi,gi in q.T:
        i=good[gi];s=segs[i];d=s.project(P[pi]);dd=s.distance(P[pi]);dd=max(0,dd-12)
        out[pi]=E[i][0],E[i][1];off[pi]=(dd+d*slow[i])/80.5,(dd+(s.length-d)*slow[i])/80.5
    return out,off
@njit(cache=True)
def near(ptr,dst,ww,n,sn,so,K,lim):
    """minutes from every node to its 1st..Kth nearest place"""
    best=np.full((n,K),99.0);D=np.full(n,1e9);touched=np.empty(n,np.int64)
    for s in range(len(sn)):
        h=[(0.0,0)];h.pop();nt=0
        for z in range(2):
            u=sn[s,z]
            if u>=0 and so[s,z]<D[u]:
                if D[u]>1e8:touched[nt]=u;nt+=1
                D[u]=so[s,z];heapq.heappush(h,(D[u],u))
        while h:
            d,u=heapq.heappop(h)
            if d>D[u] or d>lim:continue
            for e in range(ptr[u],ptr[u+1]):
                v=dst[e];m=d+ww[e]
                if m<D[v] and m<=lim:
                    if D[v]>1e8:touched[nt]=v;nt+=1
                    D[v]=m;heapq.heappush(h,(m,v))
        for q in range(nt):
            u=touched[q];d=D[u];D[u]=1e9
            if d<best[u,K-1]:
                j=K-1
                while j>0 and best[u,j-1]>d:best[u,j]=best[u,j-1];j-=1
                best[u,j]=d
    return best
@njit(cache=True)
def jobs(ptr,dst,ww,n,sn,so,num,lim,step):
    B=int(lim/step)+1;J=np.zeros((n,B),np.float32);D=np.full(n,1e9);touched=np.empty(n,np.int64)
    for s in range(len(sn)):
        h=[(0.0,0)];h.pop();nt=0
        for z in range(2):
            u=sn[s,z]
            if u>=0 and so[s,z]<D[u]:
                if D[u]>1e8:touched[nt]=u;nt+=1
                D[u]=so[s,z];heapq.heappush(h,(D[u],u))
        while h:
            d,u=heapq.heappop(h)
            if d>D[u] or d>lim:continue
            for e in range(ptr[u],ptr[u+1]):
                v=dst[e];m=d+ww[e]
                if m<D[v] and m<=lim:
                    if D[v]>1e8:touched[nt]=v;nt+=1
                    D[v]=m;heapq.heappush(h,(m,v))
        for q in range(nt):
            u=touched[q];J[u,min(B-1,int(D[u]/step))]+=num[s];D[u]=1e9
    return J
# ---- places
r=Reader(MmapSource(open(DATA+'indy.pmtiles','rb')));N=2**15
X=lambda l:int((l+180)/360*N);Y=lambda q:int((1-math.asinh(math.tan(math.radians(q)))/math.pi)/2*N)
osm=collections.defaultdict(list)
for x in range(X(-86.36),X(-85.91)+1):
    for y in range(Y(39.96),Y(39.61)+1):
        d=r.get(15,x,y)
        if not d:continue
        t=mvt.decode(gzip.decompress(d),default_options={'y_coord_down':True}).get('pois')
        for f in (t or {}).get('features',[]):
            q=f['geometry']
            if q['type']!='Point':continue
            u,v=q['coordinates'][0]/t['extent'],q['coordinates'][1]/t['extent']
            if not(0<=u<1 and 0<=v<1):continue
            lng=(x+u)/N*360-180;lat=math.degrees(math.atan(math.sinh(math.pi*(1-2*(y+v)/N))));osm[f['properties'].get('kind')].append((*XY((lng,lat)),f['properties'].get('name') or ''))
val={}
import glob
for f in glob.glob(LOTS+'/raw_values/*.json'):
    for q in json.load(open(f)):val[q['PARCEL_C']]=(q['PROPERTY_SUB_CLASS'],q['ASSESSORYEAR_LANDTOTAL'] or 0,q['ASSESSORYEAR_TOTALAV'] or 0)
O=lambda *k:[p[:2]+(p[2],) for q in k for p in osm.get(q,[])]
pt=lambda f:XY(f['geometry']['coordinates'][:2])
def apart(P,d):                                  # one entry for the same place from two sources
    out=[];g={}
    for p in P:
        k=(int(p[0]//d),int(p[1]//d))
        if any(math.hypot(q[0]-p[0],q[1]-p[1])<d for a_ in(-1,0,1) for b_ in(-1,0,1) for q in g.get((k[0]+a_,k[1]+b_),[])):continue
        g.setdefault(k,[]).append(p);out.append(p)
    return out
snapF=L('snap');sg=lambda *t:[(*pt(f),f['properties']['Store_Name']) for f in snapF if f['properties']['Store_Type'] in t]
notg=re.compile(r'dollar|family dol|\bgas|liquor|smoke|tobacco|marathon|shell|speedway|circle k|walgreen|cvs|phillips|\bbp\b|citgo|deli\b|village pantry|food mart|mini mart|express|convenience|pizza|citi mart|super jams|food stop|gemma|ez market|smart stop|steak & shrimp',re.I)
gro=[p for p in sg('Super Store','Supermarket')+sg('Grocery Store')+O('supermarket') if not notg.search(p[2])]
cls=lambda S:[(q[0],q[1],'') for q in CL if q[2] in S]
CL=[]
for f in glob.glob(LOTS+'/raw/*.json'):
    for q in json.load(open(f)):
        g=q.get('geometry')
        if not g or not g['coordinates']:continue
        v=val.get(str(q['properties']['PARCEL_C']))
        if v and str(v[0])[:2] in('42','43','44'):
            ring=g['coordinates'][0] if g['type']=='Polygon' else g['coordinates'][0][0];a_=np.array(ring);CL.append((*XY(((a_[:,0].min()+a_[:,0].max())/2,(a_[:,1].min()+a_[:,1].max())/2)),str(v[0])))
NEED=collections.OrderedDict()
NEED['groceries']=(apart(gro,80),1)
sch=[f for f in L('school') if (f['properties'].get('TYPE') or '')!='College' and f.get('geometry')]
NEED['health']=(apart(O('pharmacy','clinic','doctors','hospital')+[(*XY(f['geometry']['coordinates'][:2]),f['properties']['Pharmacy_Name']) for f in L('pharm') if f.get('geometry') and 'Retail' in(f['properties'].get('Secondary') or '')],60),1)
notd=re.compile('plastic|dermat|dialysis|allerg|behavior|rehab|surg|urolog|family resources|ortho(?!indy urgent)|pharmerica|spa ',re.I);NEED['health']=([p for p in NEED['health'][0] if not notd.search(p[2])],1)
NEED['school']=(apart([(*pt(f),f['properties']['SCHOOLNAME']) for f in sch],50),1)
NEED['child care']=(apart([(*pt(f),f['properties']['FACILITY_NAME']) for f in L('day') if f.get('geometry')]+O('childcare','kindergarten'),40),1)
pk=[]
for f in L('parks'):
    if not f.get('geometry') or re.search('golf',(f['properties']['NAME'] or '')+(f['properties']['CLASS'] or ''),re.I):continue
    g=shape(f['geometry'])
    for q in(g.geoms if g.geom_type=='MultiPolygon' else [g]):
        l=LineString([XY(z) for z in q.exterior.coords]);m=max(4,int(l.length//120));pk+=[(*l.interpolate(k/m,normalized=True).coords[0],f['properties']['NAME'] or 'Park') for k in range(m)]
for l in green:
    m=max(1,int(l.length//150));pk+=[(*l.interpolate(k/m,normalized=True).coords[0],'Trail') for k in range(m+1)]
NEED['park']=(apart(pk+O('park','playground','nature_reserve'),60),1)
NEED['food']=(apart(O('restaurant','fast_food','cafe','bar','pub','brewery','ice_cream','bakery')+cls({'430','431','432','433','434','435'}),30),3)
shops='convenience hairdresser variety_store beauty alcohol mobile_phone furniture clothes chemist library post_office bank department_store hardware doityourself florist gift books electronics jewelry pet dry_cleaning laundry bicycle shoes toys optician tattoo copyshop appliance sports retail supermarket pharmacy tailor music garden_centre charity second_hand art veterinary dentist cosmetics'.split()
NEED['shops']=(apart(O(*shops)+[p for p in sg('Convenience Store','Other','Specialty Store')]+cls({'420','421','422','424','425','426','427','428','429','444','445'}),30),5)
NEED['community']=(apart([(*pt(f),f['properties']['NAME']) for f in L('lib')]+O('library','community_centre','social_centre','theatre','museum','arts_centre','gallery','sports_centre','fitness_centre','cinema'),50),1)
