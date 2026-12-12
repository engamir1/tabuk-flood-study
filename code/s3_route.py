"""Step 3: route the 90 m DEM two ways (epsilon-filled D8 vs pyflwdir flat
handling) and compare the basin draining through the north-west of Tabuk."""
import json, sys, pickle
import numpy as np
from scipy import ndimage
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
import pyflwdir

sys.path.insert(0, "/downloads/tabuk/code")
import hydro, carto

dem = np.load("/downloads/tabuk/work/d90.npy")
m = json.load(open("/downloads/tabuk/work/d90_meta.json"))
W, E, S, N = m["bbox"]; res = m["res"]
rows, cols = dem.shape
lon = W + (np.arange(cols) + .5) * res
lat = N - (np.arange(rows) + .5) * res
cellkm = (res * 111320) ** 2 / 1e6

REF = (36.4496, 28.4996)
ci = int(np.argmin(abs(lon - REF[0]))); ri = int(np.argmin(abs(lat - REF[1])))


def route(d, eps_fill=False, sigma=0):
    if sigma:
        d = ndimage.gaussian_filter(d, sigma=sigma, mode="nearest")
    if eps_fill:
        d = hydro.fill_sinks(d.astype("float32"), eps=2e-3)
    flw = pyflwdir.from_dem(d.astype("float32"), latlon=True)
    return flw, d


out = {}
for tag, kw in [("epsfill", dict(eps_fill=True)), ("smooth8", dict(sigma=8))]:
    flw, d = route(dem, **kw)
    up = flw.upstream_area(unit="km2") / 1e6
    basin = flw.basins(idxs=[ri * cols + ci])[0]
    area = basin.sum() * cellkm
    out[tag] = dict(flw=flw, up=up, basin=basin, dem=d, area=area)
    print(f"{tag}: max uparea {up.max():.0f} km2 ; basin at REF {area:.0f} km2 "
          f"({basin.sum()} cells)")

# ---- two-panel comparison ------------------------------------------------
ls = LightSource(azdeg=315, altdeg=40)
dx = res * 111320
hs = ls.hillshade(dem, vert_exag=2, dx=dx, dy=dx)
fig, axes = plt.subplots(1, 2, figsize=(15, 7.6), dpi=130)
for ax, (tag, o) in zip(axes, out.items()):
    ax.imshow(hs, cmap="gray", extent=[W, E, S, N], origin="upper")
    ov = np.zeros((*dem.shape, 4)); ov[o["basin"]] = [0.13, 0.45, 0.75, 0.35]
    ax.imshow(ov, extent=[W, E, S, N], origin="upper")
    st = np.where(o["up"] > 60, 1, np.nan)
    ax.contour(lon, lat, st, levels=[0.5], colors="#0b3d91", linewidths=1.0)
    ax.plot(*REF, "r*", ms=14)
    ax.set_title(f"{tag}: basin = {o['area']:.0f} km$^2$", fontsize=11)
    ax.set_xlim(35.98, 37.0); ax.set_ylim(27.90, 28.90)
    ax.grid(alpha=.25)
fig.savefig("/downloads/tabuk/work/compare_routing.png", bbox_inches="tight")
print("saved compare_routing.png")

pickle.dump({k: {kk: vv for kk, vv in v.items() if kk != "flw"} for k, v in out.items()},
            open("/downloads/tabuk/work/route_compare.pkl", "wb"))
pickle.dump(out["epsfill"]["flw"], open("/downloads/tabuk/work/flw_eps.pkl", "wb"))
np.save("/downloads/tabuk/work/d90_epsfill.npy", out["epsfill"]["dem"])
