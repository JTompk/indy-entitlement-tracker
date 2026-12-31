/* The 2D map's streets, drawn by the graphics card (MapLibre) underneath the Leaflet map.
   A little more than the view is drawn, so dragging only slides a finished picture.       */
import * as maplibregl from './maplibre-gl.mjs';
import {Protocol, layers, namedFlavor} from './map3d-deps.js';
maplibregl.setWorkerUrl(new URL('./maplibre-gl-worker.mjs',import.meta.url).href);
maplibregl.addProtocol('pmtiles',new Protocol().tile);
import {GROUND, paint, hexagons, land as facts, val, LINES} from './atlas.js?v=7906a49a';
const home=new URL('..',import.meta.url).href, PAD=.25;

const keep=l=>!/pois|shields|oneway/.test(l.id), text=l=>l.type==='symbol';
const light={...namedFlavor('light'),...GROUND}; light.background=light.earth;       // so the edge of our street data doesn't show
const day=layers('streets',light,{lang:'en'}).filter(keep), night=layers('streets',namedFlavor('light'),{lang:'en'}).filter(l=>keep(l)&&text(l)&&!/water/.test(l.id)).map(l=>({...l,id:'a-'+l.id,layout:{...l.layout,visibility:'none'},paint:{...l.paint,'text-color':'#FBFBF8','text-halo-color':'#232320','text-halo-width':1.4}}));
const lots=(id,color,o,show)=>({id,type:'line',source:'lots','source-layer':'lots',minzoom:15,layout:{visibility:show},paint:{'line-color':color,'line-opacity':['interpolate',['linear'],['zoom'],15,.0,15.4,o*.6,17,o],'line-width':['interpolate',['linear'],['zoom'],15,.5,18,1.2]}});
// land data and rapid transit: the 3D map's layers, seen from straight above
const EMPTY={type:'FeatureCollection',features:[]}, W=(a,b,c)=>['interpolate',['linear'],['zoom'],9,a,14,b,17,c];
const LAND=[{id:'val-hex',type:'fill',source:'hexes',layout:{visibility:'none'},paint:{'fill-opacity':.8}},{id:'val-lots',type:'fill',source:'lots','source-layer':'lots',minzoom:15,layout:{visibility:'none'},paint:{'fill-opacity':.84}}];
const RAIL=[{id:'rail-under',type:'line',source:'rail',layout:{visibility:'none','line-join':'round'},paint:{'line-color':'#fff','line-width':W(3.4,7,10),'line-opacity':.9}},
  ...[['red',-1],['purple',1],['blue',0]].map(([k,o])=>({id:'rail-'+k,type:'line',source:'rail',filter:['==',['get','l'],k],layout:{visibility:'none','line-join':'round'},paint:{'line-color':LINES[k].c,'line-width':W(1.6,3,4.4),'line-offset':W(o*.9,o*1.6,o*2.3),...(k==='blue'?{'line-dasharray':[2.2,1.1]}:{})}})),
  {id:'stops',type:'circle',source:'stops',minzoom:10.5,layout:{visibility:'none'},paint:{'circle-radius':W(2,4.6,6.5),'circle-color':'#fff','circle-stroke-color':['get','c'],'circle-stroke-width':W(1.3,2.6,3)}},
  {id:'stop-names',type:'symbol',source:'stops',minzoom:13,layout:{visibility:'none','text-field':['get','n'],'text-font':['Noto Sans Medium'],'text-size':12,'text-variable-anchor':['left','right','top','bottom'],'text-radial-offset':.8,'text-optional':true},paint:{'text-color':['get','c'],'text-halo-color':'#fff','text-halo-width':1.7}}];
// crowns to scale, from the 2025 survey: h is the height in meters
const R=['max',1.4,['min',7.5,['+',.9,['*',.24,['get','h']]]]];
const TREES={id:'trees',type:'circle',source:'city','source-layer':'t',minzoom:15,layout:{visibility:'none'},paint:{'circle-color':'#6F8F55','circle-opacity':.5,'circle-pitch-alignment':'map','circle-radius':['interpolate',['exponential',2],['zoom'],15,['/',R,1.836],20,['/',R,.0574]]}};
const style={version:8,glyphs:home+'fonts/{fontstack}/{range}.pbf',
  sources:{streets:{type:'vector',url:'pmtiles://'+home+'data/indy.pmtiles'},lots:{type:'vector',url:'pmtiles://'+home+'data/lots.pmtiles'},hexes:{type:'geojson',data:EMPTY},rail:{type:'geojson',data:EMPTY},stops:{type:'geojson',data:EMPTY},city:{type:'vector',url:'pmtiles://'+home+'data/indy3d.pmtiles'},
    photo:{type:'raster',tileSize:256,maxzoom:20,bounds:[-86.34,39.625,-85.93,39.935],tiles:['https://gis.indy.gov/server/rest/services/Imagery/IMAGE2026_SPRING_WebMercator/ImageServer/tile/{z}/{y}/{x}']}},
  layers:[...day.filter(l=>!text(l)),...LAND,TREES,lots('lots','#3A3A36',.5,'visible'),...day.filter(text),{id:'photo',type:'raster',source:'photo',layout:{visibility:'none'}},lots('a-lots','#FFFFFF',.6,'none'),...night,...RAIL]};

export function flatLayer(L){
  return new (L.Layer.extend({
    onAdd(map){
      const el=this._el=L.DomUtil.create('div','leaflet-zoom-animated',map.getPane('tilePane')); el.style.pointerEvents='none'; this._size(); el.style.position='absolute';
      const gl=this.gl=new maplibregl.Map({container:el,style,interactive:false,attributionControl:false,fadeDuration:0,pixelRatio:Math.min(window.devicePixelRatio||1,2),minZoom:0,maxZoom:22,trackResize:false,center:map.getCenter(),zoom:map.getZoom()-1,validateStyle:false});
      gl.on('load',()=>{ this.ready=true; this.photo(this._photo); this.lines(this._lines!==false); this.land(this._land); this.rail(this._rail); this.trees(this._trees); }); this._update();
    },
    onRemove(){ this.gl.remove(); this._el.remove(); },
    getEvents(){ const e={viewreset:this._update,zoom:this._onZoom,moveend:this._update,resize:this._update,move:this._onMove}; if(this._map._zoomAnimated) e.zoomanim=q=>this._transform(q.center,q.zoom); return e; },
    _size(){ const s=this._map.getSize().multiplyBy(1+2*PAD).round(); if(this._s&&this._s.equals(s)) return false; this._s=s; this._el.style.width=s.x+'px'; this._el.style.height=s.y+'px'; return true; },
    _update(){
      const m=this._map, size=m.getSize(); if(!size.x||!size.y||m._animatingZoom) return; if(this._size()&&this.gl) this.gl.resize();
      this._at=m.containerPointToLayerPoint(size.multiplyBy(-PAD)).round(); this._center=m.getCenter(); this._zoom=m.getZoom();
      L.DomUtil.setPosition(this._el,this._at); if(!this.gl) return;
      this.gl.jumpTo({center:this._center,zoom:this._zoom-1}); if(this.ready) this.gl.redraw();      // now, not next frame, so streets and dots stay together
    },
    _onMove(){ const m=this._map; if(m._animatingZoom||!this._at||m.getZoom()!==this._zoom) return; const s=m.getSize(), d=m.containerPointToLayerPoint([0,0]).subtract(this._at).subtract(s.multiplyBy(PAD)); if(Math.abs(d.x)>s.x*PAD*.8||Math.abs(d.y)>s.y*PAD*.8) this._update(); },
    _onZoom(){ this._transform(this._map.getCenter(),this._map.getZoom()); },
    _transform(center,zoom){ const m=this._map, k=m.getZoomScale(zoom,this._zoom), half=m.getSize().multiplyBy(.5+PAD), c=m.project(this._center,zoom); L.DomUtil.setTransform(this._el,half.multiplyBy(-k).add(c).subtract(m._getNewPixelOrigin(center,zoom)),k); },
    _show(ids,v){ ids.forEach(id=>this.gl.setLayoutProperty(id,'visibility',v?'visible':'none')); },
    photo(on){ this._photo=!!on; if(!this.ready) return; this._show(day.map(l=>l.id),!on); this._show(['photo',...night.map(l=>l.id)],on); this.lines(this._lines!==false); LAND.forEach(l=>{ this.gl.moveLayer(l.id,on?'a-lots':'lots'); this.gl.setPaintProperty(l.id,'fill-opacity',on?.62:l.paint['fill-opacity']); }); this.trees(this._trees); },
    // color the ground by what's picked in lib/atlas.js, or not at all
    land(on){ this._land=!!on; if(!this.ready) return; const lots=val.by==='lot';
      [['lots',lots],['hex',true]].forEach(([k,use])=>{ const id='val-'+k, p=paint(k); this.gl.setFilter(id,p.filter); this.gl.setPaintProperty(id,'fill-color',p.color); this.gl.setLayerZoomRange(id,k==='lots'?15:0,k==='hex'&&lots?15:24); this._show([id],on&&use); });
      const key=on&&facts.V?(facts.W?'w':'v')+val.if:''; if(key&&key!==this._hexed){ this._hexed=key; this.gl.getSource('hexes').setData(hexagons()); } },
    rail(on){ this._rail=!!on; if(!this.ready) return; this._show(RAIL.map(l=>l.id),on);
      if(on&&!this._railed){ this._railed=true; fetch(home+'data/transit.json').then(r=>r.json()).then(t=>{ const fc=f=>({type:'FeatureCollection',features:f});
        this.gl.getSource('rail').setData(fc(Object.entries(t.lines).map(([l,c])=>({type:'Feature',properties:{l},geometry:{type:'MultiLineString',coordinates:c}}))));
        this.gl.getSource('stops').setData(fc(t.stations.map(s=>({type:'Feature',properties:{n:s.n,c:LINES[s.l[s.l.length>2?0:s.l.length-1]].c},geometry:{type:'Point',coordinates:[0,1].map(i=>s.p.reduce((a,q)=>a+q[i],0)/s.p.length)}})))); }).catch(()=>{ this._railed=false; }); } },
    trees(on){ this._trees=!!on; if(this.ready) this._show(['trees'],on&&!this._photo); },
    // the hexagon under a spot on the Leaflet map
    hexAt(ll){ if(!this.ready) return null; const p=this.gl.project([ll.lng,ll.lat]), f=this.gl.queryRenderedFeatures(p,{layers:['val-hex']})[0]; return f?f.properties:null; },
    lines(on){ this._lines=on; if(!this.ready) return; this._show(['lots'],on&&!this._photo); this._show(['a-lots'],on&&this._photo); }
  }))();
}
