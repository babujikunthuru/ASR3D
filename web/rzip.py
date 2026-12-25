"""Read chosen files out of a remote zip using HTTP ranges. usage: rzip.py list REGEX | rzip.py get OUTDIR REGEX"""
import io,sys,re,os,zipfile,urllib.request
from concurrent.futures import ThreadPoolExecutor
U="https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip"; N=280737770
def rng(a,b): return urllib.request.urlopen(urllib.request.Request(U,headers={"Range":f"bytes={a}-{b}","User-Agent":"map-builder/1.0"}),timeout=60).read()
CACHE={}
class RF(io.RawIOBase):
    def __init__(s): s.p=0; s.c=CACHE
    def seekable(s): return True
    def readable(s): return True
    def seek(s,o,w=0): s.p=o if w==0 else s.p+o if w==1 else N+o; return s.p
    def tell(s): return s.p
    def read(s,n=-1):
        if n<0: n=N-s.p
        n=min(n,N-s.p)
        if n<=0: return b""
        B=1<<20; o=b""
        while n>0:
            k=s.p//B
            if k not in s.c: s.c[k]=rng(k*B,min(N,(k+1)*B)-1)
            q=s.c[k][s.p-k*B:s.p-k*B+n]; o+=q; s.p+=len(q); n-=len(q)
        return o
z=zipfile.ZipFile(RF()); L=[i for i in z.infolist() if not i.is_dir()]
if sys.argv[1]=="list":
    for i in L:
        if re.search(sys.argv[2],i.filename): print(i.file_size,i.compress_size,i.filename)
else:
    out=os.path.abspath(sys.argv[2]); os.makedirs(out,exist_ok=True)
    def one(i):
        n=re.sub(r"[^A-Za-z0-9_.\-]","_",i.filename.replace("\\","/").replace("/","__")); d=zipfile.ZipFile(RF()).open(i).read(); open(os.path.join(out,n),"wb").write(d); return n,len(d)
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(one,[i for i in L if re.search(sys.argv[3],i.filename)]): print(*r)
