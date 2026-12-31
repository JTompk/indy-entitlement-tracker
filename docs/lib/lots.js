/* Lots, for both maps: outlines from data/lots.pmtiles (built by scraper/parcels.py),
   and what the city has on file for one lot, asked for when someone selects it.
   The city's layer also holds owner names. They are never requested.              */
import {PMTiles, VectorTile, Pbf} from './map3d-deps.js';
const Z=15, N=2**Z, SVC='https://gis.indy.gov/server/rest/services/MapIndy/';
const src=new PMTiles(location.origin+'/data/lots.pmtiles'), cache=new Map();
const USE={100:'vacant farmland',101:'a farm',300:'vacant industrial land',340:'a light manufacturing building',350:'a warehouse',400:'vacant commercial land',401:'a small apartment building',402:'an apartment building',403:'an apartment complex',411:'a hotel',412:'a nursing home or hospital',419:'commercial housing',420:'a small store',421:'a supermarket',422:'a discount or department store',425:'a neighborhood shopping center',426:'a shopping center',429:'a retail building',430:'a restaurant',431:'a chain restaurant',442:'a medical office',444:'a bank',447:'an office building',449:'an office building',452:'a gas or service station',454:'a car dealership or service building',455:'a commercial garage',456:'a parking lot or structure',480:'a commercial warehouse',500:'a vacant lot',501:'a vacant residential lot',510:'a one-family house',511:'a one-family house',520:'a two-family house',530:'a three-family house',550:'a condo',610:'state property',620:'county property',630:'township property',640:'city property',650:'school property',670:'a private school or college',685:'religious property',686:'a house of worship'};
const cap=s=>s[0].toUpperCase()+s.slice(1);
export const nice=a=>String(a||'').toLowerCase().replace(/\b[a-z]/g,c=>c.toUpperCase()).replace(/(\d)(St|Nd|Rd|Th)\b/g,(m,n,x)=>n+x.toLowerCase());
export const size=s=>!s?'':s>=43560?(s/43560).toFixed(s>=435600?0:1)+' acres':s.toLocaleString('en-US')+' sq ft';

const district=z=>String(z||'').trim().replace(/^D(?=[APS\d])/,'D-').replace(/^C(?=[S\d])/,'C-').replace(/^(I|MU|SU|HD|CBD|PK|UQ|SZ)(?=\d)/,'$1-');

export function tile(x,y){                                // every lot in one square: its number, address, size and rings in tile units
  const k=x+'/'+y; if(cache.has(k)){ const v=cache.get(k); cache.delete(k); cache.set(k,v); return v; }
  const job=src.getZxy(Z,x,y).then(r=>{ if(!r) return []; const l=new VectorTile(new Pbf(new Uint8Array(r.data))).layers.lots, out=[]; if(!l) return out;
    for(let i=0;i<l.length;i++){ const f=l.feature(i), rings=f.loadGeometry(); let a=1e9,b=1e9,c=-1e9,d=-1e9; rings.forEach(r=>r.forEach(p=>{ if(p.x<a)a=p.x; if(p.x>c)c=p.x; if(p.y<b)b=p.y; if(p.y>d)d=p.y; })); out.push({...f.properties,rings,box:[a,b,c,d]}); }
    return out; }).catch(()=>{ cache.delete(k); return []; });
  cache.set(k,job); if(cache.size>120) cache.delete(cache.keys().next().value); return job;
}
const toTile=(lng,lat)=>[(lng+180)/360*N,(1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*N];
const toLngLat=(x,y)=>[x/N*360-180,Math.atan(Math.sinh(Math.PI*(1-2*y/N)))*180/Math.PI];
const inside=(rings,x,y)=>{ let c=false; rings.forEach(r=>{ for(let i=0,j=r.length-1;i<r.length;j=i++) if((r[i].y>y)!==(r[j].y>y)&&x<(r[j].x-r[i].x)*(y-r[i].y)/(r[j].y-r[i].y)+r[i].x) c=!c; }); return c; };

// the lot under each of many points at once, as it sits in the file, or null; each square is cut into 32 by 32 bins first
const bins=new WeakMap();
export async function under(points){
  const at=points.map(p=>toTile(p.lng,p.lat)), keys=[...new Set(at.map(([x,y])=>Math.floor(x)+'/'+Math.floor(y)))], got=new Map(await Promise.all(keys.map(async k=>[k,await tile(...k.split('/').map(Number))])));
  return at.map(([tx,ty])=>{ const X=Math.floor(tx), Y=Math.floor(ty), px=(tx-X)*4096, py=(ty-Y)*4096, list=got.get(X+'/'+Y); let g=bins.get(list);
    if(!g){ bins.set(list,g=new Map()); const c=v=>Math.max(0,Math.min(31,v>>7)); list.forEach(f=>{ for(let i=c(f.box[0]);i<=c(f.box[2]);i++) for(let j=c(f.box[1]);j<=c(f.box[3]);j++){ const k=i*32+j; (g.get(k)||g.set(k,[]).get(k)).push(f); } }); }
    let hit=null; for(const f of g.get((px>>7)*32+(py>>7))||[]) if(px>=f.box[0]&&px<=f.box[2]&&py>=f.box[1]&&py<=f.box[3]&&(!hit||f.s<hit.s)&&inside(f.rings,px,py)) hit=f; return hit; });
}
// the lot at a point: {id, address, sqft, rings:[[lng,lat]…]} or null (streets and rivers have none)
// address: an address search lands on the street side of the line, so take the lot with that address, or the closest within 100 feet
export async function lotAt(lng,lat,address){
  const [tx,ty]=toTile(lng,lat), X=Math.floor(tx), Y=Math.floor(ty), px=(tx-X)*4096, py=(ty-Y)*4096, list=await tile(X,Y);
  let hit=list.filter(f=>px>=f.box[0]&&px<=f.box[2]&&py>=f.box[1]&&py<=f.box[3]&&inside(f.rings,px,py)).sort((a,b)=>a.s-b.s)[0];
  if(!hit&&address){ const want=String(address).toUpperCase().split(',')[0].trim(), far=f=>Math.min(...f.rings[0].map((p,i,r)=>{ const q=r[(i+1)%r.length], dx=q.x-p.x, dy=q.y-p.y, t=Math.max(0,Math.min(1,((px-p.x)*dx+(py-p.y)*dy)/(dx*dx+dy*dy||1))); return Math.hypot(p.x+t*dx-px,p.y+t*dy-py); }));
    const by=list.filter(f=>f.box[0]<px+400&&f.box[2]>px-400&&f.box[1]<py+400&&f.box[3]>py-400).map(f=>[far(f)-(f.a===want?300:0),f]).filter(q=>q[0]<130).sort((a,b)=>a[0]-b[0])[0]; hit=by&&by[1];
    if(hit) [lng,lat]=middle(hit,X,Y); }
  return hit?{id:hit.i,address:nice(hit.a),sqft:hit.s,per:hit.r&&hit.r/10,ground:hit.q&&hit.q/10,exempt:!!hit.x,sold:hit.p?{price:hit.p,on:hit.d}:null,walk:hit.t?{score:hit.w,min:[...hit.t].map(c=>parseInt(c,36))}:null,
    potential:hit.g!=null?{score:hit.g,parts:[...hit.h].map(c=>parseInt(c,36)),kind:hit.k,room:hit.y*100,use:hit.u,homes:hit.c}:null,skip:hit.z||'',if:'ABCDEFGH'.split('').some(c=>hit[c])?Object.fromEntries('ABCDEFGH'.split('').map(c=>[c,hit[c]||0])):null,rings:hit.rings.map(r=>r.map(p=>toLngLat(X+p.x/4096,Y+p.y/4096))),lng,lat}:null;
}
function middle(f,X,Y){                            // a point surely inside: halfway along the widest cut through the lot's center
  const y=(f.box[1]+f.box[3])/2+.37, xs=[]; f.rings.forEach(r=>{ for(let i=0,j=r.length-1;i<r.length;j=i++) if((r[i].y>y)!==(r[j].y>y)) xs.push((r[j].x-r[i].x)*(y-r[i].y)/(r[j].y-r[i].y)+r[i].x); });
  xs.sort((a,b)=>a-b); let best=[0,(f.box[0]+f.box[2])/2]; for(let k=0;k+1<xs.length;k+=2) if(xs[k+1]-xs[k]>best[0]) best=[xs[k+1]-xs[k],(xs[k]+xs[k+1])/2]; return toLngLat(X+best[1]/4096,Y+y/4096);
}
// the city's record for that lot, with its whole outline
export async function lotFacts(lot){
  const at='geometry='+lot.lng.toFixed(6)+','+lot.lat.toFixed(6)+'&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&f=json';
  const ask=u=>fetch(SVC+u+at).then(r=>r.json()).then(j=>j.features||[]).catch(()=>null);
  const [rec,zone]=await Promise.all([ask('MapIndyProperty/MapServer/10/query?outFields=PARCEL_C,PROPERTY_SUB_CLASS_DESCRIPTION,ASSESSORYEAR_LANDTOTAL,ASSESSORYEAR_IMPTOTAL&returnGeometry=true&outSR=4326&geometryPrecision=6&'),ask('Zoning/MapServer/6/query?outFields=LABEL&returnGeometry=false&')]);
  const out={zoning:[...new Set((zone||[]).map(f=>district(f.attributes.LABEL)).filter(Boolean))].join(', '),failed:!rec};
  if(rec&&rec.length){ const f=rec.find(q=>q.attributes.PARCEL_C===lot.id)||rec.sort((a,b)=>(b.attributes.ASSESSORYEAR_IMPTOTAL||0)-(a.attributes.ASSESSORYEAR_IMPTOTAL||0))[0], a=f.attributes, m=/-(\d{3})$/.exec((a.PROPERTY_SUB_CLASS_DESCRIPTION||'').trim());
    Object.assign(out,{use:m&&USE[+m[1]]?cap(USE[+m[1]].replace(/^(a|an) /,'')):'',land:a.ASSESSORYEAR_LANDTOTAL||0,building:a.ASSESSORYEAR_IMPTOTAL||0,shared:rec.length>1?rec.length:0,rings:f.geometry&&f.geometry.rings}); }
  return out;
}
