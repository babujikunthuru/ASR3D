"""Download AWS Terrarium elevation tiles for Paderu and save one height grid."""
import math, io, os, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__))
Z=14; N=2**Z
fx=lambda lon:(lon+180)/360*N
fy=lambda lat:(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*N
x0,x1=int(fx(82.630)),int(fx(82.710)); y0,y1=int(fy(18.135)),int(fy(18.050))
def get(t):
    x,y=t
    u=f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png"
    d=urllib.request.urlopen(u,timeout=25).read()
    a=np.asarray(Image.open(io.BytesIO(d)).convert("RGB")).astype(np.float64)
    return t,a[...,0]*256+a[...,1]+a[...,2]/256-32768
tiles=[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]
H=np.zeros(((y1-y0+1)*256,(x1-x0+1)*256))
with ThreadPoolExecutor(8) as ex:
    for (x,y),h in ex.map(get,tiles):
        H[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]=h
np.savez_compressed(os.path.join(HERE,"data","terrain.npz"),H=H,x0=x0,y0=y0,z=Z)
def at(lat,lon): return H[int((fy(lat)-y0)*256),int((fx(lon)-x0)*256)]
print(len(tiles),"tiles",H.shape,"min/max",H.min(),H.max(),"town centre",at(18.087,82.668))
