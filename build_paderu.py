"""Builds Paderu.blend.  Run:  blender -b --factory-startup -P build_paderu.py
Real: footprints, roads, rivers, elevation, shop coordinates.  Estimated: heights, colours, individual trees."""
import bpy, sys, os, math, random, time
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import geo
from geo import inside, segd, polyd
T0=time.time(); log=lambda *a: print("[%5.1fs]"%(time.time()-T0),*a,flush=True)
random.seed(7); rng=np.random.default_rng(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene

# ---------- helpers ----------
def coll(name,parent=None):
    c=bpy.data.collections.new(name); (parent or sc.collection).children.link(c); return c
C={n:coll(n) for n in ("Terrain","Roads","Water","Buildings","Shops","Shop name labels","Trees","Cameras & light")}
def lin(h):
    v=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in v)+(1.0,)
def obj(name,me,c,mats=()):
    o=bpy.data.objects.new(name,me); c.objects.link(o)
    for m in mats: me.materials.append(m)
    return o
class NT:
    def __init__(s,name,rough=.8,metal=0):
        s.m=bpy.data.materials.new(name)
        try: s.m.use_nodes=True
        except Exception: pass
        s.t=s.m.node_tree; s.b=next(n for n in s.t.nodes if n.type=="BSDF_PRINCIPLED")
        s.b.inputs["Roughness"].default_value=rough; s.b.inputs["Metallic"].default_value=metal
    def n(s,ty,**k):
        x=s.t.nodes.new(ty)
        for a,b in k.items(): setattr(x,a,b)
        return x
    def l(s,a,b): s.t.links.new(a,b)
    def math(s,op,a,b=0.0):
        x=s.n("ShaderNodeMath",operation=op)
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)): x.inputs[i].default_value=v
            else: s.l(v,x.inputs[i])
        return x.outputs[0]
    def mix(s,f,a,b,blend="MIX"):
        x=s.n("ShaderNodeMix",data_type="RGBA",blend_type=blend)
        for i,v in ((0,f),(6,a),(7,b)):
            if isinstance(v,(int,float,tuple)): x.inputs[i].default_value=v
            else: s.l(v,x.inputs[i])
        return x.outputs[2]
    def attr(s,name): return s.n("ShaderNodeAttribute",attribute_name=name)
    def noise(s,scale,detail=3):
        x=s.n("ShaderNodeTexNoise"); x.inputs["Scale"].default_value=scale; x.inputs["Detail"].default_value=detail
        s.l(s.n("ShaderNodeNewGeometry").outputs["Position"],x.inputs["Vector"])
        return x.outputs[0]
def flat(name,h,rough=.8,metal=0,emit=0):
    m=NT(name,rough,metal); m.b.inputs["Base Color"].default_value=lin(h); m.m.diffuse_color=lin(h)
    if emit: m.b.inputs["Emission Color"].default_value=lin(h); m.b.inputs["Emission Strength"].default_value=emit
    return m.m

# ---------- terrain ----------
z=np.load(os.path.join(geo.DATA,"terrain.npz")); HR,tx0,ty0,TN=z["H"],int(z["x0"]),int(z["y0"]),2**int(z["z"])
def blur(a,r):
    k=np.exp(-np.arange(-3*r,3*r+1)**2/(2*r*r)); k/=k.sum()
    p=np.pad(a,3*r,mode="edge")
    p=np.apply_along_axis(np.convolve,0,p,k,"valid"); return np.apply_along_axis(np.convolve,1,p,k,"valid")
HR=blur(HR,2)
(X0,Y0),(X1,Y1)=geo.xy(18.060,82.640),geo.xy(18.110,82.700)
G=12.0; NX,NY=int((X1-X0)/G)+1,int((Y1-Y0)/G)+1
gx=X0+np.arange(NX)*G; gy=Y0+np.arange(NY)*G
lon=geo.LON0+gx/geo.KX; lat=geo.LAT0+gy/geo.KY
px=((lon+180)/360*TN-tx0)*256-.5; py=((1-np.arcsinh(np.tan(np.radians(lat)))/math.pi)/2*TN-ty0)*256-.5
ix,iy=px.astype(int),py.astype(int); fx,fy=(px-ix)[None,:],(py-iy)[:,None]
S=lambda a,b: HR[np.ix_(iy+a,ix+b)]
Z=(S(0,0)*(1-fx)+S(0,1)*fx)*(1-fy)+(S(1,0)*(1-fx)+S(1,1)*fx)*fy
ZB=float(Z[int(-Y0/G),int(-X0/G)]); Z=Z-ZB                      # town centre = 0
def hgt(x,y):
    """Exact height on the terrain triangles (diagonal from (0,0) to (1,1))."""
    x=np.asarray(x,float); y=np.asarray(y,float)
    u=np.clip((x-X0)/G,0,NX-1.001); v=np.clip((y-Y0)/G,0,NY-1.001); i=u.astype(int); j=v.astype(int); a=u-i; b=v-j
    z00,z10,z01,z11=Z[j,i],Z[j,i+1],Z[j+1,i],Z[j+1,i+1]
    return np.where(a>=b, z00+a*(z10-z00)+b*(z11-z10), z00+b*(z01-z00)+a*(z11-z01))
def inpoly(xs,ys,p):
    r=np.zeros(xs.shape,bool); p=np.array(p); bx=(xs>=p[:,0].min())&(xs<=p[:,0].max())&(ys>=p[:,1].min())&(ys<=p[:,1].max())
    x,y=xs[bx],ys[bx]; c=np.zeros(x.shape,bool)
    for (x1,y1),(x2,y2) in zip(p,np.roll(p,-1,0)):
        if y1!=y2: c^=((y1>y)!=(y2>y))&(x<(x2-x1)*(y-y1)/(y2-y1)+x1)
    r[bx]=c; return r
nodes,ntags,W,R=geo.osm(); B=geo.buildings(); SH,MISSING=geo.shops()
area=lambda k,v:[p for p,t in W.values() if t.get(k)==v and len(p)>3]
GX,GY=np.meshgrid(gx,gy); dzy,dzx=np.gradient(Z,G); SLOPE=np.degrees(np.arctan(np.hypot(dzx,dzy)))
def anyin(xs,ys,ps):
    r=np.zeros(xs.shape,bool)
    for p in ps: r|=inpoly(xs,ys,p)
    return r
WOOD=anyin(GX,GY,area("natural","wood")); FARM=anyin(GX,GY,area("landuse","farmland"))
SCR=anyin(GX,GY,area("natural","scrub")); TOWN=anyin(GX,GY,area("landuse","residential")+area("landuse","commercial")+area("landuse","industrial"))
HILL=(SLOPE>13)&~WOOD&~FARM&~TOWN
col=np.tile(np.array(lin("8a9a55")),(NY,NX,1))
for m,h in ((FARM,"93a557"),(HILL,"5d7a3c"),(SCR,"7d8a4a"),(WOOD,"3f6330"),(TOWN,"958a62")): col[m]=lin(h)
for c in range(3): col[...,c]=blur(col[...,c],1)
farm=blur((FARM&~TOWN&(SLOPE<9)).astype(float),1)
me=bpy.data.meshes.new("Terrain"); idx=np.arange(NX*NY).reshape(NY,NX); a,b,c,d=idx[:-1,:-1].ravel(),idx[:-1,1:].ravel(),idx[1:,1:].ravel(),idx[1:,:-1].ravel()
me.from_pydata(np.stack([GX,GY,Z],-1).reshape(-1,3).tolist(),[],np.concatenate([np.stack([a,b,c],1),np.stack([a,c,d],1)]).tolist())
at=me.color_attributes.new("Col","FLOAT_COLOR","POINT"); at.data.foreach_set("color",col.reshape(-1).astype(np.float32))
at=me.attributes.new("farm","FLOAT","POINT"); at.data.foreach_set("value",farm.ravel().astype(np.float32))
me.shade_smooth()
g=NT("Ground",.95); cc=g.attr("Col").outputs["Color"]
v=g.n("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value=.03; mp=g.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value=(1,1.6,0)
g.l(g.n("ShaderNodeNewGeometry").outputs["Position"],mp.inputs["Vector"]); g.l(mp.outputs[0],v.inputs["Vector"])
sep=g.n("ShaderNodeSeparateColor"); g.l(v.outputs["Color"],sep.inputs[0])
rp=g.n("ShaderNodeValToRGB"); e=rp.color_ramp.elements; e[0].color=lin("6f8f3c"); e[1].color=lin("b3a463")
for p,h in ((.35,"86a347"),(.6,"a5b05a"),(.8,"7a6a48")): e.new(p).color=lin(h)
g.l(sep.outputs[0],rp.inputs[0])
cc=g.mix(g.math("MULTIPLY",g.attr("farm").outputs["Fac"],.8),cc,rp.outputs[0])
n1=g.math("ADD",g.math("MULTIPLY",g.noise(.035,6),.7),g.math("MULTIPLY",g.noise(.6,4),.5))
g.l(g.mix(.75,cc,g.mix(n1,(.35,.35,.32,1),(1.5,1.5,1.4,1)),"MULTIPLY"),g.b.inputs["Base Color"])
obj("Terrain (real elevation)",me,C["Terrain"],[g.m]); log("terrain",NX,NY)

# ---------- occupancy raster (keeps trees off roads and buildings) ----------
OG=2.0; OCC=np.zeros((int((Y1-Y0)/OG)+2,int((X1-X0)/OG)+2),bool)
def stamp(x,y,r):
    i0,i1=int((x-r-X0)/OG),int((x+r-X0)/OG)+1; j0,j1=int((y-r-Y0)/OG),int((y+r-Y0)/OG)+1
    if i1>0 and j1>0: OCC[max(j0,0):j1,max(i0,0):i1]=True

# ---------- roads & water ----------
RW=dict(trunk=(8.5,5),primary=(8,4),secondary=(7.5,3),tertiary=(6,2),unclassified=(4.5,1),residential=(4,1),service=(3.5,1),services=(3.5,1),path=(1.5,0),footway=(1.5,0),track=(2.5,0))
def resample(p,st):
    o=[p[0]]
    for a,b in zip(p,p[1:]):
        L=math.hypot(b[0]-a[0],b[1]-a[1]); n=max(1,math.ceil(L/st))
        if L>.05: o+=[(a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n) for i in range(1,n+1)]
    return np.array(o)
def clip(p):
    run=[]
    for q in p:
        if X0+8<q[0]<X1-8 and Y0+8<q[1]<Y1-8: run.append(q)
        else:
            if len(run)>1: yield np.array(run)
            run=[]
    if len(run)>1: yield np.array(run)
class Rib:
    def __init__(s): s.v=[];s.f=[];s.uv=[];s.n=0
    def add(s,p,w,dz,off=0.0):
        t=np.gradient(p,axis=0); t/=np.maximum(np.hypot(t[:,0],t[:,1]),1e-6)[:,None]; nr=np.stack([-t[:,1],t[:,0]],1)
        L=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(p,axis=0).T))]); k=len(p)
        for q in (-.5,0,.5):
            e=p+nr*(q*w+off); s.v.append(np.stack([e[:,0],e[:,1],hgt(e[:,0],e[:,1])+dz],1)); s.uv.append(np.stack([np.full(k,(q+.5)*w),L],1))
        for c in (0,1):
            i=np.arange(k-1)+s.n+c*k; s.f.append(np.stack([i+k,i,i+1,i+k+1],1)[:,::-1])
        s.n+=3*k
    def make(s,name,c,m):
        if not s.n: return
        me=bpy.data.meshes.new(name); V=np.concatenate(s.v); F=np.concatenate(s.f); UV=np.concatenate(s.uv)
        a,b,d=V[F[0][0]],V[F[0][1]],V[F[0][2]]
        if np.cross(b-a,d-a)[2]<0: F=F[:,::-1]
        me.from_pydata(V.tolist(),[],F.tolist()); me.uv_layers.new(name="UVMap").data.foreach_set("uv",UV[F.ravel()].ravel().astype(np.float32))
        me.shade_smooth(); return obj(name,me,c,[m])
def surf(name,h,rough,amt):
    m=NT(name,rough); m.l(m.mix(amt,lin(h),m.mix(m.noise(.5,6),(.45,.45,.45,1),(1.5,1.5,1.5,1)),"MULTIPLY"),m.b.inputs["Base Color"]); return m.m
M_as,M_cc,M_di=surf("Asphalt","56565a",.85,.5),surf("Concrete road","a8a297",.9,.6),surf("Dirt","9c7f58",1,.7)
M_wh,M_ye=flat("Road paint white","e8e8e0",.6),flat("Road paint yellow","e2b437",.6)
# OSM road lines and satellite footprints disagree by a few metres: slide roads into the real gap between buildings.
ES=np.concatenate([resample(b["p"]+b["p"][:1],1.5) for b in B])
MP=np.concatenate([q for p,t in W.values() if RW.get(t.get("highway"),(0,0))[1]>=3 and len(p)>1 for q in clip(resample(p,4))])
MT=np.concatenate([np.gradient(q,axis=0) for p,t in W.values() if RW.get(t.get("highway"),(0,0))[1]>=3 and len(p)>1 for q in clip(resample(p,4))])
MT/=np.maximum(np.hypot(MT[:,0],MT[:,1]),1e-6)[:,None]; MN=np.stack([-MT[:,1],MT[:,0]],1); SV=np.zeros_like(MP); cs=np.arange(-7,7.1,.5)
from mathutils.kdtree import KDTree
def tree_of(P):
    k=KDTree(len(P))
    for i,(x,y) in enumerate(P.tolist()): k.insert((x,y,0),i)
    k.balance(); return k
KE,KM=tree_of(ES),tree_of(MP); hits=lambda k,q,r:[i for _,i,_ in k.find_range((float(q[0]),float(q[1]),0),r)]
def gap(P): return np.array([min(14,KE.find((float(q[0]),float(q[1]),0))[2]) for q in P])
for i,q in enumerate(MP):
    d=ES[hits(KE,q,16)]-q
    if len(d)==0: continue
    al,la=d@MT[i],d@MN[i]; la=la[abs(al)<5]
    if len(la): SV[i]=MN[i]*cs[np.argmax([min(abs(la-c).min(),7)-.12*abs(c) for c in cs])]
def field(P):
    o=np.zeros_like(P)
    for i,q in enumerate(P):
        m=hits(KM,q,75)
        if not m: continue
        d2=((MP[m]-q)**2).sum(1); wt=np.exp(-d2/(2*14**2)); f=math.exp(-d2.min()/(2*30**2))
        if wt.sum()>1e-6: o[i]=(SV[m]*wt[:,None]).sum(0)/wt.sum()*f
    return P+o
g0,g1_=gap(MP),gap(field(MP)); log("main road points closer than 4.5 m to a building: before",int((g0<4.5).sum()),"after",int((g1_<4.5).sum()),"of",len(MP))
main,small,dirt,shoulder,dash,edge=Rib(),Rib(),Rib(),Rib(),Rib(),Rib(); ROADS=[]
for p,t in W.values():
    h=t.get("highway")
    if h not in RW or len(p)<2 or t.get("area")=="yes": continue
    w,r=RW[h]
    for q in clip(resample(p,4)):
        q=field(q)
        if r: ROADS.append((q,r,t.get("name") or t.get("ref") or h))
        for x,y in q[::1]: stamp(x,y,w/2+2)
        if r>=2:
            main.add(q,w,.24+.03*r); shoulder.add(q,w+3,.14)
            if r>=3:
                for s in (-1,1): edge.add(q,.14,.28+.03*r,s*(w/2-.35))
                for i in range(0,len(q)-1,3): dash.add(q[i:i+2],.16,.28+.03*r)
        elif r: small.add(q,w,.2)
        else: dirt.add(q,w,.17)
main.make("Main roads (NH516E, SH)",C["Roads"],M_as); small.make("Town streets",C["Roads"],M_cc); dirt.make("Footpaths",C["Roads"],M_di)
shoulder.make("Road shoulders",C["Roads"],M_di); dash.make("Centre line",C["Roads"],M_ye); edge.make("Edge lines",C["Roads"],M_wh)
wa=NT("Water",.08); wa.b.inputs["Base Color"].default_value=lin("3f6f78"); wat=Rib()
for p,t in W.values():
    if t.get("waterway") in("river","stream") and len(p)>1:
        w=11 if t["waterway"]=="river" else 4
        for q in clip(resample(p,5)):
            wat.add(q,w,.18)
            for x,y in q: stamp(x,y,w/2+1)
wat.make("Rivers and streams",C["Water"],wa.m); log("roads",len(ROADS))
RP=np.concatenate([q for q,_,_ in ROADS]); RR=np.concatenate([np.full(len(q),r) for q,r,_ in ROADS]); BIG=RP[RR>=3]
near=lambda P,x,y:(lambda d:(float(np.sqrt(d.min())),P[d.argmin()]))((P[:,0]-x)**2+(P[:,1]-y)**2)

# ---------- buildings ----------
FL=3.1
walls=[lin(h) for h in "e9dcc0 f0e7d6 d9c7a2 e8c9a0 cfe0d8 b9d3dc f2d7c4 e6b8a2 d8d8d2 c9d6a9 f4e3a1 dcb7c4 c8b8d8 bfae95 e2e6e8 9fc3b4".split()]
roofs=[lin(h) for h in "a9a59c b8b3a8 98958e c2bdb0".split()]; tins=[lin(h) for h in "9a4a35 a8593c 7b8790 5f7f95 8d5038 a3abb0".split()]
bv,bf,bc,bu,bm=[],[],[],[],[]
def face(vs,c,uv,m): i=len(bv); bv.extend(vs); bf.append(list(range(i,i+len(vs)))); bc.extend([c]*len(vs)); bu.extend(uv); bm.append(m)
def block(p,zb,zt,cw,cr,fl,par=.8,win=True):
    for i in range(len(p)):
        a,b=p[i],p[(i+1)%len(p)]; L=math.hypot(b[0]-a[0],b[1]-a[1]); n=round(L/3) if (win and L>2.2) else 0; n=max(1,n) if (win and L>2.2) else 0
        g0=zt-fl*FL; v0,v1=(zb-g0)/FL,(zt+par-g0)/FL
        face([(*a,zb),(*b,zb),(*b,zt+par),(*a,zt+par)],cw,[(0,v0),(n,v0),(n,v1),(0,v1)],0)
    face([(*q,zt) for q in p],cr,[(0,0)]*len(p),1)
tanks=[]
SHC=[lin(h) for h in "7f8b92 5d7f9c 6f8f7a 8b8f94 a08d6c 4f6f8f".split()]; AWC=[lin(h) for h in "2f6fa8 b5482f 3f8a5a c9922e 8f9aa0 7a4fa0".split()]
def shutters(p,zg):
    for i in range(len(p)):
        a,b=p[i],p[(i+1)%len(p)]; L=math.dist(a,b)
        if L<3: continue
        t=((b[0]-a[0])/L,(b[1]-a[1])/L); n=(t[1],-t[0]); m=((a[0]+b[0])/2,(a[1]+b[1])/2); d,q=near(BIG,*m); v=(q[0]-m[0],q[1]-m[1])
        if d>17 or (v[0]*n[0]+v[1]*n[1])<.6*d: continue
        k=max(1,round(L/3.3)); w=L/k; ac=random.choice(AWC)
        for j in range(k):
            Q=lambda f,o,z_:(a[0]+t[0]*w*(j+f)+n[0]*o,a[1]+t[1]*w*(j+f)+n[1]*o,z_)
            face([Q(.05,.05,zg),Q(.95,.05,zg),Q(.95,.05,zg+2.45),Q(.05,.05,zg+2.45)],random.choice(SHC),[(0,0),(1,0),(1,2.45),(0,2.45)],3)
            if random.random()<.7: face([Q(.02,1.3,zg+2.4),Q(.98,1.3,zg+2.4),Q(.98,.04,zg+2.8),Q(.02,.04,zg+2.8)],ac if random.random()<.6 else random.choice(AWC),[(0,0)]*4,2)
for b in B:
    p=b["p"]; cx,cy=np.mean(p,0); b["c"]=(cx,cy)
    if not(X0+20<cx<X1-20 and Y0+20<cy<Y1-20): b["skip"]=1; continue
    h=hgt([q[0] for q in p],[q[1] for q in p]); lo,hi=float(h.min()),float(h.max())
    dm=near(BIG,cx,cy)[0]; A=b["a"]
    if A<45: fl=1
    elif dm<45: fl=random.choice((1,2,2,3,3) if A<250 else (2,2,3,3,4))
    elif A>110: fl=random.choice((1,1,2,2,3))
    else: fl=random.choice((1,1,1,2))
    if b["k"]=="school" or A>700: fl=min(fl,2)
    if b.get("rf"): fl=b["rf"]
    b.update(fl=fl,z=hi,top=hi+.3+fl*FL); cw=random.choice(walls)
    for q in p: stamp(q[0],q[1],2)
    r=max(2,math.sqrt(A)/2); stamp(cx,cy,r)
    if len(p)==4 and fl==1 and A<130 and random.random()<.6:                       # pitched tin / tile roof
        cr=random.choice(tins); zt=hi+2.9; block(p,lo-.5,zt,cw,cr,1,0)
        L=[math.dist(p[i],p[(i+1)%4]) for i in range(4)]; q=p if L[0]+L[2]>=L[1]+L[3] else p[1:]+p[:1]
        o=[(x+(x-cx)*.09,y+(y-cy)*.09) for x,y in q]; m1=((o[1][0]+o[2][0])/2,(o[1][1]+o[2][1])/2); m2=((o[3][0]+o[0][0])/2,(o[3][1]+o[0][1])/2)
        rz=zt+.28*min(L[1],L[0])+.2; Q=lambda k:(*o[k],zt-.1)
        for f in ([Q(0),Q(1),(*m1,rz),(*m2,rz)],[Q(2),Q(3),(*m2,rz),(*m1,rz)],[Q(1),Q(2),(*m1,rz)],[Q(3),Q(0),(*m2,rz)]): face(f,cr,[(0,0)]*len(f),2)
        b["top"]=rz
    else:
        block(p,lo-.5,b["top"],cw,random.choice(roofs),fl)
        if dm<30 and A>25: shutters(p,hi)
        if A>70 and random.random()<.55:
            k=random.randrange(len(p)); tanks.append((p[k][0]*.6+cx*.4,p[k][1]*.6+cy*.4,b["top"]))
        if A>120 and fl>1 and random.random()<.6:                                  # stair-head room
            block([(cx+(x-cx)*.3,cy+(y-cy)*.3) for x,y in p],b["top"],b["top"]+2.4,cw,roofs[0],1,0,False)
for x,y,zt in tanks:
    r,hh=.65,1.5; ring=[(x+r*math.cos(i*math.pi/4),y+r*math.sin(i*math.pi/4)) for i in range(8)]; block(ring,zt,zt+hh,(.012,.012,.014,1),(.02,.02,.02,1),1,0,False)
me=bpy.data.meshes.new("Buildings"); me.from_pydata(bv,[],bf)
me.color_attributes.new("Col","FLOAT_COLOR","CORNER").data.foreach_set("color",np.array(bc,np.float32).ravel())
me.uv_layers.new(name="UVMap").data.foreach_set("uv",np.array(bu,np.float32).ravel()); me.polygons.foreach_set("material_index",bm)
w=NT("Walls with windows",.85); uv=w.n("ShaderNodeSeparateXYZ"); w.l(w.n("ShaderNodeUVMap",uv_map="UVMap").outputs[0],uv.inputs[0]); u_,v_=uv.outputs[0],uv.outputs[1]
fu,fv=w.math("FRACT",u_),w.math("FRACT",v_); gt=lambda a,b:w.math("GREATER_THAN",a,b); lt=lambda a,b:w.math("LESS_THAN",a,b); mul=lambda *k:k[0] if len(k)==1 else w.math("MULTIPLY",k[0],mul(*k[1:]))
winm=mul(gt(fu,.3),lt(fu,.7),gt(fv,.33),lt(fv,.74),gt(v_,0.0)); frm=mul(gt(fu,.26),lt(fu,.74),gt(fv,.29),lt(fv,.78),gt(v_,0.0)); band=mul(lt(fv,.05),gt(v_,.5))
bcol=w.mix(.7,w.attr("Col").outputs["Color"],w.mix(w.noise(.35,6),(.55,.52,.48,1),(1.3,1.3,1.3,1)),"MULTIPLY")
bcol=w.mix(w.math("MULTIPLY",band,.45),bcol,lin("6d675c")); bcol=w.mix(w.math("MULTIPLY",frm,.8),bcol,lin("efece2")); bcol=w.mix(winm,bcol,lin("26323a"))
w.l(bcol,w.b.inputs["Base Color"]); w.l(w.math("SUBTRACT",.85,w.math("MULTIPLY",winm,.7)),w.b.inputs["Roughness"])
r1=NT("Flat roof",.95); r1.l(r1.mix(.8,r1.attr("Col").outputs["Color"],r1.mix(r1.noise(.5,6),(.4,.4,.38,1),(1.4,1.4,1.4,1)),"MULTIPLY"),r1.b.inputs["Base Color"])
r2=NT("Tin and tile roof",.55); r2.l(r2.mix(.6,r2.attr("Col").outputs["Color"],r2.mix(r2.noise(.8,5),(.5,.45,.4,1),(1.3,1.3,1.3,1)),"MULTIPLY"),r2.b.inputs["Base Color"])
r3=NT("Shutters",.45,.3); uu=r3.n("ShaderNodeSeparateXYZ"); r3.l(r3.n("ShaderNodeUVMap",uv_map="UVMap").outputs[0],uu.inputs[0])
r3.l(r3.mix(r3.math("GREATER_THAN",r3.math("FRACT",r3.math("MULTIPLY",uu.outputs[1],7.0)),.72),r3.attr("Col").outputs["Color"],(.05,.055,.06,1)),r3.b.inputs["Base Color"])
obj("Buildings (real footprints)",me,C["Buildings"],[w.m,r1.m,r2.m,r3.m]); live=[b for b in B if "skip" not in b]; log("buildings",len(live))

# ---------- shops ----------
font=bpy.data.fonts.load(r"C:\Windows\Fonts\arialbd.ttf")
def style(k):
    for ks,v in ((("mobiles","electronics"),("6a1fb0","ffffff")),(("restaurant","party"),("b3261e","fff3c4")),(("pharmacy","dentist","clinic","health","hospital"),("0b7a4b","ffffff")),
        (("fuel","gas"),("0d3f8f","ffd400")),(("bank","atm","financial"),("123a75","ffffff")),(("lodg",),("8a4b08","fff3c4")),(("school","college"),("1d5c63","ffffff")),
        (("worship","religious"),("c4560a","fff3c4")),(("shop","hardware","book"),("d08a00","1a1a1a"))):
        if any(x in k for x in ks): return v
    return ("34495e","ffffff")
_m={}
def fm(h,rough=.5,emit=0): return _m.setdefault((h,rough,emit),None) or _m.__setitem__((h,rough,emit),flat("Paint #"+h+(" lit" if emit else ""),h,rough,0,emit)) or _m[(h,rough,emit)]
def box(name,o,tx,nx,size,mat,cl,z0):
    """Box with its base centre at o, width along tx, depth along nx."""
    w,d,h=size; P=[(o[0]+tx[0]*a*w/2+nx[0]*b*d/2,o[1]+tx[1]*a*w/2+nx[1]*b*d/2,z0+c*h) for c in(0,1) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]
    me=bpy.data.meshes.new(name); me.from_pydata(P,[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]); me.validate(); me.update()
    import bmesh; bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free()
    return obj(name,me,cl,[mat])
def text(name,body,cl,mat):
    cu=bpy.data.curves.new(name,"FONT"); cu.body=body; cu.font=font; cu.align_x="CENTER"; cu.align_y="CENTER"; cu.size=1; cu.resolution_u=3; cu.extrude=.015
    return obj(name,cu,cl,[mat])
from mathutils import Matrix, Vector
signs=[]; used=[]; stand=0
def front(s,a,b,zg,fuel=False):
    """Signboard, awning and shutter on the wall a-b (outward normal to the right of a->b)."""
    L=math.dist(a,b); t=((b[0]-a[0])/L,(b[1]-a[1])/L); n=(t[1],-t[0]); bg,fg=style(s["k"])
    w=min(L*.96,max(3.2,len(s["n"])*.34)); _,q=segd(*s["c"],a,b); k=(q[0]-a[0])*t[0]+(q[1]-a[1])*t[1]; k=min(max(k,w/2),L-w/2)
    stamp(q[0]+n[0]*5,q[1]+n[1]*5,5); stamp(q[0]+n[0]*11,q[1]+n[1]*11,4); lv=0
    while any(math.dist((a[0]+t[0]*k,a[1]+t[1]*k),u[:2])<(w+u[2])/2 and u[3]==lv for u in used): lv+=1
    c=(a[0]+t[0]*k,a[1]+t[1]*k); used.append((*c,w,lv)); zs=zg+2.75+lv*1.05; P=lambda d:(c[0]+n[0]*d,c[1]+n[1]*d); nm=s["n"]
    if lv==0:
        sw=min(w*.9,L*.9); box("Shutter - "+nm,P(.06),t,n,(sw,.12,2.4),fm("8c959b",.4),C["Shops"],zg); box("Awning - "+nm,P(.7),t,n,(w,1.4,.1),fm(bg,.6),C["Shops"],zg+2.55)
    bd=box("Board - "+nm,P(.16 if lv else .3),t,n,(w,.16,.95),fm(bg,.45,.25),C["Shops"],zs)
    tx=text("Sign - "+nm,nm,C["Shops"],fm(fg,.5,.6)); o=P((.16 if lv else .3)+.1)
    M=Matrix(((t[0],0,n[0],o[0]),(t[1],0,n[1],o[1]),(0,1,0,zs+.47),(0,0,0,1))); signs.append((tx,M,w*.92,.62))
def nroad(x,y): return near(RP,x,y)[1]
for s in SH:
    x,y=s["c"]
    if s["area"] or not(X0+30<x<X1-30 and Y0+30<y<Y1-30): s["z"]=float(hgt(x,y)); s["top"]=s["z"]+10; continue
    cand=[(polyd(x,y,b["p"]),i) for i,b in enumerate(live) if abs(b["c"][0]-x)<70 and abs(b["c"][1]-y)<70]; d,i=min(cand) if cand else (99,0); q=nroad(x,y)
    if d<=9:
        b=live[i]; p=b["p"]; best=None
        for j in range(len(p)):
            a_,b_=p[j],p[(j+1)%len(p)]; L=math.dist(a_,b_)
            if L<2.4: continue
            n=((b_[1]-a_[1])/L,-(b_[0]-a_[0])/L); m=((a_[0]+b_[0])/2,(a_[1]+b_[1])/2); v=(q[0]-m[0],q[1]-m[1]); dv=math.hypot(*v) or 1
            sc_=segd(q[0],q[1],a_,b_)[0]-6*(n[0]*v[0]+n[1]*v[1])/dv+.3*segd(x,y,a_,b_)[0]
            sc_+=sum(12 for f_ in (2.5,6) if any(inside(m[0]+n[0]*f_,m[1]+n[1]*f_,live[k_]["p"]) for _,k_ in cand if k_!=i))
            if best is None or sc_<best[0]: best=(sc_,a_,b_)
        if best: front(s,best[1],best[2],b["z"]+.1); s["top"]=b["top"]; s["host"]="real building"; e_=min((segd(x,y,p[j-1],p[j]) for j in range(len(p))),key=lambda r_:r_[0])[1]; s["pole"]=(x,y) if d==0 else (e_[0]*.75+b["c"][0]*.25,e_[1]*.75+b["c"][1]*.25)
    if "top" not in s:                                                                     # stand-in at the exact point
        stand+=1; s["host"]="stand-in"; v=(q[0]-x,q[1]-y); dv=math.hypot(*v) or 1; n=(v[0]/dv,v[1]/dv); t=(-n[1],n[0]); w=max(4.5,min(9,len(s["n"])*.34)); dp=4.5; zg=float(hgt(x,y)); bg,_=style(s["k"])
        if dv<10: x,y=q[0]-n[0]*10,q[1]-n[1]*10; zg=float(hgt(x,y))                        # keep it off the carriageway
        if "gas" in s["k"] or "fuel" in s["k"]:
            box("Canopy - "+s["n"],(x,y),t,n,(12,8,.7),fm(bg,.4),C["Shops"],zg+5)
            for i_ in(-1,1):
                box("Pillar - "+s["n"],(x+t[0]*4*i_,y+t[1]*4*i_),t,n,(.4,.4,5.1),fm("dddddd"),C["Shops"],zg-.1); box("Pump - "+s["n"],(x+t[0]*2*i_,y+t[1]*2*i_),t,n,(.9,.6,1.7),fm("c8102e"),C["Shops"],zg)
        box("Shop - "+s["n"],(x-n[0]*(8 if "gas" in s["k"] else 0),y-n[1]*(8 if "gas" in s["k"] else 0)),t,n,(w,dp,4.2),fm("e6dcc6",.85),C["Shops"],zg-.3)
        o=(x-n[0]*(8 if "gas" in s["k"] else 0),y-n[1]*(8 if "gas" in s["k"] else 0)); f=(o[0]+n[0]*dp/2,o[1]+n[1]*dp/2)
        front(s,(f[0]-t[0]*w/2,f[1]-t[1]*w/2),(f[0]+t[0]*w/2,f[1]+t[1]*w/2),zg) if (t[1]*n[0]-t[0]*n[1])>0 else front(s,(f[0]+t[0]*w/2,f[1]+t[1]*w/2),(f[0]-t[0]*w/2,f[1]-t[1]*w/2),zg)
        s["top"]=zg+4; s["pole"]=(x,y); stamp(x,y,6)
    s["z"]=float(hgt(x,y))
bpy.context.view_layer.update()
for tx,M,w,h in signs: k=min(w/max(tx.dimensions.x,.01),h/max(tx.dimensions.y,.01)); tx.matrix_world=M@Matrix.Diagonal((k,k,1,1))
log("shops",len(SH),"stand-ins",stand)

# ---------- cameras ----------
def cam(name,loc,look,lens=35):
    cd=bpy.data.cameras.new(name); cd.lens=lens; cd.clip_start=.5; cd.clip_end=15000; o=obj(name,cd,C["Cameras & light"]); o.location=loc; o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat("-Z","Y").to_euler(); return o
onroad=lambda x,y,h:(lambda q:(q[0],q[1],float(hgt(q[0],q[1]))+h))(near(BIG,x,y)[1])
cam("Cam 1 Town overview",(420,-820,370),(-70,-230,0),35); active=cam("Explore camera",(420,-820,370),(-70,-230,0),35)
cam("Cam 2 Main road shops",onroad(-85,-255,15),onroad(-14,-75,2),30)
cam("Cam 3 RTC bus stand",onroad(-4,-68,3.2),onroad(38,85,3.5),28)
cam("Cam 4 Old bus stand junction",onroad(-250,-690,6),onroad(-420,-722,4),28)
cam("Cam 5 Valley and hills",(1500,-2500,760),(-250,-150,60),32)
def facing(name,shop,dist,side,up,lens,new=False):
    tx,M,w_,h_=next(v for v in signs if v[0].name=="Sign - "+shop); o=M.translation; n=Vector((M[0][2],M[1][2],0)); t=Vector((M[0][0],M[1][0],0)); return cam(name,o+n*dist+t*side+Vector((0,0,up)),o+Vector((0,0,1.0)),lens)
dg=bpy.context.evaluated_depsgraph_get(); dg.update(); clear={}
for tx,M,_,_ in signs:
    o,n=M.translation,Vector((M[0][2],M[1][2],0)); h=sc.ray_cast(dg,o+n*1.3,n,distance=60); clear[tx.name[7:]]=(h[1]-o).length if h[0] else 60
log("signs with under 5 m of open space in front:",[k for k,v in clear.items() if v<5])
kind={q["n"]:q["k"] for q in SH}; mob=sorted((k for k in clear if kind.get(k)=="mobiles"),key=lambda k:-clear[k]); log("mobile shop sight lines",[(k,round(clear[k])) for k in mob])
for i_,k in enumerate(q for q in mob[:2]+["Golden Dew Restaurant","Amaravati Grand"] if q in clear): facing("Cam %d %s"%(6+i_,k),k,min(12,clear[k]-1.5),min(4,clear[k]*.3),.2,26)
sc.camera=active

# ---------- floating name labels (face the camera, readable from any distance) ----------
lv=[]; order=sorted(SH,key=lambda s:(s["k"]!="mobiles",-s["c"][1]))
for s in order:
    x,y=s["c"]
    if not(X0<x<X1 and Y0<y<Y1): continue
    body=s["n"] if len(s["n"])<=34 else s["n"][:32].rstrip(" ,")+"…"; hw=len(body)*1.75; l=0
    while any(L==l and math.hypot(x-a,y-b_)<hw+c_ for a,b_,c_,L in lv): l+=1
    la,lo=geo.ll(x,y); lv.append((x,y,hw,l)); x,y=s.get("pole",(x,y)); s["z"]=s["top"]-.9 if "pole" in s else s["z"]; zt=s["top"]+9+l*9.5; bg,fg=style(s["k"])
    pin=bpy.data.objects.new("Pin - "+s["n"],None); C["Shop name labels"].objects.link(pin); pin.location=(x,y,zt); pin.empty_display_size=.5
    pin["placed_on"]=s.get("host","campus centre"); pin["latitude"],pin["longitude"],pin["category"],pin["source"]=la,lo,s["k"],s["src"]
    box("Pole - "+s["n"],(x,y),(1,0),(0,1),(.16,.16,zt-s["z"]),fm(bg,.6),C["Shop name labels"],s["z"])
    tx=text("Label - "+s["n"],body,C["Shop name labels"],fm(fg,.6,1.0)); tx.data.extrude=0; bb=bpy.data.objects.new("Billboard - "+s["n"],None); C["Shop name labels"].objects.link(bb); bb.parent=pin; bb.empty_display_size=.1; tx.parent=bb; tx.location=(0,0,.6)
    cr=bb.constraints.new("COPY_ROTATION"); cr.target=active
    for ax in range(3):
        d=bb.driver_add("scale",ax).driver; d.type="SCRIPTED"; vr=d.variables.new(); vr.name="d"; vr.type="LOC_DIFF"; vr.targets[0].id=pin; vr.targets[1].id=active; d.expression="min(max(d*0.0095,0.6),6.5)"
    s["lab"]=(tx,bg)
bpy.context.view_layer.update()
for s in order:
    if "lab" not in s: continue
    tx,bg=s["lab"]; w,h=tx.dimensions.x/(tx.matrix_world.to_scale().x or 1)*1.0+.7,1.35
    me=bpy.data.meshes.new("Plate - "+s["n"]); me.from_pydata([(-w/2,-h/2,-.03),(w/2,-h/2,-.03),(w/2,h/2,-.03),(-w/2,h/2,-.03)],[],[(0,1,2,3)])
    o=obj("Plate - "+s["n"],me,C["Shop name labels"],[fm(bg,.6,.8)]); o.parent=tx; o.visible_shadow=False; tx.visible_shadow=False
log("labels",len(lv))

# ---------- trees ----------
import bmesh
protos=bpy.data.collections.new("Tree models"); C["Trees"].children.link(protos)
bark=flat("Bark","5b4634",.95)
def leaf(name,h1,h2):
    m=NT(name,.8); oi=m.n("ShaderNodeObjectInfo"); c=m.mix(oi.outputs["Random"],lin(h1),lin(h2)); m.l(m.mix(.8,c,m.mix(m.noise(1.3,3),(.45,.45,.4,1),(1.6,1.6,1.4,1)),"MULTIPLY"),m.b.inputs["Base Color"]); return m.m
def tree(name,blobs,th,mat,sub=2,cone=None):
    bm=bmesh.new(); bmesh.ops.create_cone(bm,cap_ends=False,segments=6,radius1=.28,radius2=.14,depth=th,matrix=Matrix.Translation((0,0,th/2-.2))); nt=len(bm.faces)
    r=random.Random(name)
    for x,y,zc,rx,rz in blobs:
        vs=bmesh.ops.create_icosphere(bm,subdivisions=sub,radius=1)["verts"]
        for v in vs:
            k=1+r.uniform(-.17,.17); v.co=Vector((x+v.co.x*rx*k,y+v.co.y*rx*k,zc+v.co.z*rz*k))
    for zc,rad,hh in cone or ():
        vs=bmesh.ops.create_cone(bm,cap_ends=True,segments=9,radius1=rad,radius2=.1,depth=hh,matrix=Matrix.Translation((0,0,zc)))["verts"]
        for v in vs: v.co.x*=1+r.uniform(-.15,.15); v.co.y*=1+r.uniform(-.15,.15)
    me=bpy.data.meshes.new(name)
    bm.faces.ensure_lookup_table()
    for i,f in enumerate(bm.faces): f.material_index=0 if i<nt else 1; f.smooth=True
    bm.to_mesh(me); bm.free(); o=obj(name,me,protos,[bark,mat]); o.location=(0,0,0); return o
g1,g2,g3=leaf("Leaves mango","35591f","547a2c"),leaf("Leaves light","5d8434","7f9a45"),leaf("Leaves silver oak","4a6b42","6c8a5a")
tree("0 Mango tree",[(0,0,5.2,3.2,2.5),(1.7,.6,4.5,2.1,1.7),(-1.5,-.9,4.7,2.2,1.8)],4.2,g1)
tree("1 Rain tree",[(0,0,6.6,3.0,1.7),(2.2,-.6,6.0,2.1,1.3),(-1.9,1.2,6.1,2.2,1.3)],5.6,g2)
tree("2 Silver oak",[],9,g3,cone=[(4.6,1.9,4.2),(7.2,1.5,3.8),(9.6,1.0,3.4)])
tree("3 Forest tree",[(0,0,5.0,2.7,3.0)],3.5,g1,1); tree("4 Forest tree light",[(0,0,5.4,2.4,3.3)],3.8,g2,1)
def free(x,y): return ~OCC[((y-Y0)/OG).astype(int),((x-X0)/OG).astype(int)]
def gi(x,y): return ((y-Y0)/G+.5).astype(int).clip(0,NY-1),((x-X0)/G+.5).astype(int).clip(0,NX-1)
def scatter(n): return rng.uniform(X0+5,X1-5,n),rng.uniform(Y0+5,Y1-5,n)
pts=[]
def put(x,y,ty,s0,s1): pts.append(np.stack([x,y,hgt(x,y)-.1,ty,rng.uniform(s0,s1,len(x)),rng.uniform(0,6.283,len(x))],1))
x,y=scatter(150000); j=gi(x,y); keep=free(x,y)&(WOOD[j]|(HILL[j]&(rng.random(len(x))<.55))|(SCR[j]&(rng.random(len(x))<.2))); x,y=x[keep],y[keep]; put(x,y,rng.choice([3,4,3,2],len(x)),1.1,2.0); nf=len(x)
x,y=scatter(80000); j=gi(x,y); keep=free(x,y)&~WOOD[j]&~HILL[j]&((TOWN[j]&(rng.random(len(x))<.8))|(rng.random(len(x))<.07)); x,y=x[keep],y[keep]; put(x,y,rng.choice([0,0,1,2],len(x)),.7,1.25); nt=len(x)
q=BIG[rng.random(len(BIG))<.16]; an=rng.uniform(0,6.283,len(q)); x,y=q[:,0]+np.cos(an)*11,q[:,1]+np.sin(an)*11; keep=free(x,y); put(x[keep],y[keep],rng.choice([0,1,1],keep.sum()),.8,1.3)
P=np.concatenate(pts); log("trees forest",nf,"town/fields",nt,"total",len(P))
me=bpy.data.meshes.new("Tree points"); me.from_pydata(P[:,:3].tolist(),[],[])
me.attributes.new("kind","INT","POINT").data.foreach_set("value",P[:,3].astype(np.int32)); me.attributes.new("size","FLOAT","POINT").data.foreach_set("value",P[:,4].astype(np.float32))
me.attributes.new("turn","FLOAT_VECTOR","POINT").data.foreach_set("vector",np.stack([0*P[:,5],0*P[:,5],P[:,5]],1).astype(np.float32).ravel())
to=obj("Trees",me,C["Trees"]); ng=bpy.data.node_groups.new("Scatter trees","GeometryNodeTree")
ng.interface.new_socket("Geometry",in_out="INPUT",socket_type="NodeSocketGeometry"); ng.interface.new_socket("Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
N=lambda t:ng.nodes.new(t); gin,gout,ins,ci=N("NodeGroupInput"),N("NodeGroupOutput"),N("GeometryNodeInstanceOnPoints"),N("GeometryNodeCollectionInfo")
def na(name,ty): x=N("GeometryNodeInputNamedAttribute"); x.data_type=ty; x.inputs["Name"].default_value=name; return next(o for o in x.outputs if o.enabled and o.name=="Attribute")
ci.inputs["Collection"].default_value=protos; ci.inputs["Separate Children"].default_value=True; ci.inputs["Reset Children"].default_value=True; ins.inputs["Pick Instance"].default_value=True
lk=ng.links.new; lk(gin.outputs[0],ins.inputs["Points"]); lk(ci.outputs[0],ins.inputs["Instance"]); lk(na("kind","INT"),ins.inputs["Instance Index"]); lk(na("size","FLOAT"),ins.inputs["Scale"]); lk(na("turn","FLOAT_VECTOR"),ins.inputs["Rotation"]); lk(ins.outputs[0],gout.inputs[0])
to.modifiers.new("Scatter trees","NODES").node_group=ng
bpy.context.view_layer.update()
for lc in bpy.context.view_layer.layer_collection.children["Trees"].children: lc.exclude=True   # hide the source models

# ---------- light, sky, render ----------
sd=bpy.data.lights.new("Sun","SUN"); sd.energy=4.2; sd.angle=.01; sd.color=(1,.94,.84); so=obj("Sun",sd,C["Cameras & light"]); so.rotation_euler=(math.radians(48),0,math.radians(118))
wd=bpy.data.worlds.new("Sky"); sc.world=wd
try: wd.use_nodes=True
except Exception: pass
nt_=wd.node_tree; bgn=next((n for n in nt_.nodes if n.type=="BACKGROUND"),None) or nt_.nodes.new("ShaderNodeBackground"); out=next((n for n in nt_.nodes if n.type=="OUTPUT_WORLD"),None) or nt_.nodes.new("ShaderNodeOutputWorld"); nt_.links.new(bgn.outputs[0],out.inputs[0])
tc,sx,cr=nt_.nodes.new("ShaderNodeTexCoord"),nt_.nodes.new("ShaderNodeSeparateXYZ"),nt_.nodes.new("ShaderNodeValToRGB"); nt_.links.new(tc.outputs["Generated"],sx.inputs[0]); nt_.links.new(sx.outputs[2],cr.inputs[0]); nt_.links.new(cr.outputs[0],bgn.inputs[0])
e=cr.color_ramp.elements; e[0].position=0; e[0].color=lin("cfdde4"); e[1].position=.6; e[1].color=lin("4f8fcf"); e.new(.12).color=lin("a9cbe4"); bgn.inputs[1].default_value=1.1
sc.render.engine="BLENDER_EEVEE"; sc.render.resolution_x,sc.render.resolution_y=1920,1080; sc.view_settings.view_transform="AgX"
try: sc.view_settings.look="AgX - Medium High Contrast"
except Exception as ex: print("look",ex)
sc.unit_settings.system="METRIC"
sc["credits"]="Map data (c) OpenStreetMap contributors (ODbL); Overture Maps Foundation; Terrain Tiles (Mapzen/AWS)"
nv=0
for scr in bpy.data.screens:
    for ar in scr.areas:
        if ar.type!="VIEW_3D": continue
        sp=ar.spaces.active; sp.clip_start=.3; sp.clip_end=15000; sp.lock_camera=True; sp.shading.type="MATERIAL"; sp.shading.use_scene_lights=True; sp.shading.use_scene_world=True; sp.overlay.show_overlays=False; sp.region_3d.view_perspective="CAMERA"; nv+=1
log("viewports prepared",nv)
font.pack(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(geo.HERE,"Paderu.blend"),compress=True); log("saved")
