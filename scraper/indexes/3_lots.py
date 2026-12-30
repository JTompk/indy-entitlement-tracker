"""
Step 3. What is on each lot now: floor area of the buildings (outline times measured floors), surface parking, floodplain,
and which zoning areas it sits in. CITY3D is the folder scraper/city3d works in (its out/*.pkl hold every measured building).
"""
import os,pathlib,pickle,glob,json,math,collections,numpy as np,shapely
from shapely import STRtree,points
from shapely.geometry import Polygon,shape
DATA=str(pathlib.Path(__file__).resolve().parents[2]/'docs/data')+'/';LOTS=os.environ.get('LOTS','../lots');CITY3D=os.environ.get('CITY3D','../city3d')
KY=111132.0;KX=111320.0*math.cos(math.radians(39.77));R=6378137;FT=10.764
rows=pickle.load(open('lots15.pkl','rb'))['rows'];n=len(rows);mid=points(np.array([[r[1],r[2]] for r in rows]))
def inside(name,want=lambda p:True):
    t=STRtree([shape(f['geometry']).buffer(0) for f in json.load(open(name+'.json')) if f.get('geometry') and want(f['properties'])]);o=np.zeros(n,int);o[np.unique(t.query(mid,predicate='within')[0])]=1;return o.tolist()
json.dump(list(zip(inside('compact',lambda p:'ompact' in(p['COMPACTCONTEXTAREA'] or '')),inside('tod'),inside('ihpc'))),open('flags.json','w'))
json.dump({q['PARCEL_C']:str(q['PROPERTY_SUB_CLASS'] or '') for f in glob.glob(LOTS+'/raw_values/*.json') for q in json.load(open(f))},open('cls.json','w'))
P=[];floor_=[];cover_=[]
for f in glob.glob(CITY3D+'/out/*.pkl'):
    B=collections.defaultdict(lambda:[0,0,None,0])
    for q in pickle.load(open(f,'rb'))[0]:
        a=q['p'].area*.5907;h=float(q['h']);b=B[q['i']]   # web mercator to true square metres at this latitude
        if q['m']:h=float(q['e'])+.45*(h-float(q['e']))    # pitched: count to partway up the roof
        b[0]+=a*max(1,round((h-.3)/(3.3 if h<14 else 3.7)));b[1]+=a
        if b[2] is None or a>b[3]:b[2]=q['p'].representative_point();b[3]=a
    for b in B.values():P.append((math.degrees(b[2].x/R),math.degrees(math.atan(math.sinh(b[2].y/R)))));floor_.append(b[0]*FT);cover_.append(b[1]*FT)
L=np.array([shape(q['geometry']) for g in sorted(glob.glob(LOTS+'/raw/*.json')) for q in json.load(open(g)) if q.get('geometry') and q['geometry']['coordinates']],object);assert len(L)==n
fix=lambda G:np.where(shapely.is_valid(G),G,shapely.buffer(G,0));L=fix(L);T=STRtree(L)
pi,li=T.query(points(np.array(P)),predicate='within');floor=np.zeros(n);cover=np.zeros(n);np.add.at(floor,li,np.array(floor_)[pi]);np.add.at(cover,li,np.array(cover_)[pi])
def overlap(G):
    G=fix(np.array(G,object));a,l=T.query(G,predicate='intersects');o=np.zeros(n);np.add.at(o,l,shapely.area(shapely.intersection(G[a],L[l]))*KX*KY*FT);return o
pk=json.load(open(DATA+'parking_lots.json'));rings=[np.cumsum(np.array(r[1],float).reshape(-1,2),0)/pk['q'] for r in pk['lots']]
S=[]
for f in json.load(open('flood.json')):                  # the hundred-year floodplain, cut into small squares so the overlay is quick
    if f.get('geometry') and str(f['properties']['FLOOD_ZONE']).startswith(('A','F')):
        g=shape(f['geometry']).buffer(0);x0,y0,x1,y1=g.bounds
        S+=[c for x in np.arange(math.floor(x0/.01)*.01,x1,.01) for y in np.arange(math.floor(y0/.01)*.01,y1,.01) if not (c:=shapely.clip_by_rect(g,x,y,x+.01,y+.01)).is_empty]
np.savez('built.npz',floor=floor,cover=cover,sf=shapely.area(L)*KX*KY*FT,park=overlap([Polygon(r) for r in rings if len(r)>2]),flood=overlap(S))
print('lots',n,'with a building',round(float((floor>0).mean()),3))
