/* Step 4. The most each lot could hold by right, from the Build page's own math (docs/lot-yield.js), parking included.
   Anything that would need a variance (a lot too small or narrow for the type) doesn't count. Then the most homes under
   each "what if", with and without parking minimums:
     house       up to four homes per lot in D-S to D-5II. D-5 and D-5II use the code's own multi-unit house types; the rest
                 keep their yards, height and open space, with one building per single-family lot size
     commercial  apartments and row houses in C-1, C-3, C-4 and C-5, inside those districts' own height and yards
     transit     D-9 apartment rules on D and C land within a 10-minute walk of a Red, Purple or Blue Line station (near.json)
   A home needs at least 900 square feet of building. On sites over two acres, half the land is held back from apartments and
   30% from houses, for streets and open space.
   node 4_capacity.js 0 2 & node 4_capacity.js 1 2      (part, number of parts)                                        */
const fs=require('fs'),R=__dirname+'/../../docs/',LOTS=process.env.LOTS||'../lots';require(R+'lot-yield.js');const LY=globalThis.LotYield,D=JSON.parse(fs.readFileSync(R+'data/dimensional.json')),M=JSON.parse(fs.readFileSync(R+'data/use_matrix.json'));
const [,,W,NW]=process.argv.map(Number),J=f=>JSON.parse(fs.readFileSync(f)),files=fs.readdirSync(LOTS+'/raw').sort(),flags=J('flags.json'),cls=J('cls.json');
const norm=v=>String(v||'').toUpperCase().replace(/\s+/g,''),bare=v=>norm(v).replace(/-/g,'');
const memo={};function byRight(raw){ if(memo[raw]) return memo[raw]; const v=norm(raw),hit=l=>(l||[]).some(d=>bare(v)===bare(d)||v.startsWith(norm(d))); return memo[raw]=Object.keys(M.special_prefixes||{}).some(p=>v.startsWith(norm(p)))?null:new Set(M.uses.filter(u=>hit(u.P)).map(u=>u.id)); }
const DX=.0009,DY=.0007,G=.002,bb=g=>{let a=1e9,b=1e9,c=-1e9,d=-1e9;(function w(q){typeof q[0]==='number'?(a=Math.min(a,q[0]),c=Math.max(c,q[0]),b=Math.min(b,q[1]),d=Math.max(d,q[1])):q.forEach(w)})(g.coordinates);return[a,b,c,d]};
function index(F){const m=new Map();F.forEach((f,i)=>{for(let x=Math.floor(f.bb[0]/G);x<=Math.floor(f.bb[2]/G);x++)for(let y=Math.floor(f.bb[1]/G);y<=Math.floor(f.bb[3]/G);y++){const k=x*100000+y;(m.get(k)||m.set(k,[]).get(k)).push(i)}});let seen=new Uint32Array(F.length),n=0;return b=>{n++;const o=[];for(let x=Math.floor(b[0]/G);x<=Math.floor(b[2]/G);x++)for(let y=Math.floor(b[1]/G);y<=Math.floor(b[3]/G);y++)for(const i of m.get(x*100000+y)||[]){if(seen[i]===n)continue;seen[i]=n;const q=F[i].bb;if(q[0]<=b[2]&&q[2]>=b[0]&&q[1]<=b[3]&&q[3]>=b[1])o.push(F[i])}return o}}
const P=[];for(const f of glob())for(const q of J(f)){const g=q.geometry;if(!g||!g.coordinates.length)continue;const p=q.properties,c=cls[p.PARCEL_C]||'';P.push({geometry:g,bb:bb(g),properties:{PARCEL_C:p.PARCEL_C,FULL_STNAME:p.FULL_STNAME,PROPERTY_SUB_CLASS_DESCRIPTION:c==='510'||c==='511'?'ONE FAMILY':c}})}
function glob(){return files.map(f=>LOTS+'/raw/'+f)}
const prep=(f)=>J(f).filter(q=>q.geometry).map(q=>{q.bb=bb(q.geometry);return q});
const near=J('near.json'),D0=JSON.parse(JSON.stringify(D));D0.parking_rules.none_under_lot_sf=1e12;D0.parking_rules.none_under_lot_except=[];
const USE=Object.fromEntries(M.uses.map(u=>[u.id,u])),HOMES=['sf_detached','duplex','triplex_fourplex','townhomes','apartments'],needs=s=>s.flags.some(f=>/need a variance|^A two-family lot in/.test(f)),ACRES2=87120;
function count(s,lot){ // homes, and floor area, on the whole site
  const k=s.parked,T=s.form.type,house=['detached','duplex','multiunit','rowhouse'].includes(s.kind);if(k.gfa<1||!k.units)return[0,0];
  if(s.kind==='rowhouse'&&k.units<2)return[0,0];
  if(house){let mult=s.splits?s.splits.n:1;const L=s.form.D.lot,am=T&&T.area_min||(L&&(s.kind==='duplex'&&L.two?L.two.area:L.sf&&L.sf.area));if(lot.area>ACRES2&&am)mult=Math.max(mult,Math.floor(.7*lot.area/am)/(s.kind==='rowhouse'?k.units:1));
    const each=s.kind==='detached'?1:Math.min(k.units,Math.floor(k.gfa/900)),h=Math.floor(each*mult);return[h,h*Math.min(s.kind==='detached'?2200:1400,k.gfa/Math.max(1,each))]}
  let h=k.units;if(T&&T.units_max&&k.units===T.units_max&&T.area_max&&lot.area>T.area_max)h=Math.min(Math.floor(k.units*lot.area/T.area_max),Math.floor(k.gfa/s.perUnitGross));
  return[lot.area>ACRES2?Math.floor(h*.5):h,k.gfa]}
const most=(lot,label,ctx,dim,ids,opts)=>ids.reduce((b,id)=>{const s=LY.study(lot,label,ctx,dim,USE[id],opts);return s.ok&&!needs(s)&&!(s.tod.specific&&s.tod.specific.barred)?Math.max(b,count(s,lot)[0]):b},0);
function four(lot,label,ctx,dim,opts){ // up to four homes on a lot whose district only takes houses
  const s=LY.study(lot,label,ctx,dim,USE.sf_detached,opts);if(!s.ok||s.parked.gfa<1)return 0;let n=s.splits?s.splits.n:1;const am=s.form.D.lot.sf.area;if(lot.area>ACRES2)n=Math.max(n,Math.floor(.7*lot.area/am));return n*Math.min(4,Math.floor(s.parked.gfa/900))}
const Z=prep('zoning.json'),S=prep('streets.json'),nP=index(P),nZ=index(Z),nS=index(S);
const inR=(p,r)=>{let c=false;for(let i=0,j=r.length-1;i<r.length;j=i++)if((r[i][1]>p[1])!==(r[j][1]>p[1])&&p[0]<(r[j][0]-r[i][0])*(p[1]-r[i][1])/(r[j][1]-r[i][1])+r[i][0])c=!c;return c},polys=g=>g.type==='Polygon'?[g.coordinates]:g.coordinates;
const out=fs.createWriteStream('cap_'+W+'.txt');let done=0,t0=Date.now(),err=0;
for(let i=W;i<P.length;i+=NW){const p=P[i];let res=[i];try{
  const b=p.bb,env=[b[0]-DX,b[1]-DY,b[2]+DX,b[3]+DY],zs=nZ(env),r0=polys(p.geometry)[0][0],c=[(b[0]+b[2])/2,(b[1]+b[3])/2];let at=c;if(!inR(at,r0)){let x=0,y=0;const a=r0;let best=0;const Y=c[1],xs=[];for(let k=0,j=a.length-1;k<a.length;j=k++)if((a[k][1]>Y)!==(a[j][1]>Y))xs.push((a[j][0]-a[k][0])*(Y-a[k][1])/(a[j][1]-a[k][1])+a[k][0]);xs.sort((u,v)=>u-v);for(let k=0;k+1<xs.length;k+=2)if(xs[k+1]-xs[k]>best){best=xs[k+1]-xs[k];at=[(xs[k]+xs[k+1])/2,Y]}}
  const z=zs.find(f=>polys(f.geometry).some(q=>inR(at,q[0])&&!q.slice(1).some(h=>inR(at,h))));const raw=z&&z.properties.LABEL;if(!raw){out.write(i+'\t\n');continue}
  const ok=byRight(raw);if(!ok||!LY.resolveDistrict(raw,D)){out.write(i+'\t'+raw+'\n');continue}
  const lot=LY.analyzeLot({parcel:p,neighbors:nP(env),zoning:zs,streets:nS(env),buildings:[],addressStreet:p.properties.FULL_STNAME||''});if(!lot){out.write(i+'\t'+raw+'\n');continue}
  const f=flags[i],m=LY.menu(lot,raw,f[0]?'compact':'metro',D,M.uses,u=>ok.has(u.id),{tod:{inOverlay:!!f[1],historic:!!f[2]}});let best=null;
  const ctx=f[0]?'compact':'metro',opts={tod:{inOverlay:!!f[1],historic:!!f[2]}},dk=LY.resolveDistrict(raw,D),can=HOMES.filter(id=>ok.has(id));
  for(const {use,s} of m){if(needs(s))continue;const k=s.parked,rooms=s.unitWord==='rooms';if(k.gfa<1||k.units===0)continue;const housing=HOMES.includes(use.id),[h,q]=housing?count(s,lot):[rooms?null:k.units,k.gfa];if(housing&&!h)continue;
    if(!best||q>best.sf*1.02)best={id:use.id,sf:q,homes:rooms?null:h,fl:s.floors.n}}
  const w=[most(lot,raw,ctx,D,can,opts),most(lot,raw,ctx,D0,can,opts),'','','','','',''];
  if(['D-5','D-5II'].includes(dk)){w[2]=most(lot,raw,ctx,D,['triplex_fourplex'],opts);w[3]=most(lot,raw,ctx,D0,['triplex_fourplex'],opts)}
  else if(['D-S','D-1','D-2','D-3','D-4'].includes(dk))w[2]=w[3]=four(lot,raw,ctx,D,opts);
  if(['C-1','C-3','C-4','C-5'].includes(dk)){w[4]=most(lot,raw,ctx,D,['townhomes','apartments'],opts);w[5]=most(lot,raw,ctx,D0,['townhomes','apartments'],opts)}
  if(near[i]&&/^(D-|C-[1345])/.test(dk)&&!['D-10','D-11','D-A'].includes(dk)){w[6]=most(lot,'D-9',ctx,D,['apartments'],opts);w[7]=most(lot,'D-9',ctx,D0,['apartments'],opts)}
  out.write([i,raw,Math.round(lot.area),best?best.id:'',best?Math.round(best.sf):0,best&&best.homes!=null?best.homes:'',best?best.fl:'',w.join(',')].join('\t')+'\n');
}catch(e){err++;if(err<4)console.log(e.message);out.write(i+'\tERR\n')}
 if(++done%20000===0)console.log(W,done,((Date.now()-t0)/1000|0)+'s','err',err)}
out.end();console.log('end',W,done,err,(Date.now()-t0)/1000|0);
