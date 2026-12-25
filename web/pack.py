"""Step 2: turn dumped scene + satellite into compact data.js (base64 blobs)."""
import numpy as np,json,base64,io,os,math
from PIL import Image,ImageFilter
HERE=os.path.dirname(os.path.abspath(__file__)); import sys; sys.path.insert(0,os.path.dirname(HERE)); import geo; D=geo.DATA; OUT=os.path.join(HERE,"src","data_%s.js"%geo.TOWN)
S=json.load(open(os.path.join(D,"web_scene.json"),encoding="utf8")); g=np.load(os.path.join(D,"web_grids.npz")); q=np.load(os.path.join(D,"sat.npz")); rng=np.random.default_rng(3)
X0,Y0=S["X0"],S["Y0"]; b64=lambda a:base64.b64encode(a if isinstance(a,bytes) else a.tobytes()).decode()
bbm=lambda bb:[*geo.xy(bb[1],bb[0]),*geo.xy(bb[3],bb[2])]
def blur(a,r):
    a=np.asarray(a,np.float32); n=max(1,int(3*r+.5)); k=np.exp(-np.arange(-n,n+1)**2/(2*r*r)); k/=k.sum()
    for ax in (0,1):
        p=np.pad(a,[(n,n),(0,0)] if ax==0 else [(0,0),(n,n)],mode="edge"); L=a.shape[ax]
        a=sum(w*(p[i:i+L] if ax==0 else p[:,i:i+L]) for i,w in enumerate(k)).astype(np.float32)
    return a
rgb=q["rgb"].astype(np.float32); nd=q["ndvi"]; _l=rgb.mean(0,keepdims=True); _w=np.clip((_l-105)/50,0,1); rgb=rgb*(1-_w)+_w*_l*np.array([1.08,1.0,.88],np.float32)[:,None,None];  _,H,W=rgb.shape; bb=bbm(q["near_bb"])
# remove roofs from the ground picture: fill building pixels from surrounding open ground
B=Image.new("L",(W,H),0)
from PIL import ImageDraw
dr=ImageDraw.Draw(B); px=lambda p:((p[0]-bb[0])/(bb[2]-bb[0])*W,(bb[3]-p[1])/(bb[3]-bb[1])*H)
for b in S["b"]: dr.polygon([px(p) for p in b["p"]],fill=255)
m=np.asarray(B.filter(ImageFilter.MaxFilter(3)))>0; ok=(~m).astype(np.float32)
bright=rgb.max(0)>150; ok2=ok*(~(bright&(blur(m.astype(np.float32),6)>.15)))
wt=blur(ok2,5)+1e-3; fill=np.stack([blur(c*ok2,5)/wt for c in rgb]); near_town=np.clip(blur(m.astype(np.float32),4)*3,0,1); soil=np.array([104,92,66],np.float32)[:,None,None]
fill=fill*.6+soil*.4; k=np.where(ok2>0,near_town*.55,1.0); k=blur(k,1.2); rgb=rgb*(1-k)+fill*k
def grade(a):
    a=np.clip(a/255,0,1)**.74*1.12; l=a.mean(0,keepdims=True); a=l+(a-l)*.92; return np.clip(a*255,0,255).astype(np.uint8)
def jpg(a,qv):
    f=io.BytesIO(); Image.fromarray(np.moveaxis(a,0,2)).save(f,"JPEG",quality=qv,subsampling=0); return f.getvalue()
sat=jpg(grade(rgb),86); far=jpg(grade(q["far"].astype(np.float32)),84)
# far elevation grid
fb=q["far_bb"]; fm=bbm(fb); nx,ny=150,140; x0,y0,Zm=q["fz"]; N=2**int(Zm); fz=np.zeros((ny,nx)); FH=q["farH"]
for j in range(ny):
    la=fb[1]+(fb[3]-fb[1])*j/(ny-1); v=((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*N-y0)*256
    for i in range(nx):
        u=((fb[0]+(fb[2]-fb[0])*i/(nx-1)+180)/360*N-x0)*256; fz[j,i]=FH[min(int(v),767),min(int(u),767)]
fz=blur(fz,.8)-S["ZB"]
# trees where the satellite sees vegetation
ndb=blur(nd,1); lum=blur(q["rgb"].astype(np.float32).mean(0),1)
OCC=g["OCC"]; TOWN=g["TOWN"]; GNY,GNX=g["Z"].shape; SC=8   # SC: position steps per metre
def cand(st):
    xs,ys=np.meshgrid(np.arange(X0+8,X0+(GNX-1)*24-8,st),np.arange(Y0+8,Y0+(GNY-1)*24-8,st)); x=(xs+rng.uniform(-.48,.48,xs.shape)*st).ravel(); y=(ys+rng.uniform(-.48,.48,ys.shape)*st).ravel()
    i=((x-bb[0])/(bb[2]-bb[0])*W).astype(int).clip(0,W-1); j=((bb[3]-y)/(bb[3]-bb[1])*H).astype(int).clip(0,H-1)
    free=~OCC[((y-Y0)/2).astype(int),((x-X0)/2).astype(int)]; tw=TOWN[((y-Y0)/12).astype(int).clip(0,TOWN.shape[0]-1),((x-X0)/12).astype(int).clip(0,TOWN.shape[1]-1)]
    return x,y,ndb[j,i],lum[j,i],free,tw
T=[]
x,y,n,l,fr,tw=cand(12.0); p=np.clip((n-.66)/.12,0,1)*np.clip((62-l)/18,0,1); k=fr&(rng.random(len(x))<p*.95)&~tw; nf=k.sum(); kd=rng.choice([0,0,1,1,2],k.sum()); T.append((x[k],y[k],kd,rng.uniform(.75,1.35,k.sum())))
x,y,n,l,fr,tw=cand(9.0); p=np.clip((n-.36)/.3,0,1); k=fr&tw&(rng.random(len(x))<p*.75); nt=k.sum(); T.append((x[k],y[k],rng.choice([0,0,0,1,1,2,3,3],k.sum()),rng.uniform(.6,1.1,k.sum())))
x,y,n,l,fr,tw=cand(34.0); k=fr&~tw&(n<.66)&(rng.random(len(x))<.10); T.append((x[k],y[k],rng.choice([0,1,3],k.sum()),rng.uniform(.7,1.2,k.sum())))
tx,ty,tk,ts=[np.concatenate(v) for v in zip(*T)]
pts=np.array([[p[0]-X0,p[1]-Y0] for b in S["b"] for p in b["p"]])
BLOB=dict(z=b64(np.round(g["Z"]*10).astype("<i2")),fz=b64(np.round(fz*10).astype("<i2")),sat="data:image/jpeg;base64,"+b64(sat),fsat="data:image/jpeg;base64,"+b64(far),
 txy=b64(np.round(np.stack([tx-X0,ty-Y0],1)*SC).astype("<u2")),tk=b64(tk.astype("u1")),ts=b64(np.round(ts*100).astype("u1")),
 bxy=b64(np.round(pts*SC).astype("<u2")),bn=b64(np.array([len(b["p"]) for b in S["b"]],"u1")),bf=b64(np.array([b["f"] for b in S["b"]],"u1")),bm=b64(np.array([b["m"] for b in S["b"]],"<u4")),
 bk=b64(np.array([1 if b["k"]=="school" else 0 for b in S["b"]],"u1")))
r1=lambda p:[round(v,1) for q_ in p for v in q_]
META=dict(X0=X0,Y0=Y0,g=24,nx=GNX,ny=GNY,sc=SC,bb=bb,fbb=fm,fnx=nx,fny=ny,lat0=geo.LAT0,lon0=geo.LON0,kx=geo.KX,ky=geo.KY,shops=S["shops"],missing=S["missing"],villages=S["villages"],roads=[dict(r=r["r"],n=r["n"],p=r1(r["p"])) for r in S["roads"]],water=[dict(w=w["w"],p=r1(w["p"])) for w in S["water"]],rw=S["rw"])
open(OUT,"w",encoding="utf8").write("export const M="+json.dumps(META,ensure_ascii=False)+";\nexport const B="+json.dumps(BLOB)+";\n")
print("trees forest",nf,"town",nt,"all",len(tx),"| sat KB",len(sat)//1024,len(far)//1024,"| data.js MB",round(os.path.getsize(OUT)/1e6,2)); Image.open(io.BytesIO(sat)).save(os.path.join(D,"sat_ground.png"))
