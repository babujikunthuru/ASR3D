"""One-time source edit: record how long each loading step takes (window.loadTimes)."""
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
    ("const tick=()=>new Promise", "const LT=window.loadTimes=[],mark=t=>LT.push([t,Math.round(performance.now())]);const tick=()=>new Promise"),
    ("step=async(t,p)=>{", "step=async(t,p)=>{mark(t);"),
    ("joined=flood(nearN(-17,55),-1)", "mark('direction boards');joined=flood(nearN(-17,55),-1)"),
    ("LK.done();", "LK.done();mark('rest of controls');"),
    ("const at0=X.wallAtlas(", "mark('wall pictures');const at0=X.wallAtlas("),
    ("const allPts=RD", "mark('gates, statues, bunks');const allPts=RD"),
    ("const heroC=await HU.load", "mark('people');const heroC=await HU.load"),
    ("const V={auto:", "mark('vehicles');const V={auto:")])
edit("t_signs.mjs", [("map(m=>({m,h:m.geometry", "filter(m=>m.geometry.parameters).map(m=>({m,h:m.geometry")])
print("edited")
