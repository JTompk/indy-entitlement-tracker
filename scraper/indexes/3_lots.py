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
G=[];floor_=[];cover_=[]                                 # every measured piece of every building, and which building it's part of
owner=[];nb=0
for f in glob.glob(CITY3D+'/out/*.pkl'):
    ids={}
    for q in pickle.load(open(f,'rb'))[0]:
        a=q['p'].area*.5907*FT;h=float(q['h'])   # web mercator to true square feet at this latitude
        if q['m']:h=float(q['e'])+.45*(h-float(q['e']))    # pitched: count to partway up the roof
        if q['i'] not in ids:ids[q['i']]=nb;nb+=1
        G.append(q['p']);owner.append(ids[q['i']]);cover_.append(a);floor_.append(a*max(1,round((h-.3)/(3.3 if h<14 else 3.7))))
owner=np.array(owner);cover_=np.array(cover_);floor_=np.array(floor_)
G=shapely.transform(np.array(G,object),lambda c:np.column_stack([np.degrees(c[:,0]/R),np.degrees(np.arctan(np.sinh(c[:,1]/R)))]))
L=np.array([shape(q['geometry']) for g in sorted(glob.glob(LOTS+'/raw/*.json')) for q in json.load(open(g)) if q.get('geometry') and q['geometry']['coordinates']],object);assert len(L)==n
fix=lambda G:np.where(shapely.is_valid(G),G,shapely.buffer(G,0));L=fix(L);G=fix(G);T=STRtree(L)
# A building that crosses lot lines (a mall, a row of shops) counts on each lot by the share standing there. A sliver over the
# line is a drawing error, not a building: under a fifth of the
# building, under 2,000 square feet, and under 15% of the lot.
pi,li=T.query(G,predicate='intersects');share=shapely.area(shapely.intersection(G[pi],L[li]))/np.maximum(shapely.area(G[pi]),1e-15)
key=owner[pi].astype(np.int64)*n+li;u,inv=np.unique(key,return_inverse=True);on=np.bincount(inv,share*cover_[pi]);whole=np.bincount(owner,cover_,nb)[u//n]
ok=((on>=.2*whole)|(on>=2000)|(on>=.15*(shapely.area(L)*KX*KY*FT)[u%n]))[inv];floor=np.bincount(li[ok],(share*floor_[pi])[ok],n);cover=np.bincount(li[ok],(share*cover_[pi])[ok],n)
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
