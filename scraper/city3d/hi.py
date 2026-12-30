# downtown at native 1 ft: height above ground and photo, one array each
import numpy as np,math,ras,time
from concurrent.futures import ThreadPoolExecutor
P=.3048006;S=1600
my=lambda la:math.log(math.tan((90+la)*math.pi/360))/math.pi*20037508.342789;mx=lambda lo:lo*20037508.342789/180
X0,Y1=mx(-86.1740),my(39.7835);nx=math.ceil((mx(-86.1425)-X0)/(P*S));ny=math.ceil((Y1-my(39.7565))/(P*S))
if __name__=='__main__':
    H=np.zeros((ny*S,nx*S),'f4');C=np.zeros((ny*S,nx*S,3),'u1');print(nx,ny,flush=True)
    def go(a):
        j,i=a;b=(X0+j*S*P,Y1-(i+1)*S*P,X0+(j+1)*S*P,Y1-i*S*P);k=dict(pixelType='F32',interpolation='RSP_BilinearInterpolation')
        s=ras.get('Indiana_2025_LeafOn_DSM',b,'tiff',S,**k)[0];g=ras.get('Indiana_2026_DEM',b,'tiff',S,**k)[0];c=ras.get('Indiana_2026_Imagery',b,'jpg',S,compressionQuality=90)[:3]
        H[i*S:i*S+S,j*S:j*S+S]=(s-g)*.3048;C[i*S:i*S+S,j*S:j*S+S]=c.transpose(1,2,0)
    with ThreadPoolExecutor(5) as ex:list(ex.map(go,[(j,i) for j in range(nx) for i in range(ny)]))
    np.save('hiH.npy',H);np.save('hiC.npy',C);print(H.shape,np.nanmax(H))
