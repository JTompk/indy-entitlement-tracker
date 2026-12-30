"""IndyGo rapid transit for the 3D map -> docs/data/transit.json

Red and Purple platforms: the city's stop points (one per boarding side).
Blue platforms: measured off IndyGo's February 2026 plan drawings (blue_bars.json,
longitude, latitude, length, width, angle); airport and Cumberland from IndyGo's station layer."""
import json,math,sys
K=math.cos(math.radians(39.77))*111320;M=111132
F=json.load(open('city_stops.json'))['features'];P={f['attributes']['IDENTIFIER']:(f['attributes']['DESCRIPTION'],f['geometry']['x'],f['geometry']['y']) for f in F if str(f['attributes']['IDENTIFIER']).startswith('70')}
def line(n,rows=None):
    out=[]
    for f in json.load(open(f'line{n}.json'))['features']:
        if 'geometry' in f:
            for p in f['geometry']['paths']:out.append([[round(x,6),round(y,6)] for x,y in p])
    return out
def route(n):                       # today's routes, from the city; the longest pattern of each piece
    fs=sorted(json.load(open(f'r{n}.json'))['features'],key=lambda f:-f['attributes']['SHAPE.STLength()'])
    return [[[round(x,6),round(y,6)] for x,y in p] for f in fs for p in f['geometry']['paths']]
CTC=(-86.1536,39.7665)
def out(l):return l if math.dist(l[0],CTC)<=math.dist(l[-1],CTC) else l[::-1]      # every line runs outward from downtown, so side-by-side lines keep their sides
r=route(90);L={'red':[out(r[0]),out(next(q for q in r if min(c[1] for c in q)<39.7105))],'purple':[out(route(92)[0])],'blue':line(3)}
def angle(x,y,lines):
    best=(9e9,0)
    for l in lines:
        for a,b in zip(l,l[1:]):
            ax,ay,bx,by=(a[0]-x)*K,(a[1]-y)*M,(b[0]-x)*K,(b[1]-y)*M;dx,dy=bx-ax,by-ay;n=dx*dx+dy*dy
            if n<1:continue
            t=max(0,min(1,-(ax*dx+ay*dy)/n));d=math.hypot(ax+t*dx,ay+t*dy)
            if d<best[0]:best=(d,math.degrees(math.atan2(dy,dx))%180)
    return best
import re
G={}
for i,(d,x,y) in P.items():
    k=re.sub(r'\s*(Station)?\s*(EOL)?\s*(NB|SB|EB|WB)?$','',d).replace('St &18th','St & 18th').replace('MeridianSt','Meridian St').replace('Meridian St 1','Meridian St & 1').replace('Meridian St 2','Meridian St & 2')
    G.setdefault(k,[]).append((i,d,x,y))
S=[]
CURB={'New Jersey','Fletcher Place','Fountain Square','Pleasant Run','Raymond','Garfield Park','Troy'}
NICE={'Capitol Ave & Vermont St':'Vermont','Capitol Ave & 9th St':'9th Street','Capitol Ave & 14th St':'14th Street','Meridian St & 18th St':'18th Street','Meridian St & 22nd St':'22nd Street','Meridian St & Fall Creek/Ivy Tech':'Fall Creek / Ivy Tech',"Meridian St & 30th St/Children's Museum":"30th Street / Children's Museum",'Meridian St & 34th St':'34th Street','Meridian St & 38th St':'38th and Meridian','38th St & Park St':'Park','College Ave & 42nd St':'42nd and College','College Ave & 46th St':'46th Street','College Ave & 52nd St':'52nd Street','College Ave & 54th St':'54th Street','College Ave & Kessler':'Kessler','66th':'66th Street'}
for k,v in G.items():
    pur=int(v[0][0])>=70062;y=v[0][3];x=v[0][2]
    shared=not pur and 39.7664<y<39.8252 and k not in CURB
    lines=['red','purple'] if shared else ['purple'] if pur else ['red']
    name=NICE.get(k,re.sub(r'^Post & (.*)',r'Post and \1',re.sub(r'^38th & ','38th and ',k)))
    if k in CURB or k=='66th':
        plats=[(a,b,13.0,2.9,'curb') for _,_,a,b in v]
    else:plats=[(sum(q[2] for q in v)/len(v),sum(q[3] for q in v)/len(v),22.9,3.7,'center')]
    S.append({'n':name,'l':lines,'p':[[round(a,6),round(b,6),l,w,round(angle(a,b,L[lines[0]])[1],1),t] for a,b,l,w,t in plats]})
    d=angle(plats[0][0],plats[0][1],L[lines[0]]);
    if d[0]>12:print('far from line',k,d)
B=json.load(open('blue_bars.json'))
N=['Holt Road','Central Greens','Belleview','Belmont','Harding','Zoo','White River Park','White River Park','Capitol','Capitol','Park Avenue','Southeastern','Oriental','Hamilton','Rural','LaSalle','Sherman','Linwood','Emerson','Ritter','Arlington','Ridgeview','Sadlier','Franklin Road','Fenton','Post Road','Cherry Tree','Mitthoefer','Washington Pointe']
assert len(N)==len(B)
blue={}
for n,b in zip(N,B):blue.setdefault(n,[]).append([b[0],b[1],b[2],b[3],b[4],'curb' if b[2]<18 else 'center'])
for n,p in blue.items():S.append({'n':n,'l':['blue'],'f':1,'p':p})
S.append({'n':'Airport','l':['blue'],'f':1,'p':[[-86.29912,39.71394,15,3.6,0,'mark']]})
S.append({'n':'Cumberland','l':['blue'],'f':1,'p':[[-85.96414,39.77554,15,3.6,3.7,'mark']]})
S.append({'n':'Julia M. Carson Transit Center','l':['red','purple','blue'],'p':[[-86.15361,39.76655,15,3.6,0,'mark']]})
def thin(l):                        # a point every few metres is plenty
    from shapely.geometry import LineString
    return [[round(x,6),round(y,6)] for x,y in LineString(l).simplify(8e-6).coords]
L={k:[thin(l) for l in v] for k,v in L.items()}
json.dump({'stations':S,'lines':L},open(sys.argv[1],'w'),separators=(',',':'),ensure_ascii=False)
print(len(S),{c:sum(c in s['l'] for s in S) for c in L})
for s in S:print(s['n'],s['l'],[(q[4],q[5]) for q in s['p']])
