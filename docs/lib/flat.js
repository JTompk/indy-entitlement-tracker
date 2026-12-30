/* The 2D map's streets, drawn by the graphics card (MapLibre) underneath the Leaflet map.
   A little more than the view is drawn, so dragging only slides a finished picture.       */
import * as maplibregl from './maplibre-gl.mjs';
import {Protocol, layers, namedFlavor} from './map3d-deps.js';
maplibregl.setWorkerUrl(new URL('./maplibre-gl-worker.mjs',import.meta.url).href);
maplibregl.addProtocol('pmtiles',new Protocol().tile);
const home=new URL('..',import.meta.url).href, PAD=.25;

const keep=l=>!/pois|shields|oneway/.test(l.id), text=l=>l.type==='symbol';
const light=namedFlavor('light'); light.background=light.earth;       // so the edge of our street data doesn't show
const day=layers('streets',light,{lang:'en'}).filter(keep), night=layers('streets',namedFlavor('light'),{lang:'en'}).filter(l=>keep(l)&&text(l)&&!/water/.test(l.id)).map(l=>({...l,id:'a-'+l.id,layout:{...l.layout,visibility:'none'},paint:{...l.paint,'text-color':'#FBFBF8','text-halo-color':'#232320','text-halo-width':1.4}}));
const lots=(id,color,o,show)=>({id,type:'line',source:'lots','source-layer':'lots',minzoom:15,layout:{visibility:show},paint:{'line-color':color,'line-opacity':['interpolate',['linear'],['zoom'],15,.0,15.4,o*.6,17,o],'line-width':['interpolate',['linear'],['zoom'],15,.5,18,1.2]}});
const style={version:8,glyphs:home+'fonts/{fontstack}/{range}.pbf',
  sources:{streets:{type:'vector',url:'pmtiles://'+home+'data/indy.pmtiles'},lots:{type:'vector',url:'pmtiles://'+home+'data/lots.pmtiles'},
    photo:{type:'raster',tileSize:256,maxzoom:20,tiles:['https://gis.indy.gov/server/rest/services/Imagery/IMAGE2026_SPRING_WebMercator/ImageServer/tile/{z}/{y}/{x}']}},
  layers:[...day.filter(l=>!text(l)),lots('lots','#3A3A36',.5,'visible'),...day.filter(text),{id:'photo',type:'raster',source:'photo',layout:{visibility:'none'}},lots('a-lots','#FFFFFF',.6,'none'),...night]};

export function flatLayer(L){
  return new (L.Layer.extend({
    onAdd(map){
      const el=this._el=L.DomUtil.create('div','leaflet-zoom-animated',map.getPane('tilePane')); el.style.pointerEvents='none'; this._size(); el.style.position='absolute';
      const gl=this.gl=new maplibregl.Map({container:el,style,interactive:false,attributionControl:false,fadeDuration:0,pixelRatio:Math.min(window.devicePixelRatio||1,2),minZoom:0,maxZoom:22,trackResize:false,center:map.getCenter(),zoom:map.getZoom()-1,validateStyle:false});
      gl.on('load',()=>{ this.ready=true; this.photo(this._photo); this.lines(this._lines!==false); }); this._update();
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
    photo(on){ this._photo=!!on; if(!this.ready) return; this._show(day.map(l=>l.id),!on); this._show(['photo',...night.map(l=>l.id)],on); this.lines(this._lines!==false); },
    lines(on){ this._lines=on; if(!this.ready) return; this._show(['lots'],on&&!this._photo); this._show(['a-lots'],on&&this._photo); }
  }))();
}
