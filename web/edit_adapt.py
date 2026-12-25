"""One-time source edit: adapt sharpness by time instead of frame count, so slow computers recover in about 2 seconds."""
import os
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "main.js")
text = open(path, encoding="utf8").read()
for old, new in [
    ("if(fc>60&&fc%40===0&&avg>23.5){", "if(fc>25&&now-qT>1300&&avg>23.5){qT=now;"),
    ("quality=2,ls=0;", "quality=2,ls=0,qT=performance.now()+1500;"),
    ("avg+=(Math.min(raw,250)-avg)*.05;", "avg+=(Math.min(raw,250)-avg)*Math.min(.3,Math.max(.05,raw/700));")]:
    assert text.count(old) == 1, old
    text = text.replace(old, new)
open(path, "w", encoding="utf8").write(text)
print("edited")
