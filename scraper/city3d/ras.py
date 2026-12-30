# per z14 tile: surface, ground and aerial color on one grid (RES web-mercator units per pixel)
import numpy as np,rasterio,urllib.request as u,urllib.parse as q,os,time,sys,math,json
from rasterio.io import MemoryFile
from concurrent.futures import ThreadPoolExecutor
R=20037508.342789244;Z=14;T=2*R/2**Z;RES=.8;M=48
H='https://di-ingov.img.arcgis.com/arcgis/rest/services/DynamicWebMercator/'
def box(x,y):return (-R+x*T-M,R-(y+1)*T-M,-R+(x+1)*T+M,R-y*T+M)
N=3200;RES=(T+2*M)/N
def quads(s,b,**k):
    a=np.empty((N,N),'f4');m=N//2;w=(b[2]-b[0])/2
    for i in(0,1):
        for j in(0,1):
            a[i*m:i*m+m,j*m:j*m+m]=get(s,(b[0]+j*w,b[3]-(i+1)*w,b[0]+(j+1)*w,b[3]-i*w),'tiff',m,**k)[0]
    return a
def get(s,b,fmt,N=N,**k):
    p=q.urlencode({'bbox':','.join(map(str,b)),'bboxSR':3857,'imageSR':3857,'size':f'{N},{N}','format':fmt,'f':'image',**k})
    for t in range(5):
        try:
            d=u.urlopen(H+s+'/ImageServer/exportImage?'+p,timeout=240).read()
            with MemoryFile(d) as m,m.open() as r:return r.read()
        except Exception as e:err=e;time.sleep(3*t+2)
    raise err
def tile(x,y):
    f=f'ras/{x}_{y}.npz'
    if os.path.exists(f):return
    b=box(x,y);t=time.time()
    k=dict(pixelType='F32',interpolation='RSP_BilinearInterpolation')
    s=quads('Indiana_2025_LeafOn_DSM',b,**k);g=quads('Indiana_2026_DEM',b,**k)
    h=(s-g)*.3048;h[~np.isfinite(h)|(abs(h)>400)|(s<300)|(g<300)]=np.nan
    c=get('Indiana_2026_Imagery',b,'jpg',compressionQuality=85)[:3]
    np.savez_compressed(f,h=np.round(np.nan_to_num(h,nan=-99)*50).clip(-32000,32000).astype('i2'),c=c)
    print(x,y,round(time.time()-t,1),'nodata',round(float(np.isnan(h).mean()),4),flush=True)
def xy(lon,lat):n=2**Z;return int((lon+180)/360*n),int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
if __name__=='__main__':
    os.makedirs('ras',exist_ok=True);w,s,e,n=map(float,sys.argv[1:5]);x0,y0=xy(w,n);x1,y1=xy(e,s)
    J=[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)];cx,cy=xy(-86.158,39.768);J.sort(key=lambda a:(a[0]-cx)**2+(a[1]-cy)**2);print(len(J),'tiles',N,'px',flush=True)
    def go(a):
        try:tile(*a)
        except Exception as e:print('FAIL',a,e,flush=True)
    with ThreadPoolExecutor(3) as ex:list(ex.map(go,J))
