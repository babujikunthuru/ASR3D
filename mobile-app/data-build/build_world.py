"""Packs every building of the region for the 3D view.  python build_world.py  ->  static/world/{x}_{y}.bin  (map squares at zoom 12)
One building = 8 bytes: place in its 583 m cell (2 x uint16), width, length, angle, floors. Heights are only known for a few buildings; the rest are estimated from size and how dense the place is."""
import os, sys, json, math, time, shutil, numpy as np, shapely, duckdb, pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); APP = os.path.dirname(HERE); OUT = os.path.join(APP, "static", "world"); SRC = os.path.join(HERE, "raw", "shapes.parquet"); N = 2 ** 16
def part(g):
    t = pq.ParquetFile(SRC).read_row_group(g); G = shapely.from_wkb(t["geometry"].to_numpy(zero_copy_only=False)); h = np.nan_to_num(t["height"].to_numpy(zero_copy_only=False).astype(float)); fl = np.nan_to_num(t["num_floors"].to_numpy(zero_copy_only=False).astype(float))
    cy = (shapely.bounds(G)[:, 1] + shapely.bounds(G)[:, 3]) / 2; k = np.cos(np.radians(cy)); c, ix = shapely.get_coordinates(G, return_index=True); kx = 111320 * k; la0 = cy; lo0 = shapely.bounds(G)[:, 0]
    c = np.stack([(c[:, 0] - lo0[ix]) * kx[ix], (c[:, 1] - la0[ix]) * 110680], 1); M = shapely.set_coordinates(G, c); R = shapely.oriented_envelope(M); ok = shapely.get_type_id(R) == 3; A = shapely.area(M); ok &= A > 5
    R, A, h, fl, kx, lo0, la0 = R[ok], A[ok], h[ok], fl[ok], kx[ok], lo0[ok], la0[ok]; q = shapely.get_coordinates(R).reshape(-1, 5, 2); e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 1]; L1, L2 = np.hypot(*e1.T), np.hypot(*e2.T); ctr = q[:, :4].mean(1)
    sw = L2 > L1; l, w = np.where(sw, L2, L1), np.where(sw, L1, L2); d = np.where(sw[:, None], e2, e1); an = np.arctan2(d[:, 1], d[:, 0]) % np.pi; f = np.sqrt(np.clip(A / np.maximum(l * w, 1), .3, 1)); l, w = l * f, w * f      # L-shapes keep their real area
    return np.stack([lo0 + ctr[:, 0] / kx, la0 + ctr[:, 1] / 110680, l, w, an, np.where(fl > 0, fl, np.where(h > 2.5, np.round(h / 3.2), 0))], 1)
size = lambda m: np.where(m <= 32, np.round(m * 5), np.minimum(255, 160 + np.round((m - 32) / 1.5))).astype(np.uint8)
if __name__ == "__main__":
    t = time.time(); n = pq.ParquetFile(SRC).num_row_groups
    with ProcessPoolExecutor(6) as ex: B = np.concatenate(list(ex.map(part, range(n))))
    print(len(B), "buildings", round(time.time() - t), "s", flush=True)
    for town in ("chinthapalli", "paderu"):                       # these two towns have their own detailed model
        q = json.load(open(os.path.join(APP, "static", "town", town + ".json"), encoding="utf8"))["box"]; B = B[~((B[:, 0] > q[0]) & (B[:, 1] > q[1]) & (B[:, 0] < q[2]) & (B[:, 1] < q[3]))]
    u = (B[:, 0] + 180) / 360 * N; v = (1 - np.arcsinh(np.tan(np.radians(B[:, 1]))) / np.pi) / 2 * N; cx, cy = u.astype(int), v.astype(int)
    # floors: known, else by how built-up the cell is and how large the house is
    key = cx * 100000 + cy; _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True); dens = cnt[inv]; area = B[:, 2] * B[:, 3]; rng = np.random.default_rng(5); r = rng.random(len(B)); city = np.clip((dens - 130) / 800, 0, 1)
    p2 = np.clip(.04 + city * .55, 0, .8) * np.clip((area - 28) / 60, 0, 1); p3 = p2 * city * .5; p4 = np.where(area > 160, city * .25, 0); est = 1 + (r < p2) + (r < p3) + (r < p4) * 1.0 + (r < p4 * .4) * 2; fl = np.where(B[:, 5] > 0, np.minimum(B[:, 5], 40), est).astype(np.uint8)
    rec = np.zeros(len(B), np.dtype([("x", "<u2"), ("y", "<u2"), ("l", "u1"), ("w", "u1"), ("a", "u1"), ("f", "u1")])); rec["x"] = ((u - cx) * 65535).astype(int); rec["y"] = ((v - cy) * 65535).astype(int); rec["l"] = size(B[:, 2]); rec["w"] = size(B[:, 3]); rec["a"] = (B[:, 4] / np.pi * 256).astype(int) % 256; rec["f"] = fl
    fx, fy = cx >> 4, cy >> 4; fk = fx * 10000 + fy; ck = (cy & 15) * 16 + (cx & 15); o = np.lexsort((ck, fk)); rec, fk, ck = rec[o], fk[o], ck[o]; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT); s = np.flatnonzero(np.r_[True, fk[1:] != fk[:-1], True]); total = 0
    for a, b in zip(s[:-1], s[1:]):
        head = np.bincount(ck[a:b], minlength=256).astype("<u2"); p = os.path.join(OUT, f"{fk[a] // 10000}_{fk[a] % 10000}.bin"); open(p, "wb").write(head.tobytes() + rec[a:b].tobytes()); total += os.path.getsize(p)
    print(len(s) - 1, "files", round(total / 1e6, 1), "MB; floors", np.bincount(fl)[:8], "densest cell", cnt.max(), round(time.time() - t), "s")
