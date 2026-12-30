"""out/*.pkl -> one PMTiles file: z15 full detail, z14 and z13 blocks only."""
import pickle,glob,math,gzip,sys,struct,numpy as np
from collections import defaultdict
from pmtiles.writer import Writer
from pmtiles.tile import zxy_to_tileid,TileType,Compression
R=20037508.342789244;K=math.cos(math.radians(39.77));E=8192;X0,Y0=8520,12410
def vi(n):
    o=bytearray()
    while n>127:o.append(n&127|128);n>>=7
    o.append(n);return bytes(o)
zz=lambda n:(n<<1)^(n>>63)
def fld(n,b):return vi(n<<3|2)+vi(len(b))+b
class Layer:
    def __init__(s,name):s.n=name;s.f=[];s.k={};s.v={}
    def add(s,geom,typ,props,id=None):
        t=b''.join(vi(s.k.setdefault(k,len(s.k)))+vi(s.v.setdefault(v,len(s.v))) for k,v in props.items())
        s.f.append((vi(1<<3)+vi(id) if id is not None else b'')+fld(2,t)+vi(3<<3)+vi(typ)+fld(4,geom))
    def dump(s):
        b=vi(15<<3)+vi(2)+fld(1,s.n.encode())+b''.join(fld(2,f) for f in s.f)
        b+=b''.join(fld(3,k.encode()) for k in s.k)+b''.join(fld(4,vi(6<<3)+vi(zz(v))) for v in s.v)+vi(5<<3)+vi(E)
        return fld(3,b)
def rings(p,ox,oy,s):
    out=b'';cx=cy=0
    for q,r in enumerate([p.exterior,*p.interiors]):
        c=np.asarray(r.coords);a=np.round(np.stack([(c[:,0]-ox)*s,(oy-c[:,1])*s],1)).astype(int)
        a=a[:-1];a=a[np.any(a!=np.roll(a,1,0),1)]
        if len(a)<3:
            if q==0:return None
            continue
        ar=(a[:,0]*np.roll(a[:,1],-1)-np.roll(a[:,0],-1)*a[:,1]).sum()
        if (ar>0)!=(q==0):a=a[::-1]                      # y-down: outer rings positive
        if ar==0:return None
        out+=vi(9)+vi(zz(int(a[0,0]-cx)))+vi(zz(int(a[0,1]-cy)))+vi((len(a)-1)<<3|2)
        d=np.diff(a,axis=0);out+=b''.join(vi(zz(int(u)))+vi(zz(int(v))) for u,v in d)+vi(15);cx,cy=map(int,a[-1])
    return out
T={}
def main(files,out):
    B=defaultdict(list);TR=defaultdict(list)
    t15=2*R/2**15
    for f in files:
        o,tr=pickle.load(open(f,'rb'));cen={}
        for q in o:
            c=cen.setdefault(q['i'],q['p'].centroid.coords[0]);B[int((c[0]+R)//t15),int((R-c[1])//t15)].append(q)
        tall=[q['p'].buffer(14/K) for q in o if q['h']>28];from shapely.strtree import STRtree;from shapely.geometry import Point;tt=STRtree(tall) if tall else None
        if tt is not None:tr=[q for q in tr if q[2]<14 or not any(tall[n].contains(Point(q[0],q[1])) for n in tt.query(Point(q[0],q[1])))]
        for x,y,h,r in tr:TR[int((x+R)//t15),int((R-y)//t15)].append((x,y,h,r))
    MOD=pickle.load(open('models.pkl','rb'));t0={}
    for k in B:
        for q in B[k]:
            if q['i'] in MOD:t0.setdefault(q['i'],(k,q))
        B[k]=[q for q in B[k] if q['i'] not in MOD]
    for i,ps in MOD.items():
        if i not in t0:continue
        k,q=t0[i]
        for w in ps:
            base=dict(q,b=float(w['b']),e=0,r=0,m=0,g=0)
            if w.get('top') is not None and w['p'].area*K*K>40:
                for n in range(4):
                    f=n/4;a=[(1-f)*x+f*y for x,y in zip(np.array(w['p'].exterior.coords),np.array(w['top'].exterior.coords))]
                    from shapely.geometry import Polygon
                    B[k].append(dict(base,p=Polygon(a),b=float(w['b']+(w['h']-w['b'])*f),h=float(w['b']+(w['h']-w['b'])*(f+.25))))
            elif w['p'].area*K*K>40:B[k].append(dict(base,p=w['p'],h=float(np.mean(w['z'])) if 'z' in w else float(w['h'])))
    tiles={}
    for z in(13,14,15):
        ts=2*R/2**z;s=E/ts;L={}
        for (x,y),bs in B.items():
            k=(x>>(15-z),y>>(15-z));l=L.setdefault(k,Layer('b'));ox,oy=-R+k[0]*ts,R-k[1]*ts;gid=(x-X0)*400+(y-Y0)+1
            for q in bs:
                if z==14 and q['A']<45:continue
                if z==13 and q['A']<140 and q['h']<11:continue
                g=rings(q['p'] if z==15 else q['p'].simplify(1.2 if z==14 else 3),ox,oy,s)
                if not g:continue
                p={'h':round((q['h']-(q['r']*.4 if q['r'] else 0))*10)}
                if q['b']:p['b']=round(q['b']*10)
                if z==15:
                    c=q['c'];p.update(h=round(q['h']*10),n=q['i'],c=(c[0]>>3)<<10|(c[1]>>3)<<5|c[2]>>3,A=int(q['A']))
                    if q['m']:p.update(e=round(q['e']*10),m=q['m'],a=round(q['a']))
                    if q['g']:p['g']=1
                l.add(g,3,p,gid)
        for k,l in L.items():
            d=l.dump()
            if z==15 and k in TR:
                tl=Layer('t');gr=defaultdict(list);ox,oy=-R+k[0]*ts,R-k[1]*ts
                for a,b,h,r in TR[k]:gr[int(round(h))].append((round((a-ox)*s/4)*4,round((oy-b)*s/4)*4))
                for h,pts in sorted(gr.items()):
                    pts.sort(key=lambda q:(q[0]//512,q[1]));g=vi(len(pts)<<3|1);cx=cy=0
                    for a,b in pts:g+=vi(zz(a-cx))+vi(zz(b-cy));cx,cy=a,b
                    tl.add(g,1,{'h':h})
                d+=tl.dump()
            tiles[zxy_to_tileid(z,*k)]=gzip.compress(d,9)
    f=open(out,'wb');w=Writer(f);[w.write_tile(i,tiles[i]) for i in sorted(tiles)]
    allx=[k[0] for k in B];ally=[k[1] for k in B]
    lon=lambda x:x/32768*360-180;lat=lambda y:math.degrees(math.atan(math.sinh(math.pi*(1-2*y/32768))))
    bb=[lon(min(allx)),lat(max(ally)+1),lon(max(allx)+1),lat(min(ally))]
    w.finalize({'tile_type':TileType.MVT,'tile_compression':Compression.GZIP,'min_zoom':13,'max_zoom':15,'min_lon_e7':int(bb[0]*1e7),'min_lat_e7':int(bb[1]*1e7),'max_lon_e7':int(bb[2]*1e7),'max_lat_e7':int(bb[3]*1e7),'center_zoom':15,'center_lon_e7':int(-86.158e7),'center_lat_e7':int(39.7684e7)},
      {'name':'Indy buildings','attribution':'IndyGIS; Indiana GIO','vector_layers':[{'id':'b','fields':{}},{'id':'t','fields':{}}]})
    f.close();print(len(tiles),'tiles',sum(map(len,tiles.values()))>>10,'KB',sum(len(v) for v in B.values()),'solids',sum(map(len,TR.values())),'trees',bb)
if __name__=='__main__':main(sorted(glob.glob('out/*.pkl')),sys.argv[1])
