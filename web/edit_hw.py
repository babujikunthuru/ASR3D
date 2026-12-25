"""One-time source edit: direction boards follow highways instead of back-street short cuts."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))


def edit(name, pairs):
    path = os.path.join(HERE, name)
    text = open(path, encoding="utf8").read()
    for old, new in pairs:
        assert text.count(old) == 1, (name, text.count(old), old[:80])
        text = text.replace(old, new)
    open(path, "w", encoding="utf8").write(text)


edit("src/main.js", [
    ("const flood=(a,z)=>{", "const flood=(a,z,hw)=>{"),
    ("{const q=d+l;if(q<D[m])", "{const q=d+(hw&&ND[m][2]<3?l*4:l);if(q<D[m])"),
    ("path=(x0,y0,x1,y1)=>{", "path=(x0,y0,x1,y1,hw)=>{"),
    ("trace(flood(a,z).pv,a,z)", "trace(flood(a,z,hw).pv,a,z)")])
edit("src/landmarks.js", [
    ("len(path(...centre,...e)||[])/1000", "len(path(...centre,...e,true)||[])/1000"),
    ("null:path(...s,...e)).map", "null:path(...s,...e,true)).map"),
    ("p:path(...s,...centre),j:9", "p:path(...s,...centre,true),j:9")])
print("edited")
