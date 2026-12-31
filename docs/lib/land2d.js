/* Land data on the 2D map: the panel, the legend and the clicks. What it shows (measures, colors, totals, wording) comes from
   lib/atlas.js, the same file the 3D map reads, and lib/flat.js colors the ground.                                         */
import {val, land, need, total, flipRule, kinds, NOW, VAL, IFS, VSORT, measures, ramp, lead, sub, shade, about, areaOf, areaTable, token, readToken, worth, esc, ST, icon, money, table, n0, indexes} from './atlas.js?v=b8650076';
import {how} from './guide.js?v=b8650076';
import {under} from './lots.js?v=b8650076';
export {indexes, token, readToken, val};
const $=id=>document.getElementById(id), IFTEXT={2:'Up to four homes on house lots'}, CLOSE=16;

export function landView({L,map,flat,pickArea,changed}){
  const box=$('landBox'); let on=false, rows=[], more=false;
  box.innerHTML=`<select id="landM" aria-label="What to color by">${measures()}</select>
    <div class="viewswitch" role="group" aria-label="Show it by" style="margin-top:8px"><button type="button" data-by="lot">By lot</button><button type="button" data-by="area">By area</button></div>
    <fieldset id="landIf"><legend>What if the city allowed…</legend>${IFS.map(([b,n])=>`<label><input type="checkbox" value="${b}">${IFTEXT[b]||n}</label>`).join('')}</fieldset>
    <div id="landLead" class="lead" role="status"></div><h2>Neighborhoods</h2><select id="landS" aria-label="Order">${Object.entries(VSORT).map(([k,v])=>`<option value="${k}">${v[0]}</option>`).join('')}</select><ul class="hoods" id="landList"></ul><button type="button" class="wide" id="landMore">Show all 99</button>`;
  const key=L.control({position:'bottomleft'}); let kb;
  key.onAdd=()=>{ kb=L.DomUtil.create('div','heatkey landkey'); kb.hidden=true; L.DomEvent.disableClickPropagation(kb); return kb; }; key.addTo(map);
  const byArea=()=>val.by==='area'||map.getZoom()<CLOSE;
  function legend(){ kb.hidden=!on; if(!on) return; const pick=(val.m==='g'||val.m==='x')&&!byArea();
    kb.innerHTML=(pick?'<div class="kinds">'+NOW.map(q=>`<label><input type="checkbox" value="${q.k}" ${kinds().has(q.k)?'checked':''}>${q.name}</label>`).join('')+'</div>':'')+ramp(byArea(),val.by==='lot')+'<div class="here" aria-hidden="true"></div>'+how(val.m); }
  function list(){
    $('landM').value=val.m; $('landIf').hidden=val.m!=='x'; $('landIf').querySelectorAll('input').forEach(c=>c.checked=!!(val.if&+c.value)); box.querySelectorAll('[data-by]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.by===val.by));
    const {V,W}=land; if(!V||val.m==='x'&&!W){ $('landLead').textContent='Loading…'; $('landList').innerHTML=''; return; }
    $('landLead').innerHTML=lead(); rows=[...V.hoods].sort(VSORT[$('landS').value][1]);
    $('landList').innerHTML=rows.slice(0,more?200:8).map((o,i)=>`<li><button type="button" data-i="${i}"><i style="background:${o[val.m]?shade(o[val.m],val.m,'cutsHood'):'#D3D6D6'}"></i><b>${esc(o.n)}</b><em>${val.m==='x'?about(o.x||0):o[val.m]?VAL[val.m].say(o[val.m]):''}</em><span>${sub(o)}</span></button></li>`).join(''); $('landMore').hidden=more; $('landMore').textContent='Show all '+rows.length; }
  function show(){ if(flat()) flat().land(on); legend(); if(!on) return; list();
    need().then(()=>{ if(!on) return; flat()&&flat().land(true); legend(); list(); }).catch(e=>{ console.warn(e); $('landLead').textContent='The figures didn’t load. Try again in a minute.'; }); }
  $('landM').addEventListener('change',e=>{ val.m=e.target.value; $('landS').value='value'; show(); changed(); });
  $('landS').addEventListener('change',list); $('landMore').addEventListener('click',()=>{ more=true; list(); });
  $('landIf').addEventListener('change',e=>{ flipRule(+e.target.value,e.target.checked); total(); show(); changed(); });
  box.addEventListener('click',e=>{ const b=e.target.closest('[data-by]'), h=e.target.closest('[data-i]'); if(b){ val.by=b.dataset.by; show(); changed(); } if(h) pickArea(rows[h.dataset.i].n); });
  kb.addEventListener('change',e=>{ const k=e.target.value; e.target.checked?kinds().add(k):kinds().delete(k); if(flat()) flat().land(true); });
  let wide=null; map.on('zoomend',()=>{ const w=byArea(); if(w!==wide){ wide=w; if(on) legend(); } });
  let turn=0; map.on('mousemove',async e=>{ if(!on) return; const me=++turn, el=kb.querySelector('.here'); if(!el) return; let v;
    if(byArea()){ const h=flat()&&flat().hexAt(e.latlng); v=h&&h[val.m]; }else{ const f=(await under([{lng:e.latlng.lng,lat:e.latlng.lat}]))[0]; v=f&&worth(f); } if(me===turn) el.textContent=v?VAL[val.m].say(v)+' under the pointer':''; });
  return {show(yes){ on=yes; box.hidden=!yes; show(); }, close:()=>!byArea(),
    // a click on a hexagon: its figures, as on the 3D map
    area(ll){ const h=flat()&&land.V&&flat().hexAt(ll); if(!h) return; const a=areaOf(h);
      L.popup({maxWidth:300}).setLatLng(ll).setContent('<div class="pop land"><div class="addr" style="margin-top:0">This area</div><div class="summary">A hexagon about a third of a mile across'+(a.hood?', in '+esc(a.hood):'')+'.</div>'+areaTable(a)+'<div class="acts"><a href="/report?at='+ll.lat.toFixed(5)+','+ll.lng.toFixed(5)+'" target="_top">Report for this mile</a></div></div>').openOn(map); }};
}

/* major projects, the same hand-kept list the 3D map draws; stages holds the ones to show */
export async function projectLayer({L,map,POPUP,stages}){
  const {projects}=await fetch('/data/projects.json').then(r=>r.json()), g=L.layerGroup(), all=projects.map(p=>{ const px=(p.cost||0)>390?26:22; return [p,L.marker([p.at[1],p.at[0]],{icon:L.divIcon({className:'pin',html:icon(ST[p.stage],px),iconSize:[px,px]}),title:p.name,alt:p.name+', '+ST[p.stage].name,riseOnHover:true,zIndexOffset:500})
    .bindPopup(()=>`<div class="pop land">${p.img?`<img class="shot" src="/img/projects/${esc(p.img.f)}" alt="${esc(p.img.alt)}"><div class="credit">${p.img.url?`<a href="${esc(p.img.url)}" target="_blank" rel="noopener">${esc(p.img.by)}</a>`:esc(p.img.by)}</div>`:''}<div class="stage">${icon(ST[p.stage],16)}${ST[p.stage].name}</div><div class="addr">${esc(p.name)}</div><div class="summary">${esc(p.what)} ${esc(p.now)}${p.loose?` <span class="soft">${esc(p.loose.split(',')[0])}.</span>`:''}</div>${table([['Proposed',p.stage==='never'&&(p.year?String(p.year):'Date not confirmed')],['Cost',money(p.cost,p.upto)],['Homes',p.homes&&n0(p.homes)],['Floors',p.stories],['Opening',p.open&&esc(p.open)]])}<div class="acts">${p.src.slice(0,2).map(([t,u])=>`<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>`).join('')}<a href="/3d#p=${encodeURIComponent(p.id)}">See it in 3D</a></div></div>`,POPUP)]; });
  g.sift=()=>all.forEach(([p,m])=>g[stages.has(p.stage)?'addLayer':'removeLayer'](m)); g.sift(); g.count=k=>all.filter(q=>q[0].stage===k).length; return g;
}

/* what the zoning allows on one lot: the space a building has to stay inside, seen from above, and what fits in it */
export async function zoneView({L,map,lot,popup,links}){
  const Z=await import('./zoning.js?v=b8650076'), g=L.layerGroup().addTo(map), x={label:lot.address,fit:-1}, set=()=>popup.setContent('<div class="pop land zone">'+Z.zoneHTML(x,links)+'</div>'), street=/^\s*\d+[A-Z]?\s+(?:[NSEW]\s+)?(.+)/i.exec(lot.address||'');
  popup.on('remove',()=>map.removeLayer(g)); set(); try{ x.z=await Z.zoningAt(lot.lng,lot.lat,street&&street[1]); }catch(e){ console.warn(e); x.failed=true; } if(!map.hasLayer(popup)) return;
  const poly=(r,o)=>L.polygon(r.map(([a,b])=>[b,a]),{pane:'lot',interactive:false,...o}).addTo(g), flat=v=>v.filter((s,i)=>v.findIndex(t=>JSON.stringify(t.r)===JSON.stringify(s.r))===i);
  const draw=()=>{ g.clearLayers(); const z=x.z; if(!z||!z.rings) return; z.rings.forEach(r=>poly(r,{color:'#232320',weight:2.6,fill:false}));
    if(z.shells) flat(z.shells).forEach((s,i)=>poly(s.r,{color:'#2378C3',weight:2,dashArray:i?'5 4':null,fillColor:'#2378C3',fillOpacity:i?.1:.3})); const f=z.fits&&z.fits[x.fit]; if(f) flat(f.slabs).forEach(s=>poly(s.r,{color:'#8A6A10',weight:1.5,fillColor:'#FACE5C',fillOpacity:.75})); };
  set(); draw(); popup._adjustPan(); const el=popup.getElement(); el&&el.addEventListener('click',e=>{ const b=e.target.closest('[data-fit]'); if(!b) return; x.fit=+b.dataset.fit; el.querySelectorAll('[data-fit]').forEach(q=>q.setAttribute('aria-pressed',q===b)); draw(); });
}
