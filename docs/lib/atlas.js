/* What both maps show: project stages, transit lines, and the land data layers (property value, development potential,
   the 15-minute city and the zoning switches), with their colors, words and totals. The 2D and 3D pages differ only in
   how they draw. The numbers are built by scraper/parcels.py and scraper/indexes/.                                   */
const D=new URL('../data/',import.meta.url).href, J=f=>fetch(D+f).then(r=>{ if(!r.ok) throw new Error(f+' '+r.status); return r.json(); });
export const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const n0=x=>x.toLocaleString('en-US'), rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
export const money=(m,up)=>m==null?'':(up?'Up to ':'')+'$'+(m>=1000?(m/1000).toFixed(m%1000?m%100?2:1:0)+'B':m+'M');

// the ground: quiet enough for the data to read on top
export const GROUND={subplace_label:'#5B6266', subplace_label_halo:'#F4F6F5', background:'#E3E8E6', earth:'#E8ECEA', park_a:'#CFE0C6', park_b:'#C6DABC', wood_a:'#CBDDC1', wood_b:'#C3D7B8', scrub_a:'#D6E3CE', scrub_b:'#CFDFC6', water:'#A3C6D8',
  pedestrian:'#EEF1EF', school:'#E4E9E4', hospital:'#ECE6E6', industrial:'#E1E6E5', zoo:'#CFE0C6', aerodrome:'#DADFDF', minor_service:'#F3F5F4', minor_a:'#FFFFFF', minor_b:'#FFFFFF', link:'#C9D3D8', major:'#FFFFFF', highway:'#B9C7CF',
  minor_casing:'#D3D9D7', major_casing_early:'#C9D1CF', major_casing_late:'#C9D1CF', highway_casing_early:'#9FB0B9', highway_casing_late:'#9FB0B9', link_casing:'#B4C0C6', minor_service_casing:'#DCE1DF'};

/* ---------- major projects and transit ---------- */
export const STAGES=[
  {k:'planned',name:'Planned',c:'#4650B4',d:'<circle cx="12" cy="12" r="8.4" fill="none" stroke="#fff" stroke-width="3.2" stroke-dasharray="3.9 2.7"/>'},
  {k:'approved',name:'Approved',c:'#A87008',d:'<rect x="7.6" y="7.6" width="8.8" height="8.8" fill="#fff"/>'},
  {k:'construction',name:'Under construction',c:'#C8461C',d:'<path d="M12 6.4l5.8 10H6.2z" fill="#fff"/>'},
  {k:'stalled',name:'Stalled or dropped',c:'#6A6E75',d:'<path d="M8 7h2.9v10H8zM13.1 7H16v10h-2.9z" fill="#fff"/>'},
  {k:'done',name:'Finished in 2026',c:'#1C7550',d:'<path d="M6.9 12.3l3.5 3.5 6.8-7.3" fill="none" stroke="#fff" stroke-width="2.7"/>'},
  {k:'never',name:'Never built',c:'#8A3A78',hide:true,d:'<path d="M8 8l8 8M16 8l-8 8" fill="none" stroke="#fff" stroke-width="2.7"/>'}];      // hide: off until someone asks for it
export const ST=Object.fromEntries(STAGES.map(s=>[s.k,s]));
export const icon=(s,px=24)=>`<svg xmlns="http://www.w3.org/2000/svg" width="${px}" height="${px}" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11.4" fill="${s.c}"/>${s.d}</svg>`;
export const LINES={red:{name:'Red Line',c:'#C8102E'},purple:{name:'Purple Line',c:'#7A3FA0'},blue:{name:'Blue Line',c:'#1666B0'}};

// the one list of layers, in the order both maps show it
export const LAYERS=[['projects','Major projects'],['dots','Filings and permits'],['names','Names of filings'],['heat','Heat map of filings'],['value','Property value'],['potential','Development potential'],['walk','15-minute city'],['whatif','What if: change the zoning'],['transit','Rapid transit'],['lots','Lot lines'],['trees','Trees'],['photo','Aerial photo']];
export const layerRows=on=>LAYERS.map(([k,n])=>`<label class="tick"><input type="checkbox" data-l="${k}" ${on(k)?'checked':''}>${n}${k==='transit'?'<span class="key">'+Object.values(LINES).map(l=>`<i style="background:${l.c}"></i>`).join('')+'</span>':''}</label>`).join('');

/* ---------- the layers ---------- */
export const RAMP=['#E3EFD9','#B4DABD','#70BDAF','#3292A0','#1F6488','#1D3766'], WARM=['#FBEDCB','#F6CF86','#EDA457','#D97538','#B04A26','#74291A'], PLUM=['#F0E8F3','#D8C1E0','#B991C9','#9462AF','#6D3B8D','#451E61'];
export const short=v=>'$'+(v>=1e6?+(v/1e6).toFixed(2)+'M':v>=1000?Math.round(v/1000)+'K':v), per=v=>'$'+(v<10?v.toFixed(2):n0(Math.round(v)));
export const VAL={
  r:{group:'Property value',name:'Assessed value',unit:'per sq ft of lot, land and building',ramp:RAMP,cuts:[5,15,30,75,300],cut:(c,i)=>(i?'':'$')+c,say:v=>per(v)+' / sq ft',up:[.35,1500],upArea:[14,400],blank:'Gray: not taxed, or no value on file.',blankArea:'Taxed property only.'},
  q:{group:'Property value',name:'Land value',unit:'per sq ft of lot, building left out',ramp:RAMP,cuts:[1,2,4,8,20],cut:(c,i)=>(i?'':'$')+c,say:v=>per(v)+' / sq ft',up:[2,300],upArea:[95,50],blank:'Gray: not taxed, or no value on file.',blankArea:'Taxed property only.'},
  p:{group:'Property value',name:'Sale price',area:'House sale price',unit:'last sale since January 2024',areaUnit:'median since January 2024',ramp:RAMP,cuts:[125e3,200e3,275e3,375e3,55e4],cut:(c,i)=>i?c/1000:'$'+c/1000+'K',say:short,up:[1/8000,4e6],upArea:[1/260,2e6],blank:'Gray: no single-lot sale on record.',blankArea:'Blank: fewer than 4 sales.'},
  g:{group:'Indexes',name:'Development potential',unit:'0 to 100, higher means more room and demand',ramp:WARM,cuts:[25,40,55,70,80],cut:c=>c,say:v=>String(v),up:[1.4,100],upArea:[42,100],blank:'Gray: hidden here, or not scored.',blankArea:'All scored land, homes included.'},
  w:{group:'Indexes',name:'15-minute city',unit:'0 to 100, how close ten daily needs are on foot',ramp:PLUM,cuts:[15,30,50,65,80],cut:c=>c,say:v=>String(v),up:[1.1,100],upArea:[38,100],blank:'What’s close, not how nice the walk is.',blankArea:'What’s close, not how nice the walk is.'}};
export const NOW=[{k:'e',name:'Empty lots'},{k:'p',name:'Parking lots'},{k:'b',name:'Business and other'},{k:'h',name:'Homes'}], VALUE=['r','q','p'], LAYER={value:'r',potential:'g',walk:'w',whatif:'x'};
export const NEEDS=['Groceries','Pharmacy or clinic','School','Child care','Park or trail','Places to eat (3)','Shops and services (5)','Library, gym or culture','Work (2,000 jobs)','Red or Purple Line','Any bus stop'];
export const PARTS=[['Room to grow',25],['Size of the opportunity',15],['Low value of what’s there now',20],['Location',25],['Demand',15]];
export const FIT=['one house','a duplex','a triplex or fourplex','townhomes','apartments','small shops','a restaurant','offices','a child care center','a hotel','light manufacturing','a warehouse'];
export const SKIP={b:'Something is being built here, or was just permitted.',w:'The assessor lists a building here that isn’t on the city’s building map.',h:'Assessed at almost nothing, which usually means shared or leftover land.',d:'Its zoning follows its own approved plan or a special district, so there’s no standard limit to measure against.',n:'No standard building fits this lot under its zoning.',p:'Public, school or church property in use.',u:'Rail, utility or other unassessed land.',c:'Condos.',m:'Too small to build on.',f:'More than half of it is in the floodplain.',s:'Street or river.'};
// what's picked: the measure, lots or hexagons, raised or flat, and which zoning switches are on (1, 2, 4, 8 added up)
export const val={m:'r',by:'lot',up:false,if:0}, change=o=>o.was&&o.p?Math.round((o.p/o.was-1)*100):null, moved=c=>c==null?'':c===0?'no change':(c>0?'up ':'down ')+Math.abs(c)+'%';
export const BLUE=['#DFE9F6','#AFC8E8','#78A1D6','#4577BD','#294F95','#172F63'];
VAL.x={group:'What if',name:'Change the zoning',unit:'homes the rules would allow on each lot',areaUnit:'homes that could go on empty lots and parking lots',ramp:BLUE,cuts:[2,4,10,30,100],cutsArea:[10,40,120,300,800],cutsHood:[100,400,1500,5000,12000],cut:c=>c,say:v=>n0(v)+(v===1?' home':' homes'),up:[1.2,500],upArea:[1.4,3000],blank:'Gray: no homes, or hidden here.',blankArea:'A ceiling on paper, not a forecast.'};
export const IFS=[[1,'No parking minimums'],[2,'Four homes on house lots'],[4,'Homes on commercial land'],[8,'Apartments near rapid transit']];
// letters on each lot: today, then each change, each without and with parking minimums dropped
export const letters=b=>'A'+(b&1?'B':'')+[[2,'C','D'],[4,'E','F'],[8,'G','H']].map(([k,x,y])=>b&k?x+(b&1?y:''):'').join('');
export const homesIf=(f,b)=>Math.max(0,...[...letters(b)].map(c=>f[c]||0));
export const kept={V:new Set(['e','p','b']),X:new Set(['e','p'])}, kinds=()=>val.m==='x'?kept.X:kept.V;      // which kinds of lot are colored
export function flipRule(bit,yes){ val.if=yes?val.if|bit:val.if&~bit; if(bit===2) kept.X[yes?'add':'delete']('h'); }   // houses are where that change happens
export const about=v=>v>=10000?n0(Math.round(v/1000)*1000):v>=1000?n0(Math.round(v/100)*100):v>=100?n0(Math.round(v/10)*10):n0(v);
export const shade=(v,m=val.m,scale='cuts')=>{ const c=VAL[m][scale]||VAL[m].cuts, {ramp}=VAL[m]; let k=0; while(k<5&&v>=c[k]) k++; return ramp[k]; };
// the number a lot is colored by, or nothing if it isn't
export const worth=f=>{ const m=val.m; if((m==='g'||m==='x')&&!kinds().has(f.k)) return null; return (m==='r'||m==='q'?f[m]/10:m==='x'?homesIf(f,val.if):f[m])||null; };
// the same rules, written for the map to work out by itself: k is 'lots' or 'hex'
export function paint(k){
  const v=VAL[val.m], lots=k==='lots', m=val.m, get=lots&&m==='x'?['max',0,...[...letters(val.if)].map(c=>['coalesce',['get',c],0])]:lots&&(m==='r'||m==='q')?['/',['coalesce',['get',m],0],10]:['coalesce',['get',m],0];
  return {get,color:['step',get,v.ramp[0],...(!lots&&v.cutsArea||v.cuts).flatMap((c,i)=>[c,v.ramp[i+1]])],up:lots?v.up:v.upArea,
    filter:lots&&(m==='x'||m==='g')?['all',m==='x'?['>',get,0]:['has','g'],['in',['get','k'],['literal',[...kinds()]]]]:['has',m]}; }
export const token=()=>val.m+'-'+val.by+(val.up?'-raised':'');       // how a link says what's picked, on both maps
export function readToken(s){ const v=/value=([rqpgwx])-(lot|area)(-raised)?/.exec(s), f=/if=(\d+)/.exec(s); if(f) val.if=+f[1]&15; if(val.if&2) kept.X.add('h'); if(v){ val.m=v[1]; val.by=v[2]; val.up=!!v[3]; } return !!v; }

/* ---------- totals by hexagon, neighborhood and county ---------- */
export const land={V:null,W:null};
let vals, rules;
export const needValues=()=>vals||(vals=Promise.all([J('value_areas.json'),J('places.json').catch(()=>[])]).then(([v,pl])=>{ const by={}; pl.forEach(p=>{ if(p.g==='Neighborhoods') by[p.n]=p.r.map(r=>r.map(q=>[q[1],q[0]])); });
  v.hoods.forEach(o=>{ o.rings=by[o.n]||[]; const all=o.rings.flat(), xs=all.map(q=>q[0]), ys=all.map(q=>q[1]); o.box=[[Math.min(...xs),Math.min(...ys)],[Math.max(...xs),Math.max(...ys)]]; o.at=[(o.box[0][0]+o.box[1][0])/2,(o.box[0][1]+o.box[1][1])/2]; }); land.V=v; total(); }).catch(e=>{ vals=null; throw e; }));
export const needRules=()=>rules||(rules=Promise.all([J('whatif.json'),needValues()]).then(([w])=>{ land.W=w; total(); }).catch(e=>{ rules=null; throw e; }));
export const need=()=>val.m==='x'?needRules():needValues();
// every neighborhood's homes again, for the switches that are on
export function total(){ const {V,W}=land; if(V&&W) V.hoods.forEach(o=>{ const w=W.hoods[o.n]; o.x=w?w[val.if]:0; o.x0=w?w[0]:0; o.w16=w; }); }
const K=320/111320, A=Math.cos(39.77*Math.PI/180), six=(x,y)=>[0,1,2,3,4,5,0].map(i=>[x+K/A*Math.cos(i*Math.PI/3),y+K*Math.sin(i*Math.PI/3)]);
export const inRing=(p,r)=>{ let c=false; for(let i=0,j=r.length-1;i<r.length;j=i++) if((r[i][1]>p[1])!==(r[j][1]>p[1])&&p[0]<(r[j][0]-r[i][0])*(p[1]-r[i][1])/(r[j][1]-r[i][1])+r[i][0]) c=!c; return c; };
export const hexagons=()=>({type:'FeatureCollection',features:!land.V?[]:land.V.hexes.map(([x,y,r,q,p,n,c,w,z],j)=>{ const t=land.W&&land.W.hexes[j], o={sold:n,lots:c,lng:x,lat:y}; Object.entries({r,q,p,w,g:z,x:t&&t[val.if],t:t&&JSON.stringify(t)}).forEach(([k,v])=>{ if(v!=null&&v!==0||k==='g'&&v===0||k==='w'&&v===0) o[k]=v; }); return {type:'Feature',geometry:{type:'Polygon',coordinates:[six(x,y)]},properties:o}; })});
export const areaOf=o=>{ const at=[o.lng,o.lat], h=land.V.hoods.find(q=>q.rings.some(r=>inRing(at,r))); return {...o,at,hood:h&&h.n,ring:six(o.lng,o.lat)}; };

/* ---------- the words ---------- */
export const VSORT={value:['Highest first',(a,b)=>(b[val.m]||0)-(a[val.m]||0)],low:['Lowest first',(a,b)=>(a[val.m]||1e12)-(b[val.m]||1e12)],rise:['Biggest rise in sale price',(a,b)=>(change(b)??-1e3)-(change(a)??-1e3)],gain:['Most homes gained',(a,b)=>(b.x||0)-(b.x0||0)-(a.x||0)+(a.x0||0)],sold:['Most house sales',(a,b)=>b.sold-a.sold],name:['Name, A to Z',(a,b)=>a.n.localeCompare(b.n)]};
export function lead(){                           // the county in a sentence or two
  const {V,W}=land, c=V.county;
  const T=W&&W.county, x=T&&T[val.if];
  return val.m==='x'?(!T?'Loading…':val.if?`<div class="tally"><div><b>${about(T[0])}</b><span>homes today</span></div><div aria-hidden="true" style="padding-bottom:20px">→</div><div><b>${about(x)}</b><span>with ${val.if&(val.if-1)?'these changes':'this change'}</span></div></div><p>That’s how many homes could go on the county’s empty lots and parking lots by right. It’s a ceiling on paper, not a forecast.${val.if&2?` On top of that, about ${about(W.houses)} lots that have a house now could add homes.`:''}</p>`
      :`Under today’s zoning, about <b>${about(T[0])}</b> homes could go on the county’s empty lots and parking lots. Check a box to change the rules.`)
    :val.m==='w'?`The average resident scores <b>${V.walk.w}</b>. About <b>${Math.round(V.walk.near*100)}%</b> live within a 15-minute walk of at least 8 of 10 daily needs, and ${Math.round(V.walk.all*100)}% are that close to all 10.`
    :val.m==='g'?`On paper, today’s zoning would let about <b>${n0(Math.round(V.fit/1000)*1000)}</b> homes go on the county’s ${n0(Math.round(V.open/100)*100)} acres of empty lots and parking lots. That’s a ceiling, not a forecast.`
    :`Countywide, the median house sold for <b>$${n0(c.p)}</b> in the past year, ${moved(change(c))}. Taxed property is assessed at ${per(c.r)} per square foot of lot, ${per(c.q)} of it land.`;
}
export const sub=o=>val.m==='x'?(val.if&&o.x>o.x0?'Up from '+about(o.x0)+' today':val.if?'No change':'Today’s zoning'):val.m==='w'?(o.near!=null?Math.round(o.near*100)+'% of residents are near 8 of 10 needs':''):val.m==='g'?(o.fit?'Room for about '+n0(o.fit>=1000?Math.round(o.fit/100)*100:Math.round(o.fit/10)*10)+' homes on open land':o.open>4?n0(o.open)+' acres of open land, none zoned for homes':'Little open land'):o.p?(val.m==='p'?'':'Median house '+short(o.p)+', ')+(change(o)!=null?moved(change(o))+', ':'')+n0(o.sold)+' sales':'Too few house sales to say';
export const homes=v=>v?n0(v)+(v===1?' home':' homes'):'None';
export const mins=m=>m>=35?'Over 30 min':m<1?'Under 1 min':m+' min';
export function ruleTable(at,area){ const say=v=>area&&v>1?about(v)+' homes':homes(v); const now=at(0), rows=IFS.map(([b,n])=>[n,at(b)]).filter(q=>q[1]>now), all=at(15); return `<table style="margin-top:0"><tr><td>Today’s zoning</td><td>${say(now)}</td></tr>${rows.map(([n,v])=>`<tr><td>${n}</td><td>${say(v)}</td></tr>`).join('')}${all>Math.max(now,...rows.map(q=>q[1]))?`<tr><td><b>All four changes</b></td><td><b>${say(all)}</b></td></tr>`:''}</table>${rows.length?'':'<p class="soft">None of the four changes would add homes here.</p>'}`; }
export const RULES_NOTE='<p class="soft">The most homes the rules would allow, with the parking each case requires. A builder may do less.</p>';
export function indexes(l,m=val.m){       // the fold-out sections on a lot; the one on the map now starts open
   const w=l.walk, g=l.potential, hit=w?w.min.filter((m,i)=>i<10&&m<=15).length:0; if(!w) return '';
  return `<details ${m==='w'?'open':''}><summary>15-minute index: ${w.score} of 100</summary><p class="soft">${hit} of 10 daily needs are within a 15-minute walk.</p><table style="margin-top:0">${NEEDS.map((n,i)=>`<tr><td>${n}</td><td${w.min[i]>15?' style="color:var(--ink-soft)"':''}>${mins(w.min[i])}</td></tr>`).join('')}</table></details>
    <details ${m==='g'?'open':''}><summary>Development potential: ${g?g.score+' of 100':'not scored'}</summary>${g?`<p style="font-size:14.5px;line-height:1.45">${g.room>=500?`Zoning would allow about ${n0(g.room>=1e4?Math.round(g.room/1000)*1000:g.room)} more square feet here${FIT[g.use]?', as '+FIT[g.use]+(g.homes>1&&g.use>2&&g.use<5?' ('+n0(g.homes)+' homes)':''):''}, with its parking.`:'What’s here already uses about all the zoning allows.'}</p><table style="margin-top:0">${PARTS.map(([n,m],i)=>`<tr><td>${n}</td><td>${g.parts[i]} of ${m}</td></tr>`).join('')}</table><p class="soft">A screen, not an appraisal. It doesn’t know if a lot is for sale, who lives there or what’s in the ground.</p>`:`<p class="soft">${SKIP[l.skip]||'No score for this lot.'}</p>`}</details>
    ${l.if?`<details ${m==='x'?'open':''}><summary>What if the zoning changed?</summary>${ruleTable(b=>homesIf(l.if,b))}${RULES_NOTE}</details>`:''}`; }
export const VALUE_NOTE='<p class="soft">Assessments are the county’s own, as of January 1, and leave out public, school and church property. Sales are single-lot sales the assessor marked valid, reported to the state. A median moves with which houses happen to sell.</p>';
export const table=r=>{ const t=r.filter(q=>q[1]); return t.length?'<table>'+t.map(([k,v])=>`<tr><td>${k}</td><td>${v}</td></tr>`).join('')+'</table>':''; };
export const areaTable=a=>table([['15-minute index',a.w!=null&&a.w+' of 100'],['Homes that could fit',val.m==='x'&&n0(a.x||0)+(val.if&&a.t?', from '+n0(JSON.parse(a.t)[0])+' today':'')],['Development potential',a.g!=null&&a.g+' of 100'],['All property',a.r&&per(a.r)+' per sq ft of lot'],['Land alone',a.q&&per(a.q)+' per sq ft of lot'],['Median house sale',a.p&&'$'+n0(a.p)],['House sales since 2024',n0(a.sold)],['Lots counted',n0(a.lots)]]);
export const ramp=(area,close)=>{ const v=VAL[val.m]; return `<b>${area&&v.area||v.name}</b>${area&&v.areaUnit||v.unit}<div class="cells">${v.ramp.map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="cuts">${(area&&v.cutsArea||v.cuts).map((c,i)=>`<span>${v.cut(c,i)}</span>`).join('')}<span>0</span></div>${area&&close?'<div class="note">Zoom in to see single lots.</div>':''}`; };
export const measures=()=>['Property value','Indexes','What if'].map(g=>`<optgroup label="${g}">`+Object.entries(VAL).filter(q=>q[1].group===g).map(([k,v])=>`<option value="${k}">${v.name}</option>`).join('')+'</optgroup>').join('');

/* ---------- the color key is the filter: from the usual view a click shows only that kind, after that clicks add or remove ---------- */
export const usually=(set,usual)=>set.size===usual.length&&usual.every(k=>set.has(k));
export function choose(set,k,usual){ if(usually(set,usual)) set.clear(), set.add(k); else set.has(k)?set.delete(k):set.add(k); if(!set.size) usual.forEach(u=>set.add(u)); }
