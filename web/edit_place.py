"""One-time source edit: names do not catch clicks while placing a board; routes start and end on connected roads."""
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
    ("const nearN=(x,y)=>{let b=1e18,k=0;ND.forEach((n,i)=>{const d=",
     "let joined=null;const nearN=(x,y)=>{let b=1e18,k=0;ND.forEach((n,i)=>{if(joined&&!joined[i])return;const d="),
    ("const SG=LM.signs(", "joined=flood(nearN(-17,55),-1).D.map(d=>d<1e17?1:0);const SG=LM.signs("),
    ("$('add').hidden=true;sel=null;card(null);$('tip').hidden=false;",
     "$('add').hidden=true;sel=null;card(null);document.body.classList.add('placing');$('tip').hidden=false;"),
    ("$('tx').onclick=()=>{placing=null;", "$('tx').onclick=()=>{placing=null;document.body.classList.remove('placing');"),
    ("placing=null;$('tip').hidden=true;mine.push(r)",
     "placing=null;document.body.classList.remove('placing');$('tip').hidden=true;mine.push(r)")])
edit("src/page.html", [(".lab.sel{z-index:2}.lab.v", ".lab.sel{z-index:2}.placing .lab{pointer-events:none}.lab.v")])
print("edited")
