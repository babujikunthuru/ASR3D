"""Hill relief for shading: AWS terrain tiles, rounded to whole metres so that they stay small."""
import io, math, os, urllib.request
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "relief"); W, S, E, N = 81.3, 17.0, 83.9, 18.9
jobs = []
for z in range(6, 12):
    n = 2 ** z; fx = lambda lo: int((lo + 180) / 360 * n); fy = lambda la: int((1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n)
    jobs += [(z, x, y) for x in range(fx(W), fx(E) + 1) for y in range(fy(N), fy(S) + 1)]
def one(j):
    z, x, y = j; r = urllib.request.Request(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png", headers={"User-Agent": "map-builder/1.0"})
    a = np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(r, timeout=40).read())).convert("RGB")).astype(np.float64)
    h = np.maximum(np.rint(a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768), 0) + 32768
    p = os.path.join(OUT, str(z), str(x)); os.makedirs(p, exist_ok=True); f = os.path.join(p, f"{y}.png")
    Image.fromarray(np.stack([h // 256, h % 256, h * 0], -1).astype(np.uint8)).save(f, optimize=True); return os.path.getsize(f)
with ThreadPoolExecutor(16) as ex: s = list(ex.map(one, jobs))
print(len(s), "tiles", round(sum(s) / 1e6, 1), "MB")
