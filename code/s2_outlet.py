"""Step 2: locate the wadi entry point into the built-up area of Tabuk and map it."""
import json, sys
import numpy as np, rasterio
from rasterio.windows import from_bounds
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, ListedColormap

sys.path.insert(0, "/downloads/tabuk/code")
import hydro

W, E, S, N = 36.10, 36.90, 27.90, 28.50
dem, _tr, res = hydro.read_mosaic((W, E, S, N), dec=1)
np.save("/downloads/tabuk/work/c30_dem.npy", dem)
json.dump({"bbox": [W, E, S, N], "res": res, "shape": list(dem.shape)},
          open("/downloads/tabuk/work/c30_meta.json", "w"))
import pyflwdir
flw = pyflwdir.from_dem(dem, latlon=True)
uparea = flw.upstream_area(unit="km2")
rows, cols = dem.shape
lon = W + (np.arange(cols) + .5) * res
lat = N - (np.arange(rows) + .5) * res

# ESA WorldCover 2021 class 50 = built-up
with rasterio.open("/downloads/tabuk/raw/ESA_WorldCover_10m_2021_v200_N27E036_Map.tif") as ds:
    win = from_bounds(W, S, E, N, ds.transform)
    wc = ds.read(1, window=win)
    wtr = ds.window_transform(win)
# aggregate 10 m -> 30 m (majority)
r3 = (wc.shape[0] // 3) * 3; c3 = (wc.shape[1] // 3) * 3
wc3 = wc[:r3, :c3].reshape(r3 // 3, 3, c3 // 3, 3)
urban = (wc3 == 50).sum(axis=(1, 3)) >= 5
# align to the DEM grid (both 30 m, same extent)
urban = urban[:rows, :cols] if urban.shape[0] >= rows else np.pad(urban, ((0, rows - urban.shape[0]), (0, cols - urban.shape[1])))
urban = urban[:rows, :cols]
print("urban cells", urban.sum(), "area km2 %.1f" % (urban.sum() * res * res * 111320 ** 2 / 1e6))

# channel cells that touch the urban mask (entry points), ranked by upstream area
from scipy import ndimage
edge = urban & ~ndimage.binary_erosion(urban, np.ones((5, 5)))
cand = np.where(edge & (uparea > 5), uparea, 0)
idx = np.argsort(cand.ravel())[::-1][:20000]
pts = []
for i in idx:
    r, c = divmod(int(i), cols)
    if cand[r, c] <= 0:
        break
    p = (round(float(lon[c]), 4), round(float(lat[r]), 4), round(float(uparea[r, c]), 1), int(r), int(c))
    if all(abs(p[0] - q[0]) > 0.015 or abs(p[1] - q[1]) > 0.015 for q in pts):
        pts.append(p)
    if len(pts) >= 12:
        break
print("candidate wadi entry points into the built-up area (lon, lat, upstream km2):")
for p in pts:
    print("  ", p[:3])

np.save("/downloads/tabuk/work/c30_urban.npy", urban)
np.save("/downloads/tabuk/work/c30_uparea.npy", uparea)
json.dump(pts, open("/downloads/tabuk/work/c30_entrypoints.json", "w"))

ls = LightSource(azdeg=315, altdeg=40)
dx = res * 111320
hs = ls.hillshade(dem, vert_exag=2, dx=dx, dy=dx)
fig, ax = plt.subplots(figsize=(12, 8.6), dpi=140)
ax.imshow(hs, cmap="gray", extent=[W, E, S, N], origin="upper")
ov = np.zeros((*dem.shape, 4)); ov[urban] = [0.85, 0.25, 0.25, 0.45]
ax.imshow(ov, extent=[W, E, S, N], origin="upper")
for thr, lw in [(2, .6), (20, 1.0), (100, 1.6)]:
    st = np.where(uparea > thr, 1, np.nan)
    ax.contour(lon, lat, st, levels=[0.5], colors="#1f4e9c", linewidths=lw)
for p in pts[:6]:
    ax.plot(p[0], p[1], "o", mfc="none", mec="yellow", ms=11, mew=2)
    ax.annotate(f"{p[2]:.0f}", (p[0], p[1]), color="yellow", fontsize=8,
                xytext=(4, 4), textcoords="offset points")
ax.set_xlim(36.35, 36.75); ax.set_ylim(28.25, 28.50)
ax.set_title("Tabuk built-up area (red), drainage network (km$^2$), candidate entry points")
ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude"); ax.grid(alpha=.25)
fig.savefig("/downloads/tabuk/work/city_map.png", bbox_inches="tight")
print("saved city_map.png")
