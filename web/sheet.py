"""python sheet.py FOLDER OUT.png name name ...  -> joins check pictures two per row."""
import sys, os
from PIL import Image
d, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
im = [Image.open(os.path.join(d, n + ".png")).convert("RGB").resize((960, 540)) for n in names]
W = Image.new("RGB", (1920, 540 * ((len(im) + 1) // 2)))
for i, p in enumerate(im):
    W.paste(p, ((i % 2) * 960, (i // 2) * 540))
W.save(os.path.join(d, out))
