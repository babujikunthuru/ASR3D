"""Assemble MakeHuman (CC0) body + clothes + hair into compact skinned people. Output: src/people_data.json"""
import numpy as np,json,os,re,io,base64,glob
from PIL import Image,ImageFilter,ImageEnhance
HERE=os.path.dirname(os.path.abspath(__file__)); D=os.path.join(os.path.dirname(HERE),"data","human"); P=lambda f:os.path.join(D,f)
pk=lambda s:glob.glob(P("pack/"+s))[0]
def obj(f):
    V,T,F,g=[],[],[],"";
    for l in open(f,encoding="utf8",errors="replace"):
        q=l.split()
        if not q: continue
        if q[0]=="v": V.append([float(x) for x in q[1:4]])
        elif q[0]=="vt": T.append([float(x) for x in q[1:3]])
        elif q[0]=="g": g=q[1] if len(q)>1 else ""
        elif q[0]=="f": c=[x.split("/") for x in q[1:]]; F.append((g,[int(x[0])-1 for x in c],[int(x[1])-1 if len(x)>1 and x[1] else 0 for x in c]))
    return np.array(V),np.array(T) if T else np.zeros((1,2)),F
BV,BT,BF=obj(P("base.obj")); sk=json.load(open(P("default.mhskel"))); wt=json.load(open(P("default_weights.mhw")))["weights"]
KEEP=["root","spine03","spine01","neck01","head"]+[b+s for s in(".L",".R") for b in("upperarm01","lowerarm01","wrist","upperleg01","lowerleg01","foot")]
def keep(b):
    while b and b not in KEEP: b=sk["bones"][b]["parent"]
    return KEEP.index(b or "root")
W0=np.zeros((len(BV),len(KEEP)),np.float32)
for b,l in wt.items():
    if b not in sk["bones"]: continue
    k=keep(b)
    for v,w in l: W0[v,k]+=w
W0/=np.maximum(W0.sum(1,keepdims=True),1e-6)
def shape(mix):
    V=BV.copy()
    for f,w in mix.items():
        for l in open(P(f+".target")):
            q=l.split()
            if len(q)==4 and q[0]!="#": V[int(q[0])]+=w*np.array([float(x) for x in q[1:]])
    return V
def clothes(name,V):
    f=pk(f"*__{name}.mhclo"); R,O,S,dele,sec=[],[],{},set(),""
    for l in open(f,encoding="utf8",errors="replace"):
        q=l.split()
        if not q or q[0].startswith("#"): continue
        if q[0] in("x_scale","y_scale","z_scale"): a,b,d=int(q[1]),int(q[2]),float(q[3]); i="xyz".index(q[0][0]); S[i]=abs(V[a][i]-V[b][i])/d; continue
        if q[0]=="verts": sec="v"; continue
        if q[0]=="delete_verts": sec="d"; continue
        if re.match(r"[a-zA-Z]",q[0]): sec=sec if sec!="d" else ""; continue
        if sec=="v":
            if len(q)==1: R.append(([int(q[0])]*3,[1,0,0],[0,0,0]))
            elif len(q)>=9: R.append(([int(x) for x in q[:3]],[float(x) for x in q[3:6]],[float(x) for x in q[6:9]]))
        elif sec=="d":
            i=0
            while i<len(q):
                if i+2<len(q) and q[i+1]=="-": dele|=set(range(int(q[i]),int(q[i+2])+1)); i+=3
                else: dele.add(int(q[i])); i+=1
    I=np.array([r[0] for r in R]); w=np.array([r[1] for r in R]); o=np.array([r[2] for r in R])*np.array([S.get(i,1) for i in range(3)])
    v=(V[I]*w[...,None]).sum(1)+o; ww=(W0[I]*np.clip(w,0,None)[...,None]).sum(1); ww/=np.maximum(ww.sum(1,keepdims=True),1e-6)
    _,T,F=obj(pk(f"*__{name}.obj")); return v,T,F,ww,dele
def img(pat,size,fn=None):
    im=Image.open(pk(pat)).convert("RGBA").resize((size,size),Image.LANCZOS); return fn(im) if fn else im
def skin(sx,size,k):
    a=img(f"skins__young_african_{sx}__*.png",size); b=img(f"skins__young_asian_{sx}__*.png",size); return Image.blend(b.convert("RGB"),a.convert("RGB"),k).convert("RGBA")
def mul(im,c,gray=0):
    a=np.asarray(im).astype(float); 
    if gray: l=a[...,:3].mean(-1,keepdims=True); a[...,:3]=a[...,:3]*(1-gray)+l*gray
    a[...,:3]*=np.array(c); return Image.fromarray(a.clip(0,255).astype(np.uint8),"RGBA")
def build(sx,mix,suit,hair,shoes,size,sk_k,suitfn,saree=False):
    V=shape(mix); parts=[]; dele=set(); half=size//2; q=size//4
    cs=clothes(suit,V); sh=clothes(shoes,V); hr=clothes(hair,V); eb=clothes("eyebrow001",V); ey=clothes("low-poly",V)
    for c in (cs,sh): dele|=c[4]
    A=Image.new("RGBA",(size,size),(90,60,45,255)); cell={"skin":(0,0,half),"suit":(half,0,half),"hair":(0,half,half),"shoe":(half,half,q),"brow":(half+q,half,q),"eye":(half,half+q,q)}
    def put(n,im): x,y,s=cell[n]; A.paste(im.resize((s,s),Image.LANCZOS),(x,y))
    put("skin",skin(sx,half,sk_k)); put("suit",img(f"clothes__{suit}__*diffuse.png",half,suitfn)); put("hair",img(f"hair__{hair}__*diffuse.png",half,lambda i:mul(i,(.42,.38,.36),.8)))
    put("shoe",img(f"clothes__{shoes}__*diffuse.png",q)); put("brow",mul(Image.open(glob.glob(P("pack/eyebrows__eyebrow001__*.png"))[0]).convert("RGBA"),(.3,.25,.22),.9)); e=glob.glob(P("pack/eyes__*brown*.png")) or glob.glob(P("pack/eyes__*.png")); put("eye",Image.open(sorted(e)[0]).convert("RGBA"))
    def add(v,T,F,w,c,tint): parts.append((v,T,F,w,cell[c],tint))
    body=[f for f in BF if f[0]=="body" and not all(i in dele for i in f[1])]
    sv,sT,sF,sW,_=cs; ymin,ymax=V[:13380,1].min(),V[:13380,1].max(); H=ymax-ymin
    if saree:
        arms=W0[:,[KEEP.index(b+x) for b in("upperarm01","lowerarm01","wrist") for x in(".L",".R")]].sum(1)
        body=[f for f in body if arms[f[1]].mean()>.4 or not(ymin+.62<V[f[1],1].mean()<ymin+H*.6)]
    add(V,BT,body,W0,"skin",0)
    if saree:
        waist=ymin+H*.615; up=[f for f in sF if np.mean([sv[i][1] for i in f[1]])>waist-.12*H*.3]; add(sv,sT,up,sW,"suit",2)
        # drape: a smooth ribbon from the right waist, over the left shoulder, hanging down the back
        tb=np.unique([k for f in sF for k in f[1]]); tb=tb[(sW[tb][:,[KEEP.index(b+x) for b in("lowerarm01","wrist") for x in(".L",".R")]].sum(1)<.05)&(np.abs(sv[tb][:,0])<2.05)]; TV,TW=sv[tb],sW[tb]
        C=np.array([0,ymin+H*.7,(TV[:,2].max()+TV[:,2].min())/2]); u=np.array([-.62,-.72,.5]); v_=np.array([.6,.86,.05]); u/=np.linalg.norm(u); v_-=u*(u@v_); v_/=np.linalg.norm(v_); wd=np.cross(u,v_)
        ns,nt=30,9; dv,dw,dt_,df=[],[],[],[]
        for a_ in range(ns+1):
            for b_ in range(nt+1):
                an=-.12+(np.pi*1.02)*a_/ns; tt=(b_/nt-.5); d=np.cos(an)*u+np.sin(an)*v_+wd*tt*.8; d/=np.linalg.norm(d); q_=TV-C; r_=q_@d; ang=np.linalg.norm(q_-r_[:,None]*d,axis=1); g=np.exp(-(ang/.55)**2)*(r_>0); r0=(g*r_).sum()/(g.sum()+1e-9) if g.sum()>1e-4 else 1.2
                r0=max(r0,(r_*(ang<.42)).max())+.13+.035*np.sin(b_*2.1); k_=np.argsort(((TV-(C+d*r0))**2).sum(1))[:6]; dv.append(C+d*r0); dw.append(TW[k_].mean(0)); dt_.append([.12+.2*b_/nt,.55+.25*a_/ns])
                if a_ and b_: n1=nt+1; o_=(a_-1)*n1+b_-1; df.append(("k",[o_,o_+1,o_+n1+1,o_+n1],[o_,o_+1,o_+n1+1,o_+n1],b_))
        dv,dw,dt_=np.array(dv),np.array(dw),np.array(dt_)
        for z_ in range(2): dv=np.concatenate([dv]); G_=dv.reshape(ns+1,nt+1,3); G_[1:-1]=(G_[:-2]+2*G_[1:-1]+G_[2:])/4; dv=G_.reshape(-1,3)
        add(dv,dt_,[f[:3] for f in df if 1<f[3]<nt],dw,"suit",1); add(dv,dt_,[f[:3] for f in df if not 1<f[3]<nt],dw,"suit",3)
        # skirt
        rings,seg=15,34; hy=waist+.05; sel=V[:13380]; rv,rw,rf=[],[],[]
        for r in range(rings+1):
            t=r/rings; y=hy+(ymin+.32-hy)*t; m=sel[(abs(sel[:,1]-max(y,ymin+H*.47))<.12)&(abs(sel[:,0])<2.1)]; rx,rz,cz=np.ptp(m[:,0])/2+.1,np.ptp(m[:,2])/2+.12,(m[:,2].max()+m[:,2].min())/2
            fx=np.abs(V[:13380][V[:13380,1]<ymin+.7][:,0]).max()+.1; rx=rx+(fx-rx)*max(0,(t-.3)/.7)**1.2; rz=max(rz*(1+.05*t),.95); cz=cz*(1-t)+(-.15)*t
            for s in range(seg):
                a=s/seg*2*np.pi; pl=1+.035*t*np.sin(a*9+1)+(.07*t*np.sin(a*26) if np.sin(a)>.55 else 0); x,zz=np.cos(a)*rx*pl,np.sin(a)*rz*pl+cz; rv.append([x,y,zz]); w=np.zeros(len(KEEP)); lg=min(1,max(0,(t-.05)*1.5))*.9; lo=min(1,max(0,(t-.5)*2))*.7; L=.5+.5*np.clip(x/.7,-1,1)
                for sd,q in((".L",L),(".R",1-L)): w[KEEP.index("upperleg01"+sd)]=lg*q*(1-lo); w[KEEP.index("lowerleg01"+sd)]=lg*q*lo
                w[0]=1-lg; rw.append(w)
            if r:
                for s in range(seg): a,b=(r-1)*seg+s,(r-1)*seg+(s+1)%seg; rf.append(("k",[a,b,b+seg,a+seg],[a,b if (s+1)%seg else a,b+seg if (s+1)%seg else a+seg,a+seg]))
        rt=np.array([[.12+.2*(i%seg)/seg,.55+.25*(i//seg)/rings] for i in range(len(rv))]); add(np.array(rv),rt,rf[:-seg],np.array(rw),"suit",1); add(np.array(rv),rt,rf[-seg:],np.array(rw),"suit",3)
    else:
        w1=ymin+H*.555; add(sv,sT,[f for f in sF if np.mean([sv[i][1] for i in f[1]])>w1],sW,"suit",1); add(sv,sT,[f for f in sF if np.mean([sv[i][1] for i in f[1]])<=w1],sW,"suit",2)
    if saree: sh=(sh[0],sh[1],[f for f in sh[2] if sh[0][f[1],1].mean()<ymin+.85],*sh[3:])
    for c,n in ((sh,"shoe"),(eb,"brow"),(ey,"eye"),(hr,"hair")): add(c[0],c[1],c[2],c[3],n,0)
    pos,uv,tn,ww,ix,seen=[],[],[],[],[],{}
    for pi,(v,T,F,w,(cx,cy,cs_),ti) in enumerate(parts):
        for _,i,t in F:
            k=[]
            for a,b in zip(i,t):
                key=(pi,a,b)
                if key not in seen:
                    seen[key]=len(pos); pos.append(v[a]); u=np.clip(T[b],.002,.998); uv.append([(cx+u[0]*cs_)/size,1-(cy+(1-u[1])*cs_)/size]); tn.append(ti); ww.append(w[a])
                k.append(seen[key])
            for j in range(1,len(k)-1): ix.append([k[0],k[j],k[j+1]])
    pos=np.array(pos); s=(1.71 if sx=="male" else 1.58)/H; org=np.array([0,ymin-.06,0]); pos=(pos-org)*s; ix=np.array(ix)
    # smooth normals shared across seams
    key=np.round(pos*2000).astype(int); _,inv=np.unique(np.c_[key,np.array(tn)],axis=0,return_inverse=True); inv=inv.ravel(); fn=np.cross(pos[ix[:,1]]-pos[ix[:,0]],pos[ix[:,2]]-pos[ix[:,0]]); nn=np.zeros((inv.max()+1,3))
    for c in range(3): np.add.at(nn,inv[ix[:,c]],fn)
    nr=nn[inv]; nr/=np.maximum(np.linalg.norm(nr,axis=1,keepdims=True),1e-12)
    ww=np.array(ww); o=np.argsort(-ww,1)[:,:4]; w4=np.take_along_axis(ww,o,1); w4/=np.maximum(w4.sum(1,keepdims=True),1e-9); wi=np.round(w4*255).astype(int); wi[:,0]+=255-wi.sum(1)
    J={n:(V[sk["joints"][sk["bones"][n]["head"]]].mean(0)-org)*s for n in KEEP}; TL={n:(V[sk["joints"][sk["bones"][n]["tail"]]].mean(0)-org)*s for n in KEEP}
    par=[]
    for n in KEEP:
        p=sk["bones"][n]["parent"]
        while p and p not in KEEP: p=sk["bones"][p]["parent"]
        par.append(KEEP.index(p) if p else -1)
    f=io.BytesIO(); A.save(f,"WEBP",quality=84,method=6,exact=True); b=lambda a:base64.b64encode(a.tobytes()).decode()
    print(sx,suit,"verts",len(pos),"tris",len(ix),"atlas KB",len(f.getvalue())//1024,"unweighted",(ww.sum(1)<.5).sum()); A.convert("RGB").resize((512,512)).save(P(f"atlas_{suit}.png"))
    return dict(bones=KEEP,par=par,head=[[round(float(x),4) for x in J[n]] for n in KEEP],tail=[[round(float(x),4) for x in TL[n]] for n in KEEP],pos=b(np.round(pos*16000).astype("<i2")),nrm=b(np.round(nr*127).astype("i1")),uv=b(np.round(np.array(uv)*65535).astype("<u2")),tn=b(np.array(tn,"u1")),si=b(o.astype("u1")),sw=b(wi.astype("u1")),ix=b(ix.astype("<u4").ravel()),tex="data:image/webp;base64,"+base64.b64encode(f.getvalue()).decode())
M={"universal-male-young-averagemuscle-averageweight":1,"asian-male-young":.35,"african-male-young":.2,"caucasian-male-young":.45}; Fm={"universal-female-young-averagemuscle-averageweight":1,"asian-female-young":.35,"african-female-young":.2,"caucasian-female-young":.45}
out=dict(hero=build("male",M,"male_casualsuit03","short04","shoes04",2048,.42,None),man=build("male",M,"male_casualsuit06","short02","shoes04",1024,.5,lambda i:mul(i,(1,1,1),.55)),woman=build("female",Fm,"female_elegantsuit01","braid01","shoes04",1024,.38,lambda i:mul(i.filter(ImageFilter.GaussianBlur(1)),(2.6,2.6,2.6),1),True))
json.dump(out,open(os.path.join(HERE,"src","people_raw.json"),"w")); print("MB",round(os.path.getsize(os.path.join(HERE,"src","people_raw.json"))/1e6,2))
