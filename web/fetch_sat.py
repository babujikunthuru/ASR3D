"""Step 1b: Sentinel-2 true colour + NDVI for the town and a wide ring, and coarse far elevation."""
import rasterio,numpy as np,math,io,os,urllib.request
from rasterio.warp import reproject,Resampling,transform
from rasterio.transform import from_origin,from_gcps
from rasterio.control import GroundControlPoint
from rasterio.windows import from_bounds
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__)); D=os.path.join(os.path.dirname(HERE),"data")
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",AWS_NO_SIGN_REQUEST="YES",GDAL_HTTP_TIMEOUT="25",GDAL_HTTP_MAX_RETRY="2")
U="https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/44/Q/%s/2026/12/S2C_44Q%s_20261210_0_L2A/%s.tif"
def grab(a):
    tile,band,bb,res=a
    w,s,e,n=bb; W,H=int((e-w)/res[0]),int((n-s)/res[1]); dt=from_origin(w,n,*res)
    with rasterio.open(U%(tile,tile,band)) as r:
        out=np.zeros((r.count,H,W),np.float32); 
        l,b,ri,t=rasterio.warp.transform_bounds("EPSG:4326",r.crs,*bb); l,b,ri,t=max(l,r.bounds.left),max(b,r.bounds.bottom),min(ri,r.bounds.right),min(t,r.bounds.top)
        if l>=ri or b>=t: return out
        win=from_bounds(l,b,ri,t,r.transform); f=max(1,int(res[0]*105800/r.res[0]/1.0+.01)); sh=(r.count,max(1,int(win.height/f)),max(1,int(win.width/f)))
        d=r.read(window=win,out_shape=sh,resampling=Resampling.average).astype(np.float32); tr=rasterio.windows.transform(win,r.transform)*rasterio.Affine.scale(win.width/sh[2],win.height/sh[1])
        reproject(d,out,src_transform=tr,src_crs=r.crs,dst_transform=dt,dst_crs="EPSG:4326",resampling=Resampling.cubic if f==1 else Resampling.bilinear,src_nodata=0,dst_nodata=0)
    return out
near=(82.640,18.060,82.700,18.1245); far=(82.540,17.975,82.800,18.200); rn=(5/105819,5/110681); rf=(40/105819,40/110681)
jobs=[("PF","TCI",near,rn),("PF","B04",near,rn),("PF","B08",near,rn),("PF","TCI",far,rf),("PE","TCI",far,rf)]
Z=11;N=2**Z
fx=lambda lo:(lo+180)/360*N
fy=lambda la:(1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*N
def tile(t):
    a=np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{t[0]}/{t[1]}.png",timeout=25).read())).convert("RGB")).astype(float); return t,a[...,0]*256+a[...,1]+a[...,2]/256-32768
x0,x1,y0,y1=int(fx(far[0])),int(fx(far[2])),int(fy(far[3])),int(fy(far[1]))
with ThreadPoolExecutor(8) as ex:
    r=list(ex.map(grab,jobs)); H=np.zeros(((y1-y0+1)*256,(x1-x0+1)*256))
    for (x,y),h in ex.map(tile,[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]): H[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]=h
rgb,red,nir,f1,f2=r; ndvi=(nir-red)/np.maximum(nir+red,1); fr=np.where(f1.sum(0)>0,f1,f2)
np.savez_compressed(os.path.join(D,"sat.npz"),rgb=rgb.astype(np.uint8),ndvi=ndvi[0].astype(np.float32),far=fr.astype(np.uint8),near_bb=near,far_bb=far,farH=H,fz=np.array([x0,y0,Z]))
print("near",rgb.shape,"mean",rgb.mean((1,2)),"empty%",(rgb.sum(0)==0).mean()*100,"ndvi pct",np.percentile(ndvi,[5,25,50,75,95]).round(2),"far",fr.shape,"empty%",(fr.sum(0)==0).mean()*100,"farH",H.shape,H.min(),H.max())
Image.fromarray(np.clip(np.moveaxis(rgb,0,2)*1.3,0,255).astype(np.uint8)).save(os.path.join(D,"sat_preview.png"))
