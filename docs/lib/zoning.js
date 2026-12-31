/* What the zoning allows on one lot: the shape a building has to fit inside, and the uses.
   The math and the standards are the Build page's own (lot-yield.js, data/dimensional.json, data/use_matrix.json).
   This file gathers the lot's surroundings from the city and puts the answer in words, for both maps.                          */
import {esc, n0} from './atlas.js?v=eef3f25a';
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

export const district=z=>String(z||'').trim().replace(/^D(?=[APS\d])/,'D-').replace(/^C(?=[S\d])/,'C-').replace(/^(I|MU|SU|HD|CBD|PK|UQ|SZ)(?=\d)/,'$1-');
// the panel beside the blue shape; x is {label, z: the answer above, fit: which use is drawn, or -1}
export function zoneHTML(x,links){ const z=x.z, name=esc(x.label||'This lot'); if(!z) return `<div class="d"><h2>${name}</h2><p>${x.failed?'The city’s zoning map isn’t answering. Try again in a minute.':'Reading the lot, its neighbors and the zoning…'}</p></div>`;
    if(z.none) return `<div class="d"><h2>${name}</h2><p>There’s no lot at this spot. It may be street or river. Click inside a lot and try again.</p></div>`;
    const cap=z.feet&&!z.open, f=z.floors, pct=z.area&&Math.round(z.ground/z.area*100), n=v=>v===2.5?'2½':v, groups=l=>{ const g={}; l.forEach(u=>(g[u.group]=g[u.group]||[]).push(u.label)); return '<dl>'+Object.entries(g).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${v.map(esc).join(', ')}</dd>`).join('')+'</dl>'; }, fold=(t,l)=>l.length?`<details><summary>${t} (${l.length})</summary>${groups(l)}</details>`:'';
    return `<div class="d"><div class="st"><i style="width:16px;height:16px;background:#2378C3;opacity:.75"></i>What the zoning allows</div><h2>${name}</h2><div class="where">Zoned ${esc(district(z.district))}${z.name?', '+esc(z.name):''}</div>`
      +(z.special?`<p class="now">${esc(z.special.replace(/ — /g,': ').replace(/\.$/,''))}.</p><p class="soft">Districts like this follow their own approved plan, so there’s no standard shape to draw.</p>`
      :`<p class="now">${cap?`A new building can be up to <b>${Math.round(z.feet)} feet</b> tall, about ${n(f.max)} ${f.max===1?'floor':'floors'}`:`There’s <b>no height limit</b> in feet. The shape is drawn at ${Math.round(z.feet)} feet`}, and can cover up to <b>${pct}%</b> of the lot.</p><p class="soft">The blue shape on the map is the space a new building has to stay inside.${z.historic?' This is a historic district, so the city’s preservation commission also has to approve new buildings and can set its own limits.':''}</p>
        ${z.fits.length?`<h3>See what fits</h3><ul class="fits"><li><button type="button" data-fit="-1" aria-pressed="${x.fit<0}">Just the limits</button></li>${z.fits.map((m,i)=>`<li><button type="button" data-fit="${i}" aria-pressed="${x.fit===i}">${esc(m.label)}<span>${m.homes!=null?n0(m.homes)+' '+(m.homes===1?m.word.replace(/s$/,''):m.word)+', ':n0(Math.round(m.sf/100)*100)+' sq ft, '}${n(m.floors)} ${m.floors===1?'floor':'floors'}${m.stalls?', '+n0(m.stalls)+' parking '+(m.stalls===1?'space':'spaces'):m.stalls===0?', no parking required':''}</span></button></li>`).join('')}</ul>`:''}`)
      +(z.uses?`<h3>Uses allowed</h3>${z.uses.P.some(u=>u.group==='Housing')?'':'<p style="margin-top:6px">No kind of housing is allowed here by right.</p>'}${z.uses.P.length?groups(z.uses.P):'<p class="soft">None in the standard table.</p>'}${fold('Needs a public hearing first',z.uses.S)}${fold('Only in a building empty 5 years or more',z.uses.V)}${fold('Only beside a main use',z.uses.A)}${fold('Not allowed',z.uses.N)}`:'')
      +(z.rules?`<details><summary>The rules behind the shape</summary><table style="margin-top:0">${z.rules.map(q=>`<tr><td>${esc(q.label)}</td><td>${esc(q.value)}</td></tr>`).join('')}</table>${z.flags.length?z.flags.map(t=>`<p class="soft" style="margin-top:8px">${esc(t)}</p>`).join(''):''}</details>`:'')
      +links+`<p class="soft">A first look, not a zoning ruling. Rules are from the ordinance in effect since March 2, 2026. Homes average 800 square feet, and parking is laid out on the surface. Past variances, commitments, flood rules and downtown design review aren’t checked.</p></div>`; }

/* a lot's zoning in one plain sentence, from the same table of uses */
const KIND={sf_detached:'houses',duplex:'duplexes',triplex_fourplex:'three- and four-unit buildings',townhomes:'townhomes',apartments:'apartments'};
const WORD={'Food & drink':'food and drink','Shops & services':'shops','Offices & R&D':'offices','Making & industry':'industry','Lodging':'hotels','Auto & transport':'auto businesses','Community & institutions':'schools and churches'};
const join=l=>l.length<2?l.join(''):l.slice(0,-1).join(', ')+' and '+l[l.length-1];
let uses=null;
export async function zoneLine(zoning){
  const z=String(zoning||'').split(',')[0].trim(); if(!z) return ''; uses=uses||J('use_matrix.json').catch(()=>{ uses=null; return null; }); const m=await uses; if(!m) return ''; M=M||m;
  if(/^D-?P/i.test(z)) return 'This land follows its own approved plan instead of the standard rules.'; if(/^SU/i.test(z)) return z+' land is set aside for one particular use, like a school, a church or a utility.'; if(/^(HP|HD)/i.test(z)) return '';
  const ok=m.uses.filter(u=>classify(z,u)==='P'), homes=Object.keys(KIND).filter(k=>ok.some(u=>u.id===k)).map(k=>KIND[k]); if(!ok.length) return '';
  const n={}; ok.forEach(u=>{ if(WORD[u.group]) n[u.group]=(n[u.group]||0)+1; }); const other=Object.keys(n).sort((a,b)=>n[b]-n[a]).filter(g=>g!=='Community & institutions'||homes.length).slice(0,3).map(g=>WORD[g]);
  return homes.length?`${z} zoning allows ${join(homes)} without a public hearing.`:`${z} zoning is mostly for ${join(other)}. New housing isn’t allowed without special permission.`;
}
