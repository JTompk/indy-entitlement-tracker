"""
Step 5. The development potential index, 0 to 100, for every lot with a standard zoning district.

  25  room to grow      the share of the floor area zoning allows (step 4) that isn't built yet
  15  size              how much floor area could be added, from 1,500 to 60,000 square feet
  20  what's there now  how little of the assessed value is in the building: full points at 30% or less, none at 90%
  25  location          the 15-minute index (17) and a walk to a rapid bus station (8)
  15  demand            what houses sell for nearby, from $100,000 to $400,000

Left out: planned and special districts, floodplain, public property in use, condos, utilities, slivers, lots already being built
on, buildings too new for the city's building map, and land assessed at almost nothing (mostly subdivisions' shared land). Writes indexes.json, which scraper/parcels.py attaches to the lots.
"""
import json,pickle,glob,math,collections,numpy as np,shapely
from shapely import STRtree,points
from shapely.geometry import Polygon,Point,shape
import os,pathlib
D=str(pathlib.Path(__file__).resolve().parents[2]/'docs/data')+'/';LOTS=os.environ.get('LOTS','../lots')
d=pickle.load(open('lots15.pkl','rb'));n=len(d['rows']);b=dict(np.load('built.npz'));cls=json.load(open('cls.json'));fl=json.load(open('flags.json'))
IF=np.zeros((n,8),int);use=np.empty(n,object);allow=np.zeros(n);homes=np.full(n,np.nan);floors=np.zeros(n);zone=np.empty(n,object)
for w in(0,1):
    for l in open(f'cap_{w}.txt'):
        q=l.rstrip('\n').split('\t');i=int(q[0]);zone[i]=q[1]
        if len(q)>4 and q[3]:use[i]=q[3];a_=float(q[2] or 0);allow[i]=float(q[4])*(min(1,b['sf'][i]/a_) if a_ else 1);homes[i]=round(float(q[5])*(min(1,b['sf'][i]/a_) if a_ else 1)) if q[5] else np.nan;floors[i]=float(q[6] or 0)
        if len(q)>7:a_=float(q[2] or 0);IF[i]=[int(float(v or 0)*(min(1,b['sf'][i]/a_) if a_ else 1)) for v in q[7].split(',')]
ids=[r[0] for r in d['rows']];C=np.array([cls.get(i,'') for i in ids])
land=np.zeros(n);tot=np.zeros(n);V={}
assert glob.glob(LOTS+'/raw_values/*.json'),'set LOTS to the folder scraper/parcels.py works in'
for f in glob.glob(LOTS+'/raw_values/*.json'):
    for q in json.load(open(f)):
        k=q['PARCEL_C'];t=q['ASSESSORYEAR_TOTALAV'] or 0
        if k not in V or t>V[k][1]:V[k]=(q['ASSESSORYEAR_LANDTOTAL'] or 0,t)
for i,k in enumerate(ids):land[i],tot[i]=V.get(k,(0,0))
sf,floor,cover,park,flood=(b[k] for k in('sf','floor','cover','park','flood'))
have=np.array([{'510':1,'511':1,'520':2,'530':3}.get(c,0) for c in C]);house=have>0
# room: what could still be added
room=np.where(house&~np.isnan(homes)&(np.array([u in('sf_detached','duplex','triplex_fourplex','townhomes') for u in use])),np.maximum(0,homes-have)*allow/np.maximum(1,np.nan_to_num(homes,nan=1)),np.maximum(0,allow-floor))
share=np.where(allow>0,room/np.maximum(allow,1),0)
bs=np.where(tot>0,(tot-land)/np.maximum(tot,1),0)
v=json.load(open(D+'value_areas.json'));hx=np.array([[h[0],h[1],h[4] or 0] for h in v['hexes']]);hx=hx[hx[:,2]>0];from scipy.spatial import cKDTree
kx=math.cos(math.radians(39.77));T=cKDTree(np.c_[hx[:,0]*kx,hx[:,1]]);xy=np.array([r[1:] for r in d['rows']],float);dd,ii=T.query(np.c_[xy[:,0]*kx,xy[:,1]],k=4);w=1/np.maximum(dd,1e-4);price=(hx[ii,2]*w).sum(1)/w.sum(1)
m=d['m'];p1=25*share;p2=15*np.clip(np.log(np.maximum(room,1)/1500)/math.log(40),0,1);p3=20*(1-np.clip((bs-.3)/.6,0,1));p4=.17*d['s']+8*np.clip((20-m[:,9])/10,0,1);p5=15*np.clip((price-1e5)/3e5,0,1)
S=p1+p2+p3+p4+p5
kind=np.full(n,'other',object);empty=(cover<np.maximum(250,.015*sf))
kind[house|np.array([c in('550','401','402','403') or c.startswith('5') for c in C])]='homes';kind[np.array([c[:1] in('3','4') for c in C])&(kind!='homes')]='business'
kind[np.array([c[:1]=='6' for c in C])]='public'
kind[empty]='empty';kind[(park>.5*sf)&(cover<.15*sf)]='parking'
why=np.empty(n,object)
def out(mask,t):
    k=mask&np.array([x is None for x in why]);why[k]=t
site=[]
P=json.load(open(D+'projects.json'))['projects'];SH=json.load(open(D+'project_shapes.json'))
for p in P:
    if p['stage'] in('construction','done'):site+=[Polygon(r[0]) for r in (SH.get(p.get('shape')) or {}).get('site') or []]
pt=points(xy);t=STRtree(site);on=np.zeros(n,bool);on[np.unique(t.query(pt,predicate='within')[0])]=True
F=json.load(open(D+'permits.geojson'))['features'];np_=np.array([f['geometry']['coordinates'] for f in F if f.get('geometry') and f['properties']['reads']=='new']);L=[]
for g in sorted(glob.glob(LOTS+'/raw/*.json')):
    for q in json.load(open(g)):
        G=q.get('geometry')
        if G and G['coordinates']:L.append(shape(G))
LT=STRtree(np.array(L,object));new=np.zeros(n,bool);new[np.unique(LT.query(points(np_),predicate='within')[1])]=True
out(on|new,'build');out(np.array([z in(None,'','ERR') for z in zone]),'street');
dim=json.load(open(D+'dimensional.json'))['districts'];bare={k.replace('-','') for k in dim};std=lambda z:any((z or '').replace('-','').upper()==q or (z or '').replace('-','').upper().startswith(q) for q in bare)
ST={z:std(z) for z in set(zone)};out(np.array([u is None and not ST[z] for u,z in zip(use,zone)]),'special');
tiny=np.array([x is None for x in why])&((use==None)|(allow<800))   # nothing fits today, but a rule change might
out(np.array([c[:1]=='6' for c in C])&~((cover<250)&(sf<43560)),'public');out(np.array([c[:1]=='8' or c=='' for c in C]),'utility');out(C=='550','condo');out((cover<250)&(tot-land>50000)&~((park>.5*sf)&(tot-land<20*sf)),'unmapped')          # paving alone can be worth that much on a surface lot
out((tot<500)&(C!='640'),'shared');out(sf<1500,'small');out(flood>.5*sf,'flood')
changeable=np.array([x is None for x in why]);out(tiny,'nofit')
ok=np.array([x is None for x in why])

R36='0123456789abcdefghijklmnopqrstuvwxyz';ten=((m[:,:9]<=15).sum(1)+(m[:,9]<=15));out={}
UID=json.load(open(D+'dimensional.json'))['by_right_menu']
for i,r in enumerate(d['rows']):
    q={'w':int(round(d['s'][i])),'n':int(ten[i]),'t':''.join(R36[min(35,int(round(x)))] for x in m[i])}
    if why[i] is None:q.update(g=int(round(S[i])),h=''.join(R36[int(round(x))] for x in(p1[i],p2[i],p3[i],p4[i],p5[i])),k={'homes':'h','empty':'e','parking':'p'}.get(kind[i],'b'),y=int(round(room[i]/100)),u=UID.index(use[i]),c=int(homes[i]) if homes[i]==homes[i] else None)
    else:q['z']={'build':'b','street':'s','special':'d','nofit':'n','public':'p','utility':'u','condo':'c','small':'m','unmapped':'w','shared':'h','flood':'f'}[why[i]]
    if changeable[i] and IF[i].any():                       # most homes: A today, B without parking minimums; C D house lots, E F commercial land, G H near transit
        v=IF[i].tolist();q['k']={'homes':'h','empty':'e','parking':'p'}.get(kind[i],'b')
        q.update({'ABCDEFGH'[j]:v[j] for j in range(8) if v[j]>max([v[0]*(j>0)]+([v[j-1]] if j%2 else []))})
        if house[i] and v[2]>max(have[i],v[0]):q['o']=1     # a lot with a house on it that could add homes
    out[f'{r[0]}|{r[1]:.6f}']=q
bl,mb,pb=pickle.load(open('blocks15.pkl','rb'));pop=np.array([v[2] for v in bl]);full=(mb[:,:9]<=15).sum(1)+(mb[:,9]<=15)
json.dump({'lots':out,'blocks':[[round(v[0],6),round(v[1],6),v[2],int(round(p_.sum())),int(f_)] for v,p_,f_ in zip(bl,pb,full)]},open('indexes.json','w'),separators=(',',':'))
print(collections.Counter(why));print('scored',round(float(ok.mean()),3),np.percentile(S[ok],[10,50,90,99]).round())
