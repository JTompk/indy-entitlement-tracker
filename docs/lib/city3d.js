/* Indy in 3D: draws measured buildings and trees over the MapLibre map.
   Shapes and heights come from data/indy3d.pmtiles and, for the big downtown
   buildings, data/towers.json (both built by scraper/city3d/).                    */
import {PMTiles, VectorTile, Pbf, earcut} from './map3d-deps.js';

const EXT = 8192, X0 = 8520, Y0 = 12410, Z = 15, N = 2**Z, EARTH = 40075016.686;
export const tileGroup = (x,y) => (x-X0)*400+(y-Y0)+1;
const SUN = (v=>{const l=Math.hypot(...v);return v.map(c=>c/l)})([-.52,-.5,.78]);

const WALL = [205,207,208], ROOF = [229,231,231];

/* ---------- geometry ---------- */
class Mesh {
  constructor(){ this.f=[]; this.u=[]; this.i=[]; this.n=0; this.mat=0; this.k=0; }     // k: the building's place in this square's list of colors
  // position, uv, wall size, normal, color, material, building id
  v(x,y,z,u,v,L,H,nx,ny,nz,c,mat,id){
    this.f.push(x,y,z,u,v,L,H); this.u.push(nx*127,ny*127,nz*127,mat, c[0],c[1],c[2],this.k&255, id&255,(id>>8)&255,(id>>16)&255,this.k>>8); return this.n++;
  }
  tri(a,b,c){ this.i.push(a,b,c); }
  buffers(){
    const S=40, buf=new ArrayBuffer(this.n*S), f=new Float32Array(buf), b=new Uint8Array(buf);
    for(let k=0;k<this.n;k++){
      for(let j=0;j<7;j++) f[k*10+j]=this.f[k*7+j];
      for(let j=0;j<12;j++) b[k*S+28+j]=this.u[k*12+j]&255;
    }
    return {buf, idx:new Uint32Array(this.i)};
  }
}
const area2 = r => { let a=0; for(let i=0,j=r.length-1;i<r.length;j=i++) a+=r[j][0]*r[i][1]-r[i][0]*r[j][1]; return a; };

function face(m,pts,c,id){                      // one flat, convex or triangulated-as-a-fan face
  const [a,b,d]=pts, u=[b[0]-a[0],b[1]-a[1],b[2]-a[2]], v=[d[0]-a[0],d[1]-a[1],d[2]-a[2]];
  const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...n)||1, s=m.n;
  pts.forEach(p=>m.v(p[0],p[1],p[2],0,0,1,1,n[0]/l,n[1]/l,n[2]/l,c,m.mat,id)); for(let k=1;k+1<pts.length;k++) m.tri(s,s+k,s+k+1);
}
// a block: outline, bottom, and a top that is level, tilted (z per corner) or drawn in to a smaller ring (t)
function block(m,rings,b,h,id,z,t){
  rings.forEach(r=>{ for(let j=0;j<r.length;j++){ const p=r[j], k=(j+1)%r.length, q=r[k];
    if(Math.hypot(q[0]-p[0],q[1]-p[1])<.03) continue;
    if(t) face(m,[[...p,b],[...q,b],[...t[k],h],[...t[j],h]],WALL,id);
    else face(m,[[...p,b],[...q,b],[...q,z?z[k]:h],[...p,z?z[j]:h]],WALL,id); } });
  const top=t?[t]:rings, pts=[], holes=[]; top.forEach((r,k)=>{ if(k) holes.push(pts.length/2); r.forEach(p=>pts.push(p[0],p[1])); });
  let n=[0,0,1]; if(z){ const [a,q,d]=rings[0], u=[q[0]-a[0],q[1]-a[1],z[1]-z[0]], v=[d[0]-a[0],d[1]-a[1],z[2]-z[0]], c=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...c)||1; n=c.map(x=>x/l); }
  const s=m.n, f=earcut(pts,holes); for(let k=0;k<pts.length;k+=2) m.v(pts[k],pts[k+1],z?z[k/2]:h,0,0,1,1,n[0],n[1],n[2],ROOF,m.mat,id);
  for(let k=0;k<f.length;k+=3) m.tri(s+f[k],s+f[k+1],s+f[k+2]);
}
/* two landmarks no outline can describe, turned like a lathe: [radius, height] from the ground up */
const LANDMARKS = [
  {id:16777001, name:'Soldiers and Sailors Monument', lat:39.768527, lng:-86.158047, h:86.7, A:1250, sides:12,
    line:[[21,0],[21,1.1],[17,1.1],[17,2.6],[12.5,2.6],[12.5,5],[8,5],[7.4,9],[5.6,10.5],[4.9,15],[3.7,17],[3,61],[4.6,63],[4.6,66],[2.7,67],[2.5,72.5],[1.7,74],[1.1,76.5],[1.25,81],[.7,84],[0,86.7]]},
  {id:16777002, name:'Indiana Statehouse', lat:39.768622, lng:-86.162630, h:71.5, A:9000, sides:28,
    line:[[13.2,28],[13.2,37],[12.2,37],[12.2,53],[13.8,54],[13.8,57],[12.4,57],[12.1,59.5],[10.9,62.5],[8.7,65.2],[5.6,67.2],[2.9,68],[2.4,68],[2.4,70.6],[1.2,71.5],[0,74]]},
];
function lathe(m,x,y,line,sides,id){
  for(let k=0;k+1<line.length;k++){ const [r0,z0]=line[k],[r1,z1]=line[k+1], dz=z1-z0, dr=r0-r1, l=Math.hypot(dz,dr)||1;
    for(let j=0;j<sides;j++){ const q=[j,j+1].map(a=>[Math.cos(a/sides*2*Math.PI),Math.sin(a/sides*2*Math.PI)]), at=(r,z)=>q.map(([C,S])=>m.v(x+C*r,y+S*r,z,0,0,1,1,C*dz/l,S*dz/l,dr/l,WALL,0,id));
      const [a,b]=at(r0,z0),[d,e]=at(r1,z1); m.tri(a,b,e); m.tri(a,e,d); } }
}

/* a proposed building: plain walls that know their own size, so the shader can draw floors and edges */
function massing(m,rings,b,h,c,id,mat=127){            // mat 126: glass, with edges but no floors
  rings.forEach(r=>{ for(let j=0;j<r.length;j++){ const p=r[j], q=r[(j+1)%r.length], L=Math.hypot(q[0]-p[0],q[1]-p[1]), H=h-b; if(L<.05) continue;
    const nx=(q[1]-p[1])/L, ny=-(q[0]-p[0])/L, s=m.n; [[p,0],[q,L]].forEach(([k,u])=>[[b,0],[h,H]].forEach(([z,v])=>m.v(k[0],k[1],z,u,v,L,H,nx,ny,0,c,mat,id))); m.tri(s,s+2,s+3); m.tri(s,s+3,s+1); } });
  const pts=[], holes=[]; rings.forEach((r,k)=>{ if(k) holes.push(pts.length/2); r.forEach(p=>pts.push(p[0],p[1])); });
  const s=m.n, f=earcut(pts,holes); for(let k=0;k<pts.length;k+=2) m.v(pts[k],pts[k+1],h,9,9,99,99,0,0,1,c,mat,id); for(let k=0;k<f.length;k+=3) m.tri(s+f[k],s+f[k+1],s+f[k+2]);
}
/* a rapid bus station, sized like IndyGo's: a 75-foot platform 14 inches high, ramps, a canopy, shelters and a sign */
const PAVE=[232,230,224], WOOD=[176,116,66], LANE=[178,74,66], DARK=[96,98,102];
function station(m,x,y,[,,len,wid,ang,kind],colors,id){
  const a=ang*Math.PI/180, C=Math.cos(a), S=Math.sin(a), at=(u,v,z)=>[x+u*C-v*S,y+u*S+v*C,z], half=len/2, w=wid/2;
  const quad=(p,c)=>face(m,p.map(q=>at(...q)),c,id);
  const box=(u0,u1,v0,v1,z0,z1,c)=>{ quad([[u0,v0,z1],[u1,v0,z1],[u1,v1,z1],[u0,v1,z1]],c); quad([[u0,v0,z0],[u1,v0,z0],[u1,v0,z1],[u0,v0,z1]],c); quad([[u1,v1,z0],[u0,v1,z0],[u0,v1,z1],[u1,v1,z1]],c); quad([[u1,v0,z0],[u1,v1,z0],[u1,v1,z1],[u1,v0,z1]],c); quad([[u0,v1,z0],[u0,v0,z0],[u0,v0,z1],[u0,v1,z1]],c); };
  if(kind==='mark') return;
  if(kind==='center') [-1,1].forEach(k=>{ const v0=k*(w+.15), v1=k*(w+3.6); quad([[-half-14,Math.min(v0,v1),.16],[half+14,Math.min(v0,v1),.16],[half+14,Math.max(v0,v1),.16],[-half-14,Math.max(v0,v1),.16]],LANE); });
  box(-half,half,-w,w,0,.5,PAVE);
  [-1,1].forEach(k=>{ const e=k*half, f=k*(half+7), v=w*.62; quad(k>0?[[e,-v,.5],[f,-v,.17],[f,v,.17],[e,v,.5]]:[[f,-v,.17],[e,-v,.5],[e,v,.5],[f,v,.17]],PAVE); });
  const roof=half*.86, n=colors.length;
  [-.62,-.2,.2,.62].forEach(t=>box(t*half-.18,t*half+.18,-.18,.18,.5,3.5,DARK));
  colors.forEach((c,k)=>{ const u0=-roof+2*roof*k/n, u1=-roof+2*roof*(k+1)/n, v=w+.35;      // canopy, dipped along the middle to shed rain
    quad([[u0,-v,3.95],[u1,-v,3.95],[u1,0,3.55],[u0,0,3.55]],c); quad([[u0,0,3.55],[u1,0,3.55],[u1,v,3.95],[u0,v,3.95]],c);
    quad([[u0,-v,3.7],[u1,-v,3.7],[u1,-v,3.95],[u0,-v,3.95]],c); quad([[u1,v,3.7],[u0,v,3.7],[u0,v,3.95],[u1,v,3.95]],c); });
  box(-half*.8,-half*.8+2.6,-w*.55,w*.55,.5,3.1,WOOD); if(len>18) box(half*.8-2.6,half*.8,-w*.55,w*.55,.5,3.1,WOOD);
  box(half-.7,half-.35,-.75,.75,.5,5.4,colors[0]);
}

// a point well inside an outline: the middle, or for an L or a U, the middle of the widest part of a cut across it
function heart(r){
  let a=0,x=0,y=0; for(let i=0,j=r.length-1;i<r.length;j=i++){ const c=r[j][0]*r[i][1]-r[i][0]*r[j][1]; a+=c; x+=(r[j][0]+r[i][0])*c; y+=(r[j][1]+r[i][1])*c; } if(!a) return r[0]; x/=3*a; y/=3*a;
  const xs=[]; for(let i=0,j=r.length-1;i<r.length;j=i++) if((r[i][1]>y)!==(r[j][1]>y)) xs.push((r[j][0]-r[i][0])*(y-r[i][1])/(r[j][1]-r[i][1])+r[i][0]); xs.sort((p,q)=>p-q);
  let best=[-1,x]; for(let k=0;k+1<xs.length;k+=2){ if(x>xs[k]&&x<xs[k+1]) return [x,y]; if(xs[k+1]-xs[k]>best[0]) best=[xs[k+1]-xs[k],(xs[k]+xs[k+1])/2]; } return [best[1],y];
}
export function buildTile(vt, meters, tx, ty, towers=[], {clear=new Set(),tint=new Map()}={}){
  const m=new Mesh(), info=new Map(), layer=vt.layers.b, s=meters/EXT, skip=new Set(towers.map(t=>t.id));
  const local=([lng,lat])=>[((lng+180)/360*N-tx)*meters, -((1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*N-ty)*meters];
  const here=([x,y])=>x>=0&&x<meters&&y<=0&&y>-meters;
  if(layer) for(let k=0;k<layer.length;k++){
    const f=layer.feature(k), p=f.properties, id=p.n; if(skip.has(id)||clear.has(id)) continue; m.mat=tint.get(id)||0;
    const rings=f.loadGeometry().map(r=>r.slice(0,-1).map(q=>[q.x*s,-q.y*s])).filter(r=>r.length>2); if(!rings.length) continue;
    rings.forEach((r,j)=>{ if((area2(r)>0)!==(j===0)) r.reverse(); });
    const h=p.m?(p.e+p.h)/20:p.h/10, o=info.get(id)||{h:0,A:p.A,g:p.g,big:0,k:info.size+1}, a=Math.abs(area2(rings[0]));
    if(a>o.big){ o.big=a; o.at=heart(rings[0]); } o.h=Math.max(o.h,p.h/10); info.set(id,o); m.k=o.k; block(m,rings,p.b?p.b/10-.4:0,h,id);
  }
  // the big downtown buildings, modelled one by one (data/towers.json)
  for(const t of towers){ const at=local(t.parts[0].r[0]); if(!here(at)||clear.has(t.id)) continue; m.mat=tint.get(t.id)||0;
    let A=0, hh=0, big=0, mid=at; m.k=info.size+1; t.parts.forEach(p=>{ let r=p.r.map(local), z=p.z, top=p.t&&p.t.map(local); if(area2(r)<0){ r=r.reverse(); z=z&&[...z].reverse(); top=top&&top.reverse(); }
      const holes=(p.holes||[]).map(q=>{ q=q.map(local); return area2(q)>0?q.reverse():q; });
      block(m,[r,...holes],p.b,p.h,t.id,z,top); const a=Math.abs(area2(r)); if(!p.b&&a>big){ big=a; mid=heart(r); } if(!p.b) A=Math.max(A,Math.abs(area2(r))/2-holes.reduce((v,q)=>v+Math.abs(area2(q))/2,0)); hh=Math.max(hh,p.h); });
    info.set(t.id,{h:t.tall||hh,A,k:m.k,at:mid,name:t.name,pub:t.pub,fresh:t.new}); }
  m.mat=m.k=0; LANDMARKS.forEach(k=>{ const q=local([k.lng,k.lat]); if(here(q)){ lathe(m,q[0],q[1],k.line,k.sides,k.id); info.set(k.id,{h:k.h,A:k.A,name:k.name,pub:1,at:q}); } });
  const tl=vt.layers.t, tr=[]; let seed=1;
  if(tl) for(let k=0;k<tl.length;k++){ const f=tl.feature(k), h=f.properties.h; f.loadGeometry().forEach(q=>q.forEach(p=>tr.push(p.x*s,-p.y*s,h,(seed=(seed*16807)%2147483647)/2147483647))); }
  // shuffled, so that drawing only the first part of the list thins a far-off wood evenly
  for(let k=tr.length/4-1;k>0;k--){ const j=((seed=(seed*16807)%2147483647)%(k+1)); for(let q=0;q<4;q++){ const v=tr[k*4+q]; tr[k*4+q]=tr[j*4+q]; tr[j*4+q]=v; } }
  let top=6; info.forEach(o=>{ if(o.h>top) top=o.h; }); const box=[0,-meters,meters,0]; for(let k=0;k<m.f.length;k+=7){ const x=m.f[k], y=m.f[k+1]; if(x<box[0]) box[0]=x; if(x>box[2]) box[2]=x; if(y<box[1]) box[1]=y; if(y>box[3]) box[3]=y; }   // big buildings reach past their square
  return {...m.buffers(), trees:new Float32Array(tr), info, box, top:Math.max(top,tr.length?30:0)};
}

/* a lumpy crown on a trunk, one unit tall and one unit in radius */
function treeMesh(detail){
  if(detail<0){ const v=[[1,0,0],[0,1,0],[-1,0,0],[0,-1,0],[0,0,1],[0,0,-1]], pos=[]; v.forEach(([x,y,z])=>pos.push(x*.95,y*.95,.58+z*.42,x,y,z,1)); return {pos:new Float32Array(pos),idx:new Uint16Array([0,1,4,1,2,4,2,3,4,3,0,4,1,0,5,2,1,5,3,2,5,0,3,5])}; }
  const t=(1+Math.sqrt(5))/2; let v=[[-1,t,0],[1,t,0],[-1,-t,0],[1,-t,0],[0,-1,t],[0,1,t],[0,-1,-t],[0,1,-t],[t,0,-1],[t,0,1],[-t,0,-1],[-t,0,1]].map(p=>{const l=Math.hypot(...p);return p.map(c=>c/l)});
  let f=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]];
  for(let d=0;d<detail;d++){ const mid={}, g=(a,b)=>{const k=a<b?a+'_'+b:b+'_'+a; if(!(k in mid)){const p=v[a].map((c,i)=>c+v[b][i]),l=Math.hypot(...p);mid[k]=v.push(p.map(c=>c/l))-1;} return mid[k];};
    f=f.flatMap(([a,b,c])=>{const x=g(a,b),y=g(b,c),z=g(c,a);return[[a,x,z],[b,y,x],[c,z,y],[x,y,z]]}); }
  const pos=[], idx=[], lobes=detail?[[0,.12,.70,.74,.29],[-.42,-.30,.52,.60,.25],[.46,-.18,.48,.58,.25]]:[[0,0,.60,.92,.37]];
  lobes.forEach(([a,b,h,r,t])=>{ const s=pos.length/7; v.forEach(([x,y,z],i)=>{ const w=1+.15*Math.sin(x*5.1+i)*Math.cos(y*4.3-z*3.7+i*.7); pos.push(a+x*w*r,b+y*w*r,h+z*w*t, x,y,z, 1); }); f.forEach(q=>idx.push(q[0]+s,q[1]+s,q[2]+s)); });
  for(let k=0;k<4;k++){ const a=k*Math.PI/2, b=a+Math.PI/2, s=pos.length/7; [[a,0],[b,0],[b,.4],[a,.4]].forEach(([q,z])=>pos.push(Math.cos(q)*.075,Math.sin(q)*.075,z,Math.cos(q),Math.sin(q),0,0)); idx.push(s,s+1,s+2,s,s+2,s+3); }
  return {pos:new Float32Array(pos), idx:new Uint16Array(idx)};
}

/* ---------- shaders ---------- */
const BV=`#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec4 q; layout(location=2) in vec4 n; layout(location=3) in vec4 c; layout(location=4) in vec4 id;
uniform mat4 u_m; uniform vec3 u_sun; uniform float u_shadow, u_grow, u_dyed; uniform highp sampler2D u_val; uniform vec4 u_tint[48]; flat out vec4 v_val; uniform vec3 u_gone[8]; uniform int u_goners;
flat out float v_band; out vec4 v_q; out vec3 v_n; out vec3 v_c; flat out float v_mat; flat out vec3 v_id; out float v_z;
void main(){ vec3 w=p; w.z*=u_grow; if(u_shadow>.5) w=vec3(w.xy-u_sun.xy/u_sun.z*w.z,.12);
  v_q=q; v_n=n.xyz; v_c=c.rgb; v_mat=floor(n.w*127.+.5); v_band=v_mat>125.?1.:0.; int k=int(v_mat); if(k>0&&k<48){ v_c=mix(v_c,u_tint[k].rgb,u_tint[k].a); v_band=u_tint[k].a>0.?1.:0.; } v_id=id.rgb; v_z=p.z; int d=int(c.a*255.+.5)+256*int(id.a*255.+.5); v_val=u_dyed>.5&&d>0?texelFetch(u_val,ivec2(d&255,d>>8),0):vec4(0.); gl_Position=u_m*vec4(w,1.);
  for(int g=0;g<u_goners;g++) if(distance(id.rgb,u_gone[g])<.001) gl_Position=vec4(2.,2.,2.,1.); }`;
const BF=`#version 300 es
precision highp float;
flat in float v_band; in vec4 v_q; in vec3 v_n; in vec3 v_c; flat in float v_mat; flat in vec3 v_id; in float v_z; flat in vec4 v_val;
uniform vec3 u_sun, u_sel; uniform float u_mode, u_alpha; out vec4 o;
void main(){
  if(u_mode>2.5){ o=vec4(1.); return; }
  if(u_mode>1.5){ o=vec4(v_id,1.); return; }
  if(u_mode>.5){ o=vec4(.10,.12,.18,.20); return; }
  vec3 n=normalize(v_n); float d=max(dot(n,u_sun),0.), wall=1.-smoothstep(.1,.5,n.z);
  float slope=(1.-smoothstep(.80,.985,n.z))*(1.-wall);      // tilted roofs, a step darker than level ones
  vec3 base=v_c; if(v_mat<48.&&v_band<.5) base=mix(base,v_val.rgb*(.86+.14*n.z),step(.5,v_val.a));
  vec3 c=base*(.53+.05*n.x+.62*d)*(1.-.12*slope)*mix(1.,mix(.86,1.,smoothstep(0.,6.,v_z)),wall);
  if(v_band>.5){                                               // floors, and the edges of a sketched form
    float f=v_z/3.6, w=fwidth(f); if(v_mat>126.||v_mat<125.) c*=1.-.20*wall*(1.-smoothstep(.10,.10+w*1.5,abs(fract(f)-.5)*2.-.0))*clamp(1.6-w*3.,0.,1.);
    if(v_mat>125.){ vec2 e=min(v_q.xy,v_q.zw-v_q.xy); float g=fwidth(v_q.x)+fwidth(v_q.y); c*=1.-.45*(1.-smoothstep(.0,max(.35,g*1.3),min(e.x,e.y))); } }
  if(distance(v_id,u_sel)<.001) c=mix(c,vec3(.98,.85,.5),v_band>.5?.3:.55);
  o=vec4(c,u_alpha); }`;
const TV=`#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in float leaf; layout(location=3) in vec4 t;
uniform mat4 u_m; uniform vec3 u_sun; uniform float u_shadow,u_grow; out vec3 v_n; out vec3 v_c;
void main(){ float h=t.z*u_grow, r=clamp(.24*t.z+.9,1.4,7.5)*(.88+.24*fract(t.w*7.3)), a=t.w*6.283; mat2 R=mat2(cos(a),sin(a),-sin(a),cos(a));
  vec3 w=vec3(R*p.xy*r,p.z*h); w.xy+=t.xy; if(u_shadow>.5) w=vec3(w.xy-u_sun.xy/u_sun.z*w.z,.12);
  v_n=normalize(vec3(R*n.xy,n.z*r/(h*.38))); float k=fract(t.w*13.7);
  vec3 g=k<.35?vec3(.41,.53,.29):k<.7?vec3(.48,.59,.34):k<.9?vec3(.36,.49,.29):vec3(.56,.62,.37); v_c=mix(vec3(.38,.31,.25),g*(.78+.3*p.z),leaf); gl_Position=u_m*vec4(w,1.); }`;
const TF=`#version 300 es
precision highp float; in vec3 v_n; in vec3 v_c; uniform vec3 u_sun; uniform float u_mode; out vec4 o;
void main(){ if(u_mode>2.5){ o=vec4(1.); return; } if(u_mode>1.5) discard; if(u_mode>.5){ o=vec4(.10,.12,.18,.20); return; } vec3 n=normalize(v_n); float d=dot(n,u_sun)*.5+.5; o=vec4(v_c*(.52+.72*d*d),1.); }`;

const GV=`#version 300 es
layout(location=0) in vec2 p; uniform mat4 u_m; uniform float u_size; out vec2 v_p; void main(){ v_p=p; gl_Position=u_m*vec4(p.x*u_size,(p.y-1.)*u_size,.12,1.); }`;
const GF=`#version 300 es
precision highp float; in vec2 v_p; uniform sampler2D u_tex; uniform float u_a; out vec4 o; void main(){ o=vec4(.10,.12,.18,.22*u_a*texture(u_tex,v_p).r); }`;

function program(gl,v,f){
  const p=gl.createProgram(); for(const [t,s] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){ const h=gl.createShader(t); gl.shaderSource(h,s); gl.compileShader(h); if(!gl.getShaderParameter(h,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(h)); gl.attachShader(p,h); }
  gl.linkProgram(p); if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u={}; for(let i=0,k=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i<k;i++){ const n=gl.getActiveUniform(p,i).name; u[n]=gl.getUniformLocation(p,n); } return {p,u};
}
function mul(a,b){ const o=new Float64Array(16); for(let c=0;c<4;c++) for(let r=0;r<4;r++){ let s=0; for(let k=0;k<4;k++) s+=a[k*4+r]*b[c*4+k]; o[c*4+r]=s; } return o; }

/* ---------- the map layer ---------- */
export class CityLayer {
  constructor(url,{max=22,spare=8,shade=1536,onGroup=()=>{},onBusy=()=>{}}={}){ Object.assign(this,{id:'city',type:'custom',renderingMode:'3d',max,spare,shade,onGroup,onBusy}); this.url=url; this.src=new PMTiles(url); this.towers=fetch(url.replace(/[^/]+$/,'towers.json')).then(r=>r.json()).catch(()=>[]); this.tiles=new Map(); this.sel=[0,0,0]; this.busy=0; this.trees=true; this.solids={}; this.tint=new Float32Array(48*4); this.marks={}; this.gone=new Float32Array(24); this.goners=0; this.ready=Promise.resolve(); }
  onAdd(map,gl){
    this.map=map; this.gl=gl; this.B=program(gl,BV,BF); this.T=program(gl,TV,TF); this.G=program(gl,GV,GF);
    this.quad=gl.createVertexArray(); gl.bindVertexArray(this.quad); gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,1,0,0,1,1,1]),gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0); gl.bindVertexArray(null);
    Object.entries(this.solids).forEach(([k,o])=>this.send(o));
    this.tm=[1,0,-1].map(d=>{ const t=treeMesh(d), vb=gl.createBuffer(), ib=gl.createBuffer(); gl.bindVertexArray(null); gl.bindBuffer(gl.ARRAY_BUFFER,vb); gl.bufferData(gl.ARRAY_BUFFER,t.pos,gl.STATIC_DRAW); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,t.idx,gl.STATIC_DRAW); return {vb,ib,n:t.idx.length}; });
    this.move=()=>{ this.seen=performance.now(); this.update(); }; this.along=()=>{ if(performance.now()-(this.seen||0)>200) this.move(); }; map.on('moveend',this.move); map.on('move',this.along); this.update();
  }
  onRemove(){ this.map.off('moveend',this.move); this.map.off('move',this.along); }
  wanted(){                                       // the nearest detail tiles to what you're looking at
    const m=this.map; if(this.sleep||m.getZoom()<14.6) return [];
    const c=m.getCenter(), z=m.getZoom(), px=(c.lng+180)/360*N, py=(1-Math.asinh(Math.tan(c.lat*Math.PI/180))/Math.PI)/2*N;
    const b=m.getBearing()*Math.PI/180, t=m.getPitch()/60, reach=Math.min(3.2,1.5*2**(15.6-z)+.35), cx=px+Math.sin(b)*t*reach*.45, cy=py-Math.cos(b)*t*reach*.45, out=[];
    for(let x=Math.floor(cx-reach);x<=cx+reach;x++) for(let y=Math.floor(cy-reach);y<=cy+reach;y++){ const d=Math.hypot(Math.max(x-cx,cx-x-1,0),Math.max(y-cy,cy-y-1,0)); if(d<=reach*.9) out.push([d,x,y]); }
    return out.sort((a,b)=>a[0]-b[0]).slice(0,this.max);
  }
  update(){
    this.map.triggerRepaint();
    const w=this.wanted(), keep=new Set(w.map(q=>q[1]+'/'+q[2])), now=performance.now(), far=this.map.getZoom()<14;
    // what you just left stays for a while, so panning back or nudging the zoom doesn't rebuild it
    const spare=[]; for(const [k,t] of this.tiles){ if(keep.has(k)) t.used=now; else if(far||!t.vao) this.drop(k,t); else spare.push([k,t]); }
    spare.sort((a,b)=>b[1].used-a[1].used).slice(this.spare).forEach(([k,t])=>this.drop(k,t));
    w.forEach(([d,x,y])=>{ const k=x+'/'+y; if(!this.tiles.has(k)) this.load(k,x,y); });
  }
  drop(k,t){ const gl=this.gl; this.tiles.delete(k); if(t.shade) gl.deleteTexture(t.shade); if(t.vt) gl.deleteTexture(t.vt); if(t.vao){ [t.vb,t.ib,t.xb].forEach(b=>b&&gl.deleteBuffer(b)); gl.deleteVertexArray(t.vao); (t.tv||[]).forEach(v=>gl.deleteVertexArray(v)); this.onGroup(t.g,false); } }
  async load(k,x,y){
    const t={x,y,g:tileGroup(x,y)}; this.tiles.set(k,t); this.onBusy(++this.busy);
    try{
      const lat=Math.atan(Math.sinh(Math.PI*(1-2*(y+.5)/N))); t.scale=1/(EARTH*Math.cos(lat)); t.meters=1/N/t.scale; t.used=performance.now();
      const towers=await this.towers; await this.ready; const d=await this.built(x,y,t.meters,towers); if(!d||this.tiles.get(k)!==t) return;
      await (this.queue=(this.queue||Promise.resolve()).then(()=>new Promise(f=>setTimeout(f,0))));   // one square a frame
      if(this.tiles.get(k)!==t) return; t.info=d.info; t.top=d.top; t.box=d.box; this.upload(t,d); this.onGroup(t.g,true); this.dye(t); this.stale(x,y); this.map.triggerRepaint();
    }catch(e){ console.warn('3D tile',k,e); this.tiles.delete(k); }
    finally{ this.onBusy(--this.busy); }
  }
  // shapes are worked out in a second thread, so a drag never waits on them; browsers without one do it here
  built(x,y,meters,towers){
    if(this.helper===undefined){ this.jobs=new Map(); this.n=0; try{ const w=new Worker(new URL('./city3d-worker.js?v=7906a49a',import.meta.url),{type:'module'}); w.postMessage({url:this.url,towers,marks:this.marks}); this.helper=w;
      w.onmessage=e=>{ const j=this.jobs.get(e.data.n); this.jobs.delete(e.data.n); if(j) e.data.bad?j.no(new Error(e.data.bad)):j.yes(e.data.d); };
      w.onerror=()=>{ this.helper=null; const left=[...this.jobs.values()]; this.jobs.clear(); left.forEach(j=>this.here(j.x,j.y,j.meters,towers).then(j.yes,j.no)); }; }catch(e){ this.helper=null; } }
    if(!this.helper) return this.here(x,y,meters,towers);
    return new Promise((yes,no)=>{ const n=++this.n; this.jobs.set(n,{yes,no,x,y,meters}); this.helper.postMessage({n,x,y,meters}); });
  }
  async here(x,y,meters,towers){ const r=await this.src.getZxy(Z,x,y); return r&&buildTile(new VectorTile(new Pbf(new Uint8Array(r.data))),meters,x,y,towers,this.marks); }
  // the browser took the graphics card away and gave it back: everything drawn has to be sent again
  revive(){ this.tiles.clear(); this.fb=this.bake=null; Object.values(this.solids).forEach(o=>{ o.vao=null; }); this.queue=null; }
  upload(t,d){
    const gl=this.gl; this.buffers(t,d);
    t.trees=d.trees.length/4;
    if(t.trees){ t.xb=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,t.xb); gl.bufferData(gl.ARRAY_BUFFER,d.trees,gl.STATIC_DRAW);
      t.tv=this.tm.map(q=>{ const v=gl.createVertexArray(); gl.bindVertexArray(v); gl.bindBuffer(gl.ARRAY_BUFFER,q.vb); [[0,3,0],[1,3,12],[2,1,24]].forEach(([l,s,o])=>{ gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l,s,gl.FLOAT,false,28,o); });
        gl.bindBuffer(gl.ARRAY_BUFFER,t.xb); gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3,4,gl.FLOAT,false,16,0); gl.vertexAttribDivisor(3,1); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,q.ib); return v; }); }
    gl.bindVertexArray(null);
  }
  buffers(t,d){
    const gl=this.gl; t.vao=gl.createVertexArray(); gl.bindVertexArray(t.vao); t.vb=gl.createBuffer(); t.ib=gl.createBuffer(); t.n=d.idx.length;
    gl.bindBuffer(gl.ARRAY_BUFFER,t.vb); gl.bufferData(gl.ARRAY_BUFFER,d.buf,gl.STATIC_DRAW); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,t.ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,d.idx,gl.STATIC_DRAW);
    [[0,3,gl.FLOAT,0,0],[1,4,gl.FLOAT,0,12],[2,4,gl.BYTE,1,28],[3,4,gl.UNSIGNED_BYTE,1,32],[4,4,gl.UNSIGNED_BYTE,1,36]].forEach(([l,s,ty,nm,o])=>{ gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l,s,ty,!!nm,40,o); });
  }
  /* what goes on top of the surveyed city: proposed buildings and transit stations */
  set(name,build,see=0,cast=true){  // see: how solid, if you can see through it                        // one mesh, in metres around the middle of downtown
    const lat=39.7685, x=8543, y=12427, scale=1/(EARTH*Math.cos(lat*Math.PI/180)), meters=1/N/scale, m=new Mesh();
    const at=([lng,la])=>[((lng+180)/360*N-x)*meters, -((1-Math.asinh(Math.tan(la*Math.PI/180))/Math.PI)/2*N-y)*meters];
    build(m,at,{massing,station}); const d=m.buffers(), o={x,y,scale,meters,see:see===true?.84:see,cast,d,born:0}, old=this.solids[name];
    if(old&&old.vao&&this.gl){ this.gl.deleteVertexArray(old.vao); this.gl.deleteBuffer(old.vb); this.gl.deleteBuffer(old.ib); }
    this.solids[name]=o; if(this.gl){ this.send(o); if(cast) this.tiles.forEach(t=>t.dirty=true); this.map.triggerRepaint(); }
  }
  send(o){ if(o.d.idx.length) this.buffers(o,o.d); this.gl.bindVertexArray(null); }
  paint(list){ this.tint.fill(0); list.forEach(([k,c])=>this.tint.set([c[0]/255,c[1]/255,c[2]/255,.72],k*4)); this.map&&this.map.triggerRepaint(); }
  // leave out these buildings, to show what could stand in their place
  hideIds(ids){ this.gone.fill(9); this.goners=Math.min(8,ids.length); ids.slice(0,8).forEach((id,k)=>this.gone.set([(id&255)/255,(id>>8&255)/255,(id>>16&255)/255],k*3)); this.map.triggerRepaint(); }
  idsIn(ring){ const out=[]; this.tiles.forEach(t=>t.info&&t.info.forEach((o,id)=>{ const x=(t.x+o.at[0]/t.meters)/N*360-180, y=Math.atan(Math.sinh(Math.PI*(1-2*(t.y-o.at[1]/t.meters)/N)))*180/Math.PI; let c=false; for(let i=0,j=ring.length-1;i<ring.length;j=i++) if((ring[i][1]>y)!==(ring[j][1]>y)&&x<(ring[j][0]-ring[i][0])*(y-ring[i][1])/(ring[j][1]-ring[i][1])+ring[i][0]) c=!c; if(c) out.push([o.A,id]); })); return out.sort((a,b)=>b[0]-a[0]).map(q=>q[1]); }
  /* color the buildings by something about their lot: paint(list) answers with a color, or nothing, for each building in it */
  color(paint){ this.lotPaint=paint; if(paint) this.tiles.forEach(t=>t.vao&&this.dye(t)); this.map&&this.map.triggerRepaint(); }
  dye(t){ const p=this.lotPaint; if(!p||!t.info) return;
    t.spots=t.spots||[...t.info.values()].filter(o=>o.k).map(o=>({k:o.k,lng:(t.x+o.at[0]/t.meters)/N*360-180,lat:Math.atan(Math.sinh(Math.PI*(1-2*(t.y-o.at[1]/t.meters)/N)))*180/Math.PI}));
    p(t.spots,t).then(cs=>{ if(this.lotPaint!==p||this.tiles.get(t.x+'/'+t.y)!==t) return; const rows=Math.ceil((t.spots.length+1)/256), px=new Uint8Array(rows*1024); cs.forEach((c,i)=>{ if(c) px.set([c[0],c[1],c[2],255],t.spots[i].k*4); }); t.wet={px,rows}; this.map.triggerRepaint(); }).catch(()=>{}); }
  soak(gl){
    for(const t of this.tiles.values()) if(t.wet){ if(!t.vt) t.vt=gl.createTexture(); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D,t.vt); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false); gl.pixelStorei(gl.UNPACK_ALIGNMENT,4);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,256,t.wet.rows,0,gl.RGBA,gl.UNSIGNED_BYTE,t.wet.px); t.wet=null; [[gl.TEXTURE_MIN_FILTER,gl.NEAREST],[gl.TEXTURE_MAG_FILTER,gl.NEAREST],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]].forEach(q=>gl.texParameteri(gl.TEXTURE_2D,...q)); gl.bindTexture(gl.TEXTURE_2D,null); gl.activeTexture(gl.TEXTURE0); }
  }
  stale(x,y){ for(const t of this.tiles.values()) if(Math.abs(t.x-x)<2&&Math.abs(t.y-y)<2) t.dirty=true; }
  matrix(t,main=this.main){ const s=t.scale; return new Float32Array(mul(main,[s,0,0,0, 0,-s,0,0, 0,0,s,0, t.x/N,t.y/N,0,1])); }
  out(t){                                         // wholly off screen?
    const m=t.mat, M=t.meters, [x0,y0,x1,y1]=t.box||[0,-M,M,0], h=t.top||30; let l=0,r=0,b=0,u=0,n=0;
    for(let k=0;k<8;k++){ const x=k&1?x1:x0, y=k&2?y1:y0, z=k&4?h:0, X=m[0]*x+m[4]*y+m[8]*z+m[12], Y=m[1]*x+m[5]*y+m[9]*z+m[13], W=m[3]*x+m[7]*y+m[11]*z+m[15]; l+=X<-W; r+=X>W; b+=Y<-W; u+=Y>W; n+=W<=0; }
    return l===8||r===8||b===8||u===8||n===8;
  }
  use(prog,mode,shadow,grow=1){ const gl=this.gl,{p,u}=prog; gl.useProgram(p); gl.uniform3fv(u.u_sun,SUN); gl.uniform1f(u.u_mode,mode); gl.uniform1f(u.u_shadow,shadow?1:0); gl.uniform1f(u.u_grow,grow); if(u.u_sel) gl.uniform3fv(u.u_sel,this.sel); if(u.u_alpha) gl.uniform1f(u.u_alpha,1); if(u.u_goners){ gl.uniform1i(u.u_goners,this.goners); gl.uniform3fv(u['u_gone[0]'],this.gone); } if(u.u_dyed){ gl.uniform1f(u.u_dyed,0); gl.uniform1i(u.u_val,1); } if(u['u_tint[0]']) gl.uniform4fv(u['u_tint[0]'],this.tint); return u; }
  each(prog,mode,shadow,fn){
    const gl=this.gl, u=this.use(prog,mode,shadow);
    for(const t of this.tiles.values()) if(t.vao&&t.mat&&!t.off){ gl.uniformMatrix4fv(u.u_m,false,t.mat); fn(t); }
  }
  /* Shadows never move, so each tile's are drawn once, from above, into a picture that is laid on the ground after that. */
  prerender(gl){
    if(this.lotPaint) this.soak(gl);
    if(this.off) return;
    if(this.map.isMoving()) return;               // this takes a moment, so never in the middle of a drag
    let next=null; for(const t of this.tiles.values()) if(t.vao&&t.dirty&&!t.off&&(!t.shade||!this.busy)&&(!next||!t.shade&&next.shade||!t.shade===!next.shade&&(t.d||0)<(next.d||0))) next=t;
    if(!next) return; const t=next, z=this.shade, M=t.meters; t.dirty=false;
    if(!this.bake) this.bake=gl.createFramebuffer(); const first=!t.shade; if(first) t.shade=gl.createTexture();
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D,t.shade);
    if(first){ gl.texStorage2D(gl.TEXTURE_2D,Math.floor(Math.log2(z))+1,gl.R8,z,z); [[gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]].forEach(q=>gl.texParameteri(gl.TEXTURE_2D,...q));
      const af=gl.getExtension('EXT_texture_filter_anisotropic'); if(af) gl.texParameterf(gl.TEXTURE_2D,af.TEXTURE_MAX_ANISOTROPY_EXT,4); }
    gl.bindFramebuffer(gl.FRAMEBUFFER,this.bake); gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t.shade,0);
    gl.viewport(0,0,z,z); gl.disable(gl.SCISSOR_TEST); gl.disable(gl.BLEND); gl.disable(gl.STENCIL_TEST); gl.disable(gl.CULL_FACE); gl.disable(gl.DEPTH_TEST); gl.colorMask(true,true,true,true); gl.clearColor(0,0,0,0); gl.clear(gl.COLOR_BUFFER_BIT);
    const flat=(x,y)=>new Float32Array([2/M,0,0,0, 0,2/M,0,0, 0,0,0,0, 2*x/M-1,2*y/M+1,0,1]), near=[...this.tiles.values()].filter(q=>q.vao&&Math.abs(q.x-t.x)<2&&Math.abs(q.y-t.y)<2);
    let u=this.use(this.B,3,true); near.forEach(q=>{ gl.uniformMatrix4fv(u.u_m,false,flat((q.x-t.x)*M,(t.y-q.y)*M)); gl.bindVertexArray(q.vao); gl.drawElements(gl.TRIANGLES,q.n,gl.UNSIGNED_INT,0); });
    Object.values(this.solids).forEach(o=>{ if(!o.vao||o.hide||!o.cast) return; const f=o.meters/M, m=flat((o.x-t.x)*M,(t.y-o.y)*M); m[0]/=f; m[5]/=f; gl.uniformMatrix4fv(u.u_m,false,m); gl.bindVertexArray(o.vao); gl.drawElements(gl.TRIANGLES,o.n,gl.UNSIGNED_INT,0); });
    if(this.trees){ u=this.use(this.T,3,true); near.forEach(q=>{ if(!q.trees) return; gl.uniformMatrix4fv(u.u_m,false,flat((q.x-t.x)*M,(t.y-q.y)*M)); gl.bindVertexArray(q.tv[1]); gl.drawElementsInstanced(gl.TRIANGLES,this.tm[1].n,gl.UNSIGNED_SHORT,0,q.trees); }); }
    gl.bindVertexArray(null); gl.generateMipmap(gl.TEXTURE_2D); gl.bindTexture(gl.TEXTURE_2D,null); gl.bindFramebuffer(gl.FRAMEBUFFER,null); this.map.triggerRepaint();
  }
  render(gl,args){
    this.main=args.defaultProjectionData.mainMatrix; if(this.off) return; this.anim=false; const close=this.map.getZoom()>16.2, c=this.map.getCenter(), cx=(c.lng+180)/360*N, cy=(1-Math.asinh(Math.tan(c.lat*Math.PI/180))/Math.PI)/2*N;
    for(const t of this.tiles.values()) if(t.vao){ t.mat=this.matrix(t); t.off=this.out(t); t.d=Math.hypot(Math.max(t.x-cx,cx-t.x-1,0),Math.max(t.y-cy,cy-t.y-1,0)); }
    const solids=t=>{ if(this.lotPaint&&t.vt){ gl.uniform1f(this.B.u.u_dyed,1); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D,t.vt); gl.activeTexture(gl.TEXTURE0); } else gl.uniform1f(this.B.u.u_dyed,0); gl.bindVertexArray(t.vao); gl.drawElements(gl.TRIANGLES,t.n,gl.UNSIGNED_INT,0); };
    const woods=t=>{ if(!t.trees) return; const k=t.d<.12&&close?0:t.d<.7?1:2; gl.bindVertexArray(t.tv[k]); gl.drawElementsInstanced(gl.TRIANGLES,this.tm[k].n,gl.UNSIGNED_SHORT,0,Math.ceil(t.trees*(t.d>1.4?.45:t.d>.7?.7:1))); };
    gl.disable(gl.CULL_FACE); gl.disable(gl.STENCIL_TEST); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
    gl.depthMask(false); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(this.G.p); gl.uniform1i(this.G.u.u_tex,0); gl.activeTexture(gl.TEXTURE0); gl.bindVertexArray(this.quad); const now=performance.now();
    for(const t of this.tiles.values()) if(t.shade&&!t.off){ const g=this.still?1:Math.min(1,(now-(t.lit??=now))/400); if(g<1) this.anim=true; gl.bindTexture(gl.TEXTURE_2D,t.shade); gl.uniformMatrix4fv(this.G.u.u_m,false,t.mat); gl.uniform1f(this.G.u.u_size,t.meters); gl.uniform1f(this.G.u.u_a,g); gl.drawArrays(gl.TRIANGLE_STRIP,0,4); }
    gl.disable(gl.BLEND); gl.depthMask(true);
    this.each(this.B,0,false,solids); if(this.trees) this.each(this.T,0,false,woods);
    const near=this.map.getZoom()>13;
    if(near) for(const o of Object.values(this.solids)) if(o.vao&&!o.hide){ const u=this.use(this.B,0,false); gl.uniformMatrix4fv(u.u_m,false,this.matrix(o));
      if(o.see){ gl.colorMask(false,false,false,false); solids(o); gl.colorMask(true,true,true,true); gl.enable(gl.BLEND); gl.uniform1f(u.u_alpha,o.see); }
      solids(o); gl.disable(gl.BLEND); }
    gl.bindVertexArray(null); let more=this.anim; if(!this.map.isMoving()) for(const t of this.tiles.values()) if(t.dirty&&t.vao&&!t.off&&(!t.shade||!this.busy)) more=true; if(more) this.map.triggerRepaint();
  }
  pick(x,y){                                      // draw ids into one pixel and read it back
    const gl=this.gl; if(!this.main||this.off||gl.isContextLost()) return null; const c=gl.canvas, r=c.width/c.clientWidth;
    if(!this.fb){ this.fb=gl.createFramebuffer(); const q=gl.createTexture(), d=gl.createRenderbuffer(); gl.bindTexture(gl.TEXTURE_2D,q); gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,null); gl.bindRenderbuffer(gl.RENDERBUFFER,d); gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,1,1); gl.bindFramebuffer(gl.FRAMEBUFFER,this.fb); gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,q,0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,d); }
    gl.bindFramebuffer(gl.FRAMEBUFFER,this.fb); gl.viewport(-Math.round(x*r),-Math.round(c.height-y*r),c.width,c.height); gl.disable(gl.SCISSOR_TEST); gl.disable(gl.BLEND); gl.disable(gl.STENCIL_TEST); gl.disable(gl.CULL_FACE); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(true); gl.depthRange(0,1); gl.colorMask(true,true,true,true); gl.clearColor(0,0,0,0); gl.clearDepth(1); gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    this.each(this.B,2,false,t=>{ gl.bindVertexArray(t.vao); gl.drawElements(gl.TRIANGLES,t.n,gl.UNSIGNED_INT,0); });
    for(const o of Object.values(this.solids)) if(o.vao&&!o.hide&&(o.cast||o.pick)){ const u=this.use(this.B,2,false); gl.uniformMatrix4fv(u.u_m,false,this.matrix(o)); gl.bindVertexArray(o.vao); gl.drawElements(gl.TRIANGLES,o.n,gl.UNSIGNED_INT,0); }
    const o=new Uint8Array(4); gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,o); gl.bindVertexArray(null); gl.bindFramebuffer(gl.FRAMEBUFFER,null); this.map.painter&&this.map.painter.context.setDirty(); this.map.triggerRepaint();
    if(!o[3]) return null; const id=o[0]|o[1]<<8|o[2]<<16; if(id>=16000000&&id<16700000) return {extra:id-16000000};
    for(const t of this.tiles.values()){ const i=t.info&&t.info.get(id); if(i) return {id,...i,lng:(t.x+i.at[0]/t.meters)/N*360-180,lat:Math.atan(Math.sinh(Math.PI*(1-2*(t.y-i.at[1]/t.meters)/N)))*180/Math.PI}; }
    return null;
  }
  select(id){ this.sel=id?[(id&255)/255,(id>>8&255)/255,(id>>16&255)/255]:[0,0,0]; this.map.triggerRepaint(); }
}
