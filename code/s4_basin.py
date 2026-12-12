"""Step 4: delineate the study basin, morphometrics, save mask/vector."""
import json, sys
import numpy as np, rasterio
from rasterio.features import shapes
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from pyproj import Transformer

sys.path.insert(0, "/downloads/tabuk/code")
import hydro

OUT = "/downloads/tabuk/work"
m = json.load(open(f"{OUT}/big90_meta.json"))
W, E, S, N = m["bbox"]; res = m["res"]; rows, cols = m["shape"]
dem = np.load(f"{OUT}/big90_dem.npy")
filled = np.load(f"{OUT}/big90_filled.npy")
dirs = np.load(f"{OUT}/big90_dir.npy")
acc = np.load(f"{OUT}/big90_acc.npy")
lon = W + (np.arange(cols) + .5) * res
lat = N - (np.arange(rows) + .5) * res
cellkm = (res * 111320) ** 2 / 1e6

P1 = (36.7454, 28.3612)
ci = int(np.argmin(abs(lon - P1[0]))); ri = int(np.argmin(abs(lat - P1[1])))
# snap to the strongest channel cell within a 15-cell window
w = 15
sub = acc[max(0, ri - w):ri + w + 1, max(0, ci - w):ci + w + 1]
sr, sc = np.unravel_index(np.argmax(sub), sub.shape)
ri = max(0, ri - w) + sr; ci = max(0, ci - w) + sc
idx0 = ri * cols + ci
print("outlet lon %.4f lat %.4f  acc %.1f km2" % (lon[ci], lat[ri], acc[ri, ci] * cellkm))
basin = hydro.basin_mask(dirs, np.argsort(filled.ravel()), idx0)
area = basin.sum() * cellkm
rr, cc = np.where(basin)
print("basin area %.1f km2, bbox lon %.3f-%.3f lat %.3f-%.3f" %
      (area, lon[cc.min()], lon[cc.max()], lat[rr.max()], lat[rr.min()]))
print("touches domain edge:",
      bool(cc.min() == 0 or cc.max() == cols - 1 or rr.min() == 0 or rr.max() == rows - 1))
np.save(f"{OUT}/basin90.npy", basin)

# ---- main channel (walk upstream on maximum accumulation)
cur, path, length_km = idx0, [idx0], 0.0
while True:
    r, c = divmod(cur, cols)
    best, bestacc = None, -1.0
    for k, (dr, dc) in enumerate(hydro.NB):
        rr2, cc2 = r + dr, c + dc
        if 0 <= rr2 < rows and 0 <= cc2 < cols and basin[rr2, cc2]:
            d = dirs[rr2, cc2]
            if d >= 0 and rr2 + hydro.NDR[d] == r and cc2 + hydro.NDC[d] == c:
                if acc[rr2, cc2] > bestacc:
                    best, bestacc = rr2 * cols + cc2, acc[rr2, cc2]
    if best is None:
        break
    br, bc = divmod(best, cols)
    length_km += res * 111.32 * (np.sqrt(2) if (br != r and bc != c) else 1.0)
    path.append(best); cur = best
print("main channel %.1f km, source at lon %.4f lat %.4f" %
      (length_km, lon[path[-1] % cols], lat[path[-1] // cols]))
np.save(f"{OUT}/mainstem90.npy", np.array(path, dtype="int64"))

# ---- morphometrics
el = dem[basin]
gx, gy = np.gradient(filled, res * 111320, res * 111320)
slp = np.hypot(gx, gy)
net = (acc > (2.0 / cellkm)) & basin
dlength = net.sum() * res * 111.32

# polygon + true area in UTM 36N
tr = rasterio.transform.from_origin(W, N, res, res)
geoms = [shape(g) for g, v in shapes(basin.astype("uint8"), transform=tr) if v == 1]
poly = unary_union(geoms)
to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32636", always_xy=True)
def utm_area(p):
    xs, ys = to_utm.transform(*zip(*[(x, y) for x, y in p.exterior.coords]))
    return 0.5 * abs(sum(xs[i] * ys[i + 1] - xs[i + 1] * ys[i] for i in range(len(xs) - 1)))
area_utm = sum(utm_area(p) for p in (poly.geoms if poly.geom_type == "MultiPolygon" else [poly])) / 1e6
print("polygon area (UTM) %.1f km2 vs raster %.1f km2" % (area_utm, area))

stats = {
    "basin_name": "Wadi Abu Nashifa system - south-eastern tributary entering Tabuk",
    "outlet": [round(float(lon[ci]), 5), round(float(lat[ri]), 5)],
    "area_km2": round(float(area), 1),
    "area_utm_km2": round(float(area_utm), 1),
    "elev_min_m": round(float(el.min()), 1),
    "elev_max_m": round(float(el.max()), 1),
    "elev_mean_m": round(float(el.mean()), 1),
    "relief_m": round(float(el.max() - el.min()), 1),
    "mean_slope_m_per_m": round(float(slp[basin].mean()), 4),
    "median_slope_m_per_m": round(float(np.median(slp[basin])), 4),
    "main_channel_km": round(float(length_km), 2),
    "drainage_density_km_per_km2": round(float(dlength / area), 3),
    "source_point": [round(float(lon[path[-1] % cols]), 5), round(float(lat[path[-1] // cols]), 5)],
    "raster_cells": int(basin.sum()),
    "cell_area_km2": round(cellkm, 5),
}
json.dump(stats, open(f"{OUT}/basin_stats.json", "w"), indent=1)
json.dump({"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"name": stats["basin_name"], "area_km2": stats["area_km2"]},
     "geometry": mapping(poly)}]}, open(f"{OUT}/basin.geojson", "w"))
print(json.dumps(stats, indent=1))
