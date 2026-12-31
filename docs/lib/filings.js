/* Filings and permits, for both maps: the categories and their colors, a short plain name for each case, one entry per case,
   and the heat map's counting. The data comes from the weekly and daily scrapers.                                          */
import {esc, rgb} from './atlas.js?v=1b371c50';
export {esc, rgb};
// older records from the city's own map layers
export const CITY_TYPES=[{k:'approvals',type:'Approvals (city)',name:'Approvals',color:'#E9695F'},{k:'legal',type:'Legal Non-Conforming Use (city)',name:'Legal non-conforming uses',color:'#2378C3'},{k:'variances',type:'Zoning Variances (city)',name:'Zoning variances',color:'#4F8A5B'}];
// The plain categories people switch on and off. Every agenda record and permit is in exactly one.
export const CATS = [
  {k:'new',      name:'New buildings', note:'permits that look like new construction', color:'#C2410C', on:true},
  {k:'demo',     name:'Demolitions', note:'permits to tear a building down', color:'#232320', on:true},
  {k:'proposed', name:'Proposed projects', note:'rezonings, variances, plats and reviews', color:'#2378C3', on:true, pale:true},
  {k:'incentive',name:'Tax incentives', note:'abatements up for a vote', color:'#E5A000', on:true},
  {k:'existing', name:'Work on existing buildings', note:'permits for additions and rebuilds', color:'#7C8187', on:false},
  {k:'unclear',  name:'New or existing not clear', note:'permits the records don\u2019t settle', color:'#C9C4BA', on:false},
];
export const CAT = Object.fromEntries(CATS.map(c=>[c.k,c]));
export const catOf = p => p.group==='permit' ? (p.type==='Demolition permits' ? 'demo' : CAT[p.reads] ? p.reads : 'unclear')
  : p.type==='Tax incentive' ? 'incentive' : 'proposed';
export const PERMIT_TYPES = ["House and duplex permits","Multifamily permits","Commercial permits","Demolition permits"];
export const colorFor=p=>p.group==='city'?(CITY_TYPES.find(c=>c.type===p.type)||{color:'#8A6FB0'}).color:CAT[catOf(p)].color;
export const nice = a => String(a||'').toLowerCase().replace(/\b[a-z]/g,c=>c.toUpperCase()).replace(/(\d)(St|Nd|Rd|Th)\b/g,(m,n,x)=>n+x.toLowerCase());
export const TT = {"Rezoning":"Rezoning","Variance / Special Exception":"Variance","Plat / Subdivision":"New subdivision","Modification":"Change to site commitments","Commitment / Covenant":"Change to site commitments","Approval / Appeal":"Approval or appeal","Historic (IHPC)":"Historic district review","Other":"Other filing"};
// A short, plain name for a case, cut from the city's own agenda wording.
export function projectTitle(p){
  if(p.group==='permit'){
    const w={H:['house or duplex','a house or duplex'],M:['multifamily building','a multifamily building'],C:['commercial building','a commercial building']}[p.type[0]]||['building','a building'];
    return (p.type[0]==='D' ? 'Demolition' : p.reads==='new' ? 'New '+w[0] : p.reads==='existing' ? 'Work on '+w[1] : 'Permit for '+w[1])+(p.count>1?' ('+p.count+' permits)':'');
  }
  if(p.group==='city') return p.type.replace(' (city)','');
  if(/-VAC-/.test(p.case||'')) return 'Closing a street or alley';
  if(p.type==='Modification') return TT[p.type];
  const s=String(p.summary||'').replace(/\s+/g,' ').replace(/\s\(\d+\)/g,'').replace(/(\d)\s?-\s(acre|foot|feet|unit|story|space|family)/gi,'$1-$2').replace(/(\w)- (family|unit|foot|story)/gi,'$1-$2');
  const tidy=t=>{
    t=t.split(/\s*(?:[()]|;|,(?!\d{3})|\*\*|\.(?=\s|$)|\bper plans\b|\bconsisting\b|\bwhich\b|\bthat\b|\bwithin\b|\bon proposed\b|\blocated\b|\bwhere\b|\bassociated with\b|\bPETITION|\bStaff\b|\bPART\b|\bwith(?:out)? (?!attached|associated|accessory|a drive|drive))/)[0];
    t=t.replace(/^(?:(?:the )?(?:construction|development|operation|location|use|erection|expansion) (?:and use )?of |the |an? |proposed |for )+/i,'').replace(/[\s)]+$|\s+(?:and|or|of|to|in|with|for|a|an|the|partially)$/i,'').trim();
    if(/^lots? \w+$|-(?:story|unit|foot|family)$|^(?:development|construction|one|two|three|four|five|six|seven|eight|nine|ten|\d+)$/i.test(t)) return '';
    t=t.replace(/ on an? [\d.,]+.*$/,'');
    if(t.length>64) t=t.slice(0,62).replace(/\s+\S*$/,'')+'…';
    return t;
  };
  const cap=t=>t.charAt(0).toUpperCase()+t.slice(1);
  let m, t;
  if(p.type==='Tax incentive'){
    m=s.match(/Resolution(?: \w+)? for (.+?),? (?:located|at) /i);
    return (/abatement/i.test(s)?'Tax abatement':'Tax incentive')+(m&&m[1].length<70?': '+m[1]:'');
  }
  if(p.type==='Plat / Subdivision' && (m=s.match(/dividing ([\d.]+)[ -]*acres? into (.+)/i)) && (t=tidy(m[2].replace(/\s\(\d+\)/,''))).length>3) return 'Split '+m[1]+' acres into '+t;
  if((m=s.match(/\bto (provide for|allow for|allow|permit|legally establish)\s+(.+)/i)) && (t=tidy(m[2])).length>3)
    return /legally/i.test(m[1]) ? 'Legalize '+t : cap(t);
  if((m=s.match(/Request:\s*(.+)/i)) && (t=tidy(m[1])).length>3) return cap(t);
  if(p.zoning_from && /\d|CBD|C-S|D-[PSA]/.test(p.zoning_to||'')) return 'Rezone from '+p.zoning_from+' to '+p.zoning_to;
  return TT[p.type]||p.type||'Filing';
}

export const PLAIN = new Set([...Object.values(TT), 'MDC Resolution', 'DMD contract', 'Closing a street or alley']);

export const isoDay = d => new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,10);
export const TODAY = isoDay(new Date()), YEAR_AGO = isoDay(new Date(Date.now()-365*864e5));
export const dayOf = p => p.group==='permit' ? p.permits[0][0] : p.meeting_date||'';
// One entry per case (its next hearing, else its latest) and per permit address.
export function distinct(list){
  const by=new Map();
  list.forEach(f=>{
    const p=f.properties, k=p.group==='permit' ? f : p.case||f, cur=by.get(k);
    if(!cur){ by.set(k,f); return; }
    const a=dayOf(p), b=dayOf(cur.properties);
    if(a>=TODAY ? (b<TODAY || a<b) : (b<TODAY && a>b)) by.set(k,f);
  });
  return [...by.values()];
}

/* ---------- the records ---------- */
const D=new URL('../data/',import.meta.url).href, get=f=>fetch(D+f).then(r=>r.json()).catch(()=>null);
const tag=(j,group)=>(j&&j.features||[]).map(f=>{ f.properties.group=group; return f; });
const placed=f=>f.geometry&&isFinite(f.geometry.coordinates[0])&&isFinite(f.geometry.coordinates[1]);     // a few city records have no coordinates
let city; export const loadCity=()=>city||(city=get('city_layers.geojson').then(j=>tag(j,'city').filter(placed)));
export async function loadFilings(withCity=true){
  const [a,p,c]=await Promise.all([get('filings.geojson'),get('permits.geojson'),withCity?get('city_layers.geojson'):null]);
  return {features:[...tag(a,'agenda'),...tag(c,'city'),...tag(p,'permit')].filter(placed),updated:c&&c.updated||a&&a.updated||null,through:p&&p.through};
}

/* ---------- heat map ----------
   Counts the cases within a distance of every spot: full weight to three quarters of it, fading out by one and a quarter.
   A case counts once however many hearings it had; one that covers several lots is split across them.                    */
export const HEAT_RAMP=['#FBE6A6','#F3C04C','#DC9222','#AD6315','#6F3A12'];
const MI_LAT=1/69, MI_LNG=1/(69.172*Math.cos(39.78*Math.PI/180)), W=-86.36, E=-85.90, S=39.60, N=39.96, LADDER=[1,2,5,10,20,50,100,200,500,1000,2000];
export const miles=(x,y,lng,lat)=>Math.hypot((x-lng)/MI_LNG,(y-lat)/MI_LAT);
export function heatPoints(list){
  const cases=new Map(), pts=[];
  list.forEach((f,i)=>{ const [lng,lat]=f.geometry.coordinates, k=String(f.properties.case||'').toUpperCase().replace(/[^A-Z0-9]/g,'')||('#'+i); if(!cases.has(k)) cases.set(k,new Map());
    const spots=cases.get(k), at=lng.toFixed(5)+','+lat.toFixed(5); if(!spots.has(at)) spots.set(at,{lng,lat,k,p:f.properties}); });
  cases.forEach(spots=>spots.forEach(s=>{ s.w=1/spots.size; pts.push(s); })); return {pts,n:cases.size};
}
// one county-wide grid per distance, so colors hold still while you move
export function heatGrid(pts,r){
  const dx=r/8*MI_LNG, dy=r/8*MI_LAT, nx=Math.ceil((E-W)/dx)+1, ny=Math.ceil((N-S)/dy)+1, v=new Float32Array(nx*ny), reach=10;
  pts.forEach(p=>{ const gx=(p.lng-W)/dx, gy=(N-p.lat)/dy;
    for(let j=Math.max(0,Math.ceil(gy-reach)); j<=Math.min(ny-1,gy+reach); j++) for(let i=Math.max(0,Math.ceil(gx-reach)); i<=Math.min(nx-1,gx+reach); i++){ const t=(1.25-Math.hypot(i-gx,j-gy)/8)/.5; if(t>0) v[j*nx+i]+=p.w*(t>=1?1:t*t*(3-2*t)); } });
  let max=0; for(let i=0;i<v.length;i++) if(v[i]>max) max=v[i];
  return {r,dx,dy,nx,ny,v,W,N,steps:LADDER.filter(n=>n===1||n<=max).slice(-HEAT_RAMP.length)};
}
export function heatNear(pts,lng,lat,r){ const seen=new Map(); pts.forEach(p=>{ if(!seen.has(p.k)&&miles(p.lng,p.lat,lng,lat)<=r) seen.set(p.k,p.p); }); return seen; }
// the whole county as a picture, for a map that lays pictures on the ground: corners first, then the canvas
export function heatPicture(g,w=1500){
  const merc=y=>Math.log(Math.tan(Math.PI/4+y*Math.PI/360)), top=merc(N), low=merc(S), h=Math.round(w*(top-low)/((E-W)*Math.PI/180)), c=document.createElement('canvas'); c.width=w; c.height=h;
  const ctx=c.getContext('2d'), img=ctx.createImageData(w,h), d=img.data, cut=g.steps.map(n=>n-.5), C=HEAT_RAMP.map(rgb);
  for(let y=0;y<h;y++){ const lat=(Math.atan(Math.exp(top+(low-top)*(y+.5)/h))*2-Math.PI/2)*180/Math.PI, gy=(N-lat)/g.dy, j=Math.floor(gy), fy=gy-j; if(j<0||j>=g.ny-1) continue;
    for(let x=0;x<w;x++){ const gx=(E-W)*(x+.5)/w/g.dx, i=Math.floor(gx), fx=gx-i; if(i>=g.nx-1) continue; const o=j*g.nx+i, v=(g.v[o]*(1-fx)+g.v[o+1]*fx)*(1-fy)+(g.v[o+g.nx]*(1-fx)+g.v[o+g.nx+1]*fx)*fy; if(v<cut[0]) continue;
      let s=0; while(s<cut.length-1&&v>=cut[s+1]) s++; const q=(y*w+x)*4; d[q]=C[s][0]; d[q+1]=C[s][1]; d[q+2]=C[s][2]; d[q+3]=255; } }
  ctx.putImageData(img,0,0); return {url:c.toDataURL(),corners:[[W,N],[E,N],[E,S],[W,S]]};
}
// a mile at county scale, then half, then a quarter; zoom as the 2D map counts it, which is one more than the 3D map
export const heatReach=z=>z>=14?.25:z>=12?.5:1, reachName=r=>r===1?'a mile':r===.5?'half a mile':'a quarter mile';
export const heatRamp=(steps,css='')=>`<div class="cells">${steps.map((n,i)=>`<i style="background:${HEAT_RAMP[i]}${css}"></i>`).join('')}</div><div class="cuts from">${steps.map((n,i)=>`<span>${n}${i===steps.length-1?'+':''}</span>`).join('')}</div>`;

/* ---------- a permit in words ----------
   New building or work on an old one? The permit list doesn't say, so scraper/permits.py reads it from the lot: a reading, and worded as one. */
export const READS={new:'Likely a new building',existing:'Likely work on an existing building',unclear:'New or existing: not clear from city records'};
export const permitReads=p=>p.reads==='demolition'?(p.stages['In review']?'Demolition under review':p.stages.Issued||p.stages['Ready to issue']?'Demolition permitted':'Demolition permit closed out'):READS[p.reads]||READS.unclear;
export function lotLine(p){
  const l=p.lot; if(!l) return ''; const usd=v=>'$'+v.toLocaleString('en-US'), worth=l.building?'assessed at '+usd(l.building):'';
  if(p.reads==='demolition') return l.is?'City records list '+l.is+' on this lot'+(l.building?', the building assessed at '+usd(l.building):'')+'.':'';
  if(p.reads==='new') return 'The city lists this as '+(l.is||'vacant land')+' and maps no building here.';
  if(p.reads==='existing') return 'City records show '+(l.is||'a building')+' here'+(worth?', the building '+worth:'')+'.';
  if(l.mapped) return 'The city lists this as '+(l.is||'vacant land')+', but its map shows a building here.';
  return (l.is?'City records show '+l.is+' here':'City records show this lot')+(worth?', with improvements '+worth:', with no building value on file')+'.'; }
export const permitStages=p=>['Issued','Ready to issue','In review','Closed'].filter(k=>p.stages[k]).map(k=>p.stages[k].toLocaleString('en-US')+' '+k.toLowerCase()).join(', ');
export const ACCELA='https://aca-prod.accela.com/INDY/Cap/CapHome.aspx?module=Permits&TabName=Permits';
