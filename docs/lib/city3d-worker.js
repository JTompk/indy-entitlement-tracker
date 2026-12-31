/* Works out the shapes of one square of the city at a time, away from the page's own thread. See lib/city3d.js. */
import {buildTile} from './city3d.js?v=4d4f5c84';
import {PMTiles, VectorTile, Pbf} from './map3d-deps.js';
let src, towers, marks;
onmessage=async({data:q})=>{
  if(q.url){ src=new PMTiles(q.url); towers=q.towers; marks=q.marks; return; }
  try{ const r=await src.getZxy(15,q.x,q.y), d=r?buildTile(new VectorTile(new Pbf(new Uint8Array(r.data))),q.meters,q.x,q.y,towers,marks):null;
    postMessage({n:q.n,d},d?[d.buf,d.idx.buffer,d.trees.buffer]:[]); }catch(e){ postMessage({n:q.n,bad:String(e)}); }
};
