"""One-time source edit: wall depth map at half size, so the page loads faster."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
path = os.path.join(HERE, "src", "textures.js")
text = open(path, encoding="utf8").read()
for old, new in [
    ("m=cv(COLS*S*Q,ROWS*S*Q),g=c.getContext('2d',{willReadFrequently:true}),k=m", "m=cv(COLS*S,ROWS*S),g=c.getContext('2d'),k=m"),
    ("g.scale(Q,Q);k.scale(Q,Q);", "g.scale(Q,Q);"),
    ("const w=c.width,h=c.height,A=g.getImageData(0,0,w,h).data,",
     "const w=m.width,h=m.height,sm=cv(w,h),sg=sm.getContext('2d',{willReadFrequently:true});sg.drawImage(c,0,0,w,h);const A=sg.getImageData(0,0,w,h).data,"),
    ("o=new Uint8Array(w*h*4),cs=S*Q;", "o=new Uint8Array(w*h*4),cs=S;"),
    ("a=(H[i-1]-H[i+1])*.011*Q", "a=(H[i-1]-H[i+1])*.011"),
    ("b=(H[i+w]-H[i-w])*.011*Q", "b=(H[i+w]-H[i-w])*.011")]:
    assert text.count(old) == 1, (text.count(old), old[:80])
    text = text.replace(old, new)
open(path, "w", encoding="utf8").write(text)
print("edited")
