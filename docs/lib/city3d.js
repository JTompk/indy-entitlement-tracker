/* Indy in 3D: draws measured buildings and trees over the MapLibre map.
   Shapes and heights come from data/indy3d.pmtiles and, for the big downtown
   buildings, data/towers.json (both built by scraper/city3d/).                    */
import {PMTiles, VectorTile, Pbf, earcut} from './map3d-deps.js';

const EXT = 8192, X0 = 8520, Y0 = 12410, Z = 15, N = 2**Z, EARTH = 40075016.686;
export const tileGroup = (x,y) => (x-X0)*400+(y-Y0)+1;
const SUN = (v=>{const l=Math.hypot(...v);return v.map(c=>c/l)})([-.52,-.5,.78]);

const WALL = [206,204,199], ROOF = [226,224,219];

/* ---------- geometry ---------- */
class Mesh {
  constructor(){ this.f=[]; this.u=[]; this.i=[]; this.n=0; }
  // position, uv, wall size, normal, color, material, building id
  v(x,y,z,u,v,L,H,nx,ny,nz,c,mat,id){
    this.f.push(x,y,z,u,v,L,H); this.u.push(nx*127,ny*127,nz*127,mat, c[0],c[1],c[2],0, id&255,(id>>8)&255,(id>>16)&255,0); return this.n++;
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
  pts.forEach(p=>m.v(p[0],p[1],p[2],0,0,1,1,n[0]/l,n[1]/l,n[2]/l,c,0,id)); for(let k=1;k+1<pts.length;k++) m.tri(s,s+k,s+k+1);
}
// a block: outline, bottom, and a top that is level, tilted (z per corner) or drawn in to a smaller ring (t)
function block(m,rings,b,h,id,z,t){
  rings.forEach(r=>{ for(let j=0;j<r.length;j++){ const p=r[j], k=(j+1)%r.length, q=r[k];
    if(Math.hypot(q[0]-p[0],q[1]-p[1])<.03) continue;
    if(t) face(m,[[...p,b],[...q,b],[...t[k],h],[...t[j],h]],WALL,id);
    else face(m,[[...p,b],[...q,b],[...q,z?z[k]:h],[...p,z?z[j]:h]],WALL,id); } });
  const top=t?[t]:rings, pts=[], holes=[]; top.forEach((r,k)=>{ if(k) holes.push(pts.length/2); r.forEach(p=>pts.push(p[0],p[1])); });
  let n=[0,0,1]; if(z){ const [a,q,d]=rings[0], u=[q[0]-a[0],q[1]-a[1],z[1]-z[0]], v=[d[0]-a[0],d[1]-a[1],z[2]-z[0]], c=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]], l=Math.hypot(...c)||1; n=c.map(x=>x/l); }
  const s=m.n, f=earcut(pts,holes); for(let k=0;k<pts.length;k+=2) m.v(pts[k],pts[k+1],z?z[k/2]:h,0,0,1,1,n[0],n[1],n[2],ROOF,0,id);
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

export function buildTile(vt, meters, tx, ty, towers=[]){
  const m=new Mesh(), info=new Map(), layer=vt.layers.b, s=meters/EXT, skip=new Set(towers.map(t=>t.id));
  const local=([lng,lat])=>[((lng+180)/360*N-tx)*meters, -((1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*N-ty)*meters];
  const here=([x,y])=>x>=0&&x<meters&&y<=0&&y>-meters;
  if(layer) for(let k=0;k<layer.length;k++){
    const f=layer.feature(k), p=f.properties, id=p.n; if(skip.has(id)) continue;
    const rings=f.loadGeometry().map(r=>r.slice(0,-1).map(q=>[q.x*s,-q.y*s])).filter(r=>r.length>2); if(!rings.length) continue;
    rings.forEach((r,j)=>{ if((area2(r)>0)!==(j===0)) r.reverse(); });
    const h=p.m?(p.e+p.h)/20:p.h/10, o=info.get(id)||{h:0,A:p.A,g:p.g,at:rings[0].reduce((a,q)=>[a[0]+q[0]/rings[0].length,a[1]+q[1]/rings[0].length],[0,0])};
    o.h=Math.max(o.h,p.h/10); info.set(id,o); block(m,rings,p.b?p.b/10-.4:0,h,id);
  }
  // the big downtown buildings, modelled one by one (data/towers.json)
  for(const t of towers){ const at=local(t.parts[0].r[0]); if(!here(at)) continue;
    let A=0, hh=0; t.parts.forEach(p=>{ let r=p.r.map(local), z=p.z, top=p.t&&p.t.map(local); if(area2(r)<0){ r=r.reverse(); z=z&&[...z].reverse(); top=top&&top.reverse(); }
      const holes=(p.holes||[]).map(q=>{ q=q.map(local); return area2(q)>0?q.reverse():q; });
      block(m,[r,...holes],p.b,p.h,t.id,z,top); if(!p.b) A=Math.max(A,Math.abs(area2(r))/2-holes.reduce((v,q)=>v+Math.abs(area2(q))/2,0)); hh=Math.max(hh,p.h); });
    info.set(t.id,{h:t.tall||hh,A,at,name:t.name,pub:t.pub,fresh:t.new}); }
  LANDMARKS.forEach(k=>{ const q=local([k.lng,k.lat]); if(here(q)){ lathe(m,q[0],q[1],k.line,k.sides,k.id); info.set(k.id,{h:k.h,A:k.A,name:k.name,pub:1,at:q}); } });
  const tl=vt.layers.t, tr=[]; let seed=1;
  if(tl) for(let k=0;k<tl.length;k++){ const f=tl.feature(k), h=f.properties.h; f.loadGeometry().forEach(q=>q.forEach(p=>tr.push(p.x*s,-p.y*s,h,(seed=(seed*16807)%2147483647)/2147483647))); }
  return {...m.buffers(), trees:new Float32Array(tr), info};
}

/* a lumpy crown on a trunk, one unit tall and one unit in radius */
function treeMesh(detail){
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
uniform mat4 u_m; uniform vec3 u_sun; uniform float u_shadow, u_grow;
out vec4 v_q; out vec3 v_n; out vec3 v_c; flat out float v_mat; flat out vec3 v_id; out float v_z; out vec2 v_xy;
void main(){ vec3 w=p; w.z*=u_grow; if(u_shadow>.5) w=vec3(w.xy-u_sun.xy/u_sun.z*w.z,.12);
  v_q=q; v_n=n.xyz; v_c=c.rgb; v_mat=floor(n.w*127.+.5); v_id=id.rgb; v_z=p.z; v_xy=p.xy; gl_Position=u_m*vec4(w,1.); }`;
const BF=`#version 300 es
precision highp float;
in vec4 v_q; in vec3 v_n; in vec3 v_c; flat in float v_mat; flat in vec3 v_id; in float v_z; in vec2 v_xy;
uniform vec3 u_sun, u_sel; uniform float u_mode; out vec4 o;
void main(){
  if(u_mode>1.5){ o=vec4(v_id,1.); return; }
  if(u_mode>.5){ o=vec4(.10,.12,.18,.20); return; }
  vec3 n=normalize(v_n); float d=max(dot(n,u_sun),0.), wall=1.-smoothstep(.1,.5,n.z);
  float slope=(1.-smoothstep(.80,.985,n.z))*(1.-wall);      // tilted roofs, a step darker than level ones
  vec3 c=v_c*(.60+.12*n.x+.46*d)*(1.-.12*slope)*mix(1.,mix(.86,1.,smoothstep(0.,6.,v_z)),wall);
  if(distance(v_id,u_sel)<.001) c=mix(c,vec3(.98,.85,.5),.55);
  o=vec4(c,1.); }`;
const TV=`#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in float leaf; layout(location=3) in vec4 t;
uniform mat4 u_m; uniform vec3 u_sun; uniform float u_shadow,u_grow; out vec3 v_n; out vec3 v_c;
void main(){ float h=t.z*u_grow, r=clamp(.24*t.z+.9,1.4,7.5)*(.88+.24*fract(t.w*7.3)), a=t.w*6.283; mat2 R=mat2(cos(a),sin(a),-sin(a),cos(a));
  vec3 w=vec3(R*p.xy*r,p.z*h); w.xy+=t.xy; if(u_shadow>.5) w=vec3(w.xy-u_sun.xy/u_sun.z*w.z,.12);
  v_n=normalize(vec3(R*n.xy,n.z*r/(h*.38))); float k=fract(t.w*13.7);
  vec3 g=k<.35?vec3(.41,.53,.29):k<.7?vec3(.48,.59,.34):k<.9?vec3(.36,.49,.29):vec3(.56,.62,.37); v_c=mix(vec3(.38,.31,.25),g*(.78+.3*p.z),leaf); gl_Position=u_m*vec4(w,1.); }`;
const TF=`#version 300 es
precision highp float; in vec3 v_n; in vec3 v_c; uniform vec3 u_sun; uniform float u_mode; out vec4 o;
void main(){ if(u_mode>1.5) discard; if(u_mode>.5){ o=vec4(.10,.12,.18,.20); return; } vec3 n=normalize(v_n); float d=dot(n,u_sun)*.5+.5; o=vec4(v_c*(.52+.72*d*d),1.); }`;

function program(gl,v,f){
  const p=gl.createProgram(); for(const [t,s] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){ const h=gl.createShader(t); gl.shaderSource(h,s); gl.compileShader(h); if(!gl.getShaderParameter(h,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(h)); gl.attachShader(p,h); }
  gl.linkProgram(p); if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u={}; for(let i=0,k=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i<k;i++){ const n=gl.getActiveUniform(p,i).name; u[n]=gl.getUniformLocation(p,n); } return {p,u};
}
function mul(a,b){ const o=new Float64Array(16); for(let c=0;c<4;c++) for(let r=0;r<4;r++){ let s=0; for(let k=0;k<4;k++) s+=a[k*4+r]*b[c*4+k]; o[c*4+r]=s; } return o; }

/* ---------- the map layer ---------- */
export class CityLayer {
  constructor(url,{max=22,onGroup=()=>{},onBusy=()=>{}}={}){ Object.assign(this,{id:'city',type:'custom',renderingMode:'3d',max,onGroup,onBusy}); this.src=new PMTiles(url); this.towers=fetch(url.replace(/[^/]+$/,'towers.json')).then(r=>r.json()).catch(()=>[]); this.tiles=new Map(); this.sel=[0,0,0]; this.busy=0; this.trees=true; }
  onAdd(map,gl){
    this.map=map; this.gl=gl; this.B=program(gl,BV,BF); this.T=program(gl,TV,TF);
    this.tm=[1,0].map(d=>{ const t=treeMesh(d), vb=gl.createBuffer(), ib=gl.createBuffer(); gl.bindVertexArray(null); gl.bindBuffer(gl.ARRAY_BUFFER,vb); gl.bufferData(gl.ARRAY_BUFFER,t.pos,gl.STATIC_DRAW); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,t.idx,gl.STATIC_DRAW); return {vb,ib,n:t.idx.length}; });
    this.move=()=>this.update(); map.on('moveend',this.move); map.on('move',()=>{ clearTimeout(this.w); this.w=setTimeout(this.move,140); }); this.update();
  }
  onRemove(){ this.map.off('moveend',this.move); }
  wanted(){                                       // the nearest detail tiles to what you're looking at
    const m=this.map; if(m.getZoom()<14.6) return [];
    const c=m.getCenter(), z=m.getZoom(), px=(c.lng+180)/360*N, py=(1-Math.asinh(Math.tan(c.lat*Math.PI/180))/Math.PI)/2*N;
    const b=m.getBearing()*Math.PI/180, t=m.getPitch()/60, reach=Math.min(3.2,1.5*2**(15.6-z)+.35), cx=px+Math.sin(b)*t*reach*.45, cy=py-Math.cos(b)*t*reach*.45, out=[];
    for(let x=Math.floor(cx-reach);x<=cx+reach;x++) for(let y=Math.floor(cy-reach);y<=cy+reach;y++){ const d=Math.hypot(Math.max(x-cx,cx-x-1,0),Math.max(y-cy,cy-y-1,0)); if(d<=reach*.9) out.push([d,x,y]); }
    return out.sort((a,b)=>a[0]-b[0]).slice(0,this.max);
  }
  update(){
    const w=this.wanted(), keep=new Set(w.map(q=>q[1]+'/'+q[2])); this.want=keep;
    for(const [k,t] of this.tiles) if(!keep.has(k)){ this.drop(k,t); }
    w.forEach(([d,x,y])=>{ const k=x+'/'+y; if(!this.tiles.has(k)) this.load(k,x,y); });
  }
  drop(k,t){ const gl=this.gl; this.tiles.delete(k); if(t.vao){ [t.vb,t.ib,t.xb].forEach(b=>b&&gl.deleteBuffer(b)); gl.deleteVertexArray(t.vao); (t.tv||[]).forEach(v=>gl.deleteVertexArray(v)); this.onGroup(t.g,false); } }
  async load(k,x,y){
    const t={x,y,g:tileGroup(x,y)}; this.tiles.set(k,t); this.onBusy(++this.busy);
    try{
      const r=await this.src.getZxy(Z,x,y); if(!r||this.tiles.get(k)!==t) return; await this.towers;
      await (this.queue=(this.queue||Promise.resolve()).then(()=>new Promise(f=>setTimeout(f,0))));   // one tile per frame
      if(this.tiles.get(k)!==t) return;
      const lat=Math.atan(Math.sinh(Math.PI*(1-2*(y+.5)/N))); t.scale=1/(EARTH*Math.cos(lat)); t.meters=1/N/t.scale;
      const d=buildTile(new VectorTile(new Pbf(new Uint8Array(r.data))),t.meters,x,y,await this.towers); t.info=d.info; this.upload(t,d); this.onGroup(t.g,true); this.map.triggerRepaint();
    }catch(e){ console.warn('3D tile',k,e); this.tiles.delete(k); }
    finally{ this.onBusy(--this.busy); }
  }
  upload(t,d){
    const gl=this.gl; t.vao=gl.createVertexArray(); gl.bindVertexArray(t.vao); t.vb=gl.createBuffer(); t.ib=gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER,t.vb); gl.bufferData(gl.ARRAY_BUFFER,d.buf,gl.STATIC_DRAW); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,t.ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,d.idx,gl.STATIC_DRAW);
    [[0,3,gl.FLOAT,0,0],[1,4,gl.FLOAT,0,12],[2,4,gl.BYTE,1,28],[3,4,gl.UNSIGNED_BYTE,1,32],[4,4,gl.UNSIGNED_BYTE,1,36]].forEach(([l,s,ty,nm,o])=>{ gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l,s,ty,!!nm,40,o); });
    t.n=d.idx.length; t.trees=d.trees.length/4;
    if(t.trees){ t.xb=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,t.xb); gl.bufferData(gl.ARRAY_BUFFER,d.trees,gl.STATIC_DRAW);
      t.tv=this.tm.map(q=>{ const v=gl.createVertexArray(); gl.bindVertexArray(v); gl.bindBuffer(gl.ARRAY_BUFFER,q.vb); [[0,3,0],[1,3,12],[2,1,24]].forEach(([l,s,o])=>{ gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l,s,gl.FLOAT,false,28,o); });
        gl.bindBuffer(gl.ARRAY_BUFFER,t.xb); gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3,4,gl.FLOAT,false,16,0); gl.vertexAttribDivisor(3,1); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,q.ib); return v; }); }
    gl.bindVertexArray(null); t.born=performance.now();
  }
  matrix(t){ const s=t.scale; return new Float32Array(mul(this.main,[s,0,0,0, 0,-s,0,0, 0,0,s,0, t.x/N,t.y/N,0,1])); }
  each(prog,mode,shadow,fn){
    const gl=this.gl,{p,u}=prog; gl.useProgram(p); gl.uniform3fv(u.u_sun,SUN); gl.uniform1f(u.u_mode,mode); gl.uniform1f(u.u_shadow,shadow?1:0); if(u.u_sel) gl.uniform3fv(u.u_sel,this.sel);
    const now=performance.now(); for(const t of this.tiles.values()) if(t.vao){ const g=Math.min(1,(now-t.born)/650); if(g<1) this.anim=true; gl.uniformMatrix4fv(u.u_m,false,t.mat); gl.uniform1f(u.u_grow,this.still?1:1-(1-g)**3); fn(t); }
  }
  render(gl,args){
    this.main=args.defaultProjectionData.mainMatrix; this.anim=false; const near=this.map.getZoom()>16.2;
    for(const t of this.tiles.values()) if(t.vao) t.mat=this.matrix(t);
    const solids=t=>{ gl.bindVertexArray(t.vao); gl.drawElements(gl.TRIANGLES,t.n,gl.UNSIGNED_INT,0); };
    const woods=t=>{ if(!t.trees||!this.trees) return; const k=near?0:1; gl.bindVertexArray(t.tv[k]); gl.drawElementsInstanced(gl.TRIANGLES,this.tm[k].n,gl.UNSIGNED_SHORT,0,t.trees); };
    gl.disable(gl.CULL_FACE); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
    // shadows lie flat on the ground; the stencil keeps them from stacking up
    gl.enable(gl.STENCIL_TEST); gl.stencilMask(255); gl.clearStencil(0); gl.clear(gl.STENCIL_BUFFER_BIT); gl.stencilFunc(gl.EQUAL,0,255); gl.stencilOp(gl.KEEP,gl.KEEP,gl.INCR);
    gl.depthMask(false); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
    this.each(this.B,1,true,solids); this.each(this.T,1,true,woods);
    gl.disable(gl.STENCIL_TEST); gl.disable(gl.BLEND); gl.depthMask(true);
    this.each(this.B,0,false,solids); this.each(this.T,0,false,woods);
    gl.bindVertexArray(null); if(this.anim) this.map.triggerRepaint();
  }
  pick(x,y){                                      // draw ids into one pixel and read it back
    const gl=this.gl; if(!this.main) return null; const c=gl.canvas, r=c.width/c.clientWidth;
    if(!this.fb){ this.fb=gl.createFramebuffer(); const q=gl.createTexture(), d=gl.createRenderbuffer(); gl.bindTexture(gl.TEXTURE_2D,q); gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,null); gl.bindRenderbuffer(gl.RENDERBUFFER,d); gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,1,1); gl.bindFramebuffer(gl.FRAMEBUFFER,this.fb); gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,q,0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,d); }
    gl.bindFramebuffer(gl.FRAMEBUFFER,this.fb); gl.viewport(-Math.round(x*r),-Math.round(c.height-y*r),c.width,c.height); gl.disable(gl.SCISSOR_TEST); gl.disable(gl.BLEND); gl.disable(gl.STENCIL_TEST); gl.disable(gl.CULL_FACE); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(true); gl.depthRange(0,1); gl.colorMask(true,true,true,true); gl.clearColor(0,0,0,0); gl.clearDepth(1); gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    this.each(this.B,2,false,t=>{ gl.bindVertexArray(t.vao); gl.drawElements(gl.TRIANGLES,t.n,gl.UNSIGNED_INT,0); });
    const o=new Uint8Array(4); gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,o); gl.bindVertexArray(null); gl.bindFramebuffer(gl.FRAMEBUFFER,null); this.map.painter&&this.map.painter.context.setDirty(); this.map.triggerRepaint();
    if(!o[3]) return null; const id=o[0]|o[1]<<8|o[2]<<16;
    for(const t of this.tiles.values()){ const i=t.info&&t.info.get(id); if(i) return {id,...i,lng:(t.x+i.at[0]/t.meters)/N*360-180,lat:Math.atan(Math.sinh(Math.PI*(1-2*(t.y-i.at[1]/t.meters)/N)))*180/Math.PI}; }
    return null;
  }
  select(id){ this.sel=id?[(id&255)/255,(id>>8&255)/255,(id>>16&255)/255]:[0,0,0]; this.map.triggerRepaint(); }
}
