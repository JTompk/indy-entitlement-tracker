/* Step 4. The most each lot could hold by right, from the Build page's own math (docs/lot-yield.js), parking included.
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
const Z=prep('zoning.json'),S=prep('streets.json'),nP=index(P),nZ=index(Z),nS=index(S);
const inR=(p,r)=>{let c=false;for(let i=0,j=r.length-1;i<r.length;j=i++)if((r[i][1]>p[1])!==(r[j][1]>p[1])&&p[0]<(r[j][0]-r[i][0])*(p[1]-r[i][1])/(r[j][1]-r[i][1])+r[i][0])c=!c;return c},polys=g=>g.type==='Polygon'?[g.coordinates]:g.coordinates;
const out=fs.createWriteStream('cap_'+W+'.txt');let done=0,t0=Date.now(),err=0;
for(let i=W;i<P.length;i+=NW){const p=P[i];let res=[i];try{
  const b=p.bb,env=[b[0]-DX,b[1]-DY,b[2]+DX,b[3]+DY],zs=nZ(env),r0=polys(p.geometry)[0][0],c=[(b[0]+b[2])/2,(b[1]+b[3])/2];let at=c;if(!inR(at,r0)){let x=0,y=0;const a=r0;let best=0;const Y=c[1],xs=[];for(let k=0,j=a.length-1;k<a.length;j=k++)if((a[k][1]>Y)!==(a[j][1]>Y))xs.push((a[j][0]-a[k][0])*(Y-a[k][1])/(a[j][1]-a[k][1])+a[k][0]);xs.sort((u,v)=>u-v);for(let k=0;k+1<xs.length;k+=2)if(xs[k+1]-xs[k]>best){best=xs[k+1]-xs[k];at=[(xs[k]+xs[k+1])/2,Y]}}
  const z=zs.find(f=>polys(f.geometry).some(q=>inR(at,q[0])&&!q.slice(1).some(h=>inR(at,h))));const raw=z&&z.properties.LABEL;if(!raw){out.write(i+'\t\n');continue}
  const ok=byRight(raw);if(!ok||!LY.resolveDistrict(raw,D)){out.write(i+'\t'+raw+'\n');continue}
  const lot=LY.analyzeLot({parcel:p,neighbors:nP(env),zoning:zs,streets:nS(env),buildings:[],addressStreet:p.properties.FULL_STNAME||''});if(!lot){out.write(i+'\t'+raw+'\n');continue}
  const f=flags[i],m=LY.menu(lot,raw,f[0]?'compact':'metro',D,M.uses,u=>ok.has(u.id),{tod:{inOverlay:!!f[1],historic:!!f[2]}});let best=null;
  for(const {use,s} of m){const k=s.parked;if(k.gfa<1||k.units===0)continue;const house=['detached','duplex','multiunit','rowhouse'].includes(s.kind),T=s.form.type;let mult=1,homes=k.units,sf=k.gfa;
    if(house){if(s.splits)mult=s.splits.n;const L=s.form.D.lot,am=T&&T.area_min||(L&&(s.kind==='duplex'&&L.two?L.two.area:L.sf&&L.sf.area));if(lot.area>87120&&am)mult=Math.max(mult,Math.floor(.7*lot.area/am)/(s.kind==='rowhouse'?k.units:1));homes=Math.floor(k.units*mult);sf=homes*Math.min(s.kind==='detached'?2200:1400,k.gfa/k.units)}
    else if(T&&T.units_max&&k.units===T.units_max&&T.area_max&&lot.area>T.area_max)homes=Math.min(Math.floor(k.units*lot.area/T.area_max),Math.floor(k.gfa/s.perUnitGross));
    if(!best||sf>best.sf*1.02)best={id:use.id,sf,homes:s.unitWord==='rooms'?null:homes,fl:s.floors.n}}
  out.write([i,raw,Math.round(lot.area),best?best.id:'',best?Math.round(best.sf):0,best&&best.homes!=null?best.homes:'',best?best.fl:''].join('\t')+'\n');
}catch(e){err++;if(err<4)console.log(e.message);out.write(i+'\tERR\n')}
 if(++done%20000===0)console.log(W,done,((Date.now()-t0)/1000|0)+'s','err',err)}
out.end();console.log('end',W,done,err,(Date.now()-t0)/1000|0);
