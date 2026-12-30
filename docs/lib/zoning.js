/* What the zoning allows on one lot: the shape a building has to fit inside, and the uses.
   The math and the standards are the Build page's own (lot-yield.js, data/dimensional.json, data/use_matrix.json).
   This file gathers the lot's surroundings from the city and sorts the answer for the 3D map.                    */
const SVC='https://gis.indy.gov/server/rest/services/MapIndy/Zoning/MapServer/', FIELDS='PARCEL_C,STNUMBER,FULL_STNAME,ESTSQFT,PROPERTY_SUB_CLASS_DESCRIPTION';
const J=f=>fetch(location.origin+'/data/'+f).then(r=>r.json());
let ready=null, M=null, D=null, LY=null;
const load=()=>ready||(ready=Promise.all([J('use_matrix.json'),J('dimensional.json'),import(location.origin+'/lot-yield.js')]).then(([m,d])=>{ M=m; D=d; LY=window.LotYield; }).catch(e=>{ ready=null; throw e; }));
const ask=(layer,q)=>fetch(SVC+layer+'/query?'+q).then(r=>r.json()).then(j=>{ if(j.error) throw new Error('city map'); return j; });
const norm=v=>String(v||'').toUpperCase().replace(/\s+/g,''), bare=v=>norm(v).replace(/-/g,'');

// P by right, S special exception, V only in a long-vacant building, A only beside a main use, N no
export function classify(raw,use){
  const v=norm(raw), hit=l=>(l||[]).some(d=>bare(v)===bare(d)||v.startsWith(norm(d)));
  if(Object.keys(M.special_prefixes||{}).some(p=>v.startsWith(norm(p)))) return 'X';
  return ['P','S','V','A'].find(k=>hit(use[k]))||(hit(M.districts_known)?'N':'U');
}

export async function zoningAt(lng,lat,street){
  await load();
  const pt='geometry='+lng+','+lat+'&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects', geo='&outSR=4326&geometryPrecision=7&f=geojson';
  const [pj,zj]=await Promise.all([ask(28,pt+'&outFields='+FIELDS+geo),ask(6,pt+'&outFields=LABEL&returnGeometry=false&f=json')]);
  const parcel=(pj.features||[])[0], raw=((zj.features||[])[0]||{attributes:{}}).attributes.LABEL;
  if(!parcel||!parcel.geometry||!raw) return {none:'street'};
  const v=norm(raw), sp=Object.keys(M.special_prefixes||{}).find(p=>v.startsWith(norm(p))), dk=LY.resolveDistrict(raw,D);
  let x0=180,y0=90,x1=-180,y1=-90; (function walk(c){ if(typeof c[0]==='number'){ x0=Math.min(x0,c[0]); x1=Math.max(x1,c[0]); y0=Math.min(y0,c[1]); y1=Math.max(y1,c[1]); } else c.forEach(walk); })(parcel.geometry.coordinates);
  const out={district:raw, name:dk&&D.districts[dk]&&D.districts[dk].name, rings:parcel.geometry.type==='Polygon'?parcel.geometry.coordinates:parcel.geometry.coordinates[0]};
  if(!sp){ out.uses={P:[],S:[],V:[],A:[],N:[]}; M.uses.forEach(u=>{ const c=classify(raw,u); if(out.uses[c]) out.uses[c].push(u); }); }
  if(sp||!dk){ out.special=sp?M.special_prefixes[sp].replace(/\s*\(§.*$/,''):'This district has no table of heights and yards'; return out; }
  const dx=.0009, dy=.0007, box=(a,b,c,d)=>'geometry='+[a,b,c,d].map(q=>q.toFixed(6)).join(',')+'&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects', env=box(x0-dx,y0-dy,x1+dx,y1+dy)+geo;
  // overlays cover any lot they touch, so test the lot's own outline, not a point or a box around it
  const ring=parcel.geometry.type==='Polygon'&&parcel.geometry.coordinates[0].length<=90?parcel.geometry.coordinates[0].map(c=>[+c[0].toFixed(6),+c[1].toFixed(6)]):null;
  const count=l=>ask(l,(ring?'geometry='+encodeURIComponent(JSON.stringify({rings:[ring],spatialReference:{wkid:4326}}))+'&geometryType=esriGeometryPolygon&inSR=4326&spatialRel=esriSpatialRelIntersects':box(x0,y0,x1,y1))+'&returnCountOnly=true&f=json').then(j=>j.count>0).catch(()=>false);
  const [nb,zo,st,cx,tod,historic]=await Promise.all([ask(28,env+'&outFields='+FIELDS),ask(6,env+'&outFields=LABEL'),ask(30,env+'&outFields=FULL_STNAME,T_FARE,PROP_ROW'),ask(21,pt+'&outFields=COMPACTCONTEXTAREA&returnGeometry=false&f=json'),count(32),count(18)]);
  const ctx=(cx.features||[]).some(f=>/compact/i.test(f.attributes.COMPACTCONTEXTAREA||''))?'compact':'metro';
  const lot=LY.analyzeLot({parcel,neighbors:nb.features||[],zoning:zo.features||[],streets:st.features||[],buildings:[],addressStreet:street||''});
  if(!lot){ out.special='The outline of this lot couldn’t be read'; return out; }
  const opts={tod:{inOverlay:tod,historic}}, base=LY.study(lot,raw,ctx,D,null,opts);
  Object.assign(out,{historic,lot,compact:ctx==='compact'});
  if(!base.ok){ out.special=base.message||'This district has no table of heights and yards'; return out; }
  const flat=p=>p.map(lot.toLL), FT=.3048, slabs=s=>s.massing.parked.map(f=>({r:flat(f.poly),b:f.z0*FT,h:f.z1*FT}));
  out.shells=base.massing.shells.map(s=>({r:flat(s.poly),b:s.z0*FT,h:s.z1*FT}));
  out.open=base.massing.open; out.feet=base.massing.top; out.floors=base.floors; out.ground=base.zoning.footprint; out.most=base.zoning.gfa; out.area=lot.area; out.rules=base.rules; out.flags=base.flags;
  // what each common use would come to on this lot, parking included
  out.fits=LY.menu(lot,raw,ctx,D,M.uses,u=>classify(raw,u)==='P',opts).filter(m=>m.s.parked.gfa>1&&m.s.parked.units!==0).map(({use,s})=>({id:use.id,label:use.label,homes:s.parked.units,word:s.unitWord,sf:s.parked.gfa,floors:s.floors.n,stalls:s.parking.exempt?0:s.parking.unknown?null:s.parked.stalls,slabs:slabs(s),group:use.group}));
  return out;
}
