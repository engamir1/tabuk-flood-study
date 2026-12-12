"""Figure 2: land cover and curve-number maps."""
import json, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch
from matplotlib.collections import LineCollection

sys.path.insert(0, "/downloads/tabuk/code")
import maps, carto

OUT = "/downloads/tabuk/work"
cn = np.load(f"{OUT}/cn30.npy"); hsg = np.load(f"{OUT}/hsg30.npy")
lc = np.load(f"{OUT}/lc30.npy"); bmask = np.load(f"{OUT}/basin30.npy")
cs = json.load(open(f"{OUT}/cn_stats.json"))
lon0, lon1, lat0, lat1 = cs["window"]; RES = cs["res"]; rows, cols = cs["shape"]
lon = lon0 + (np.arange(cols) + .5) * RES
lat = lat1 - (np.arange(rows) + .5) * RES
m90 = json.load(open(f"{OUT}/big90_meta.json"))
W90, E90, S90, N90 = m90["bbox"]; r90 = m90["res"]

lc_classes = [(10, "Tree cover", "#006400"), (20, "Shrubland", "#ffbb22"),
              (30, "Grassland", "#ffff4c"), (40, "Cropland", "#f096ff"),
              (50, "Built-up", "#fa0000"), (60, "Bare / sparse", "#b4b4b4"),
              (80, "Water", "#0064c8")]
lc_cols = {c: col for c, _, col in lc_classes}
lcmap = ListedColormap([lc_cols.get(c, "#888888") for c in
                        [10, 20, 30, 40, 50, 60, 80]])
lcnorm = BoundaryNorm([5, 15, 25, 35, 45, 55, 70, 90], lcmap.N)

cn_vals = sorted(set(np.unique(cn[bmask]).tolist()))
cn_cols = ["#f7fbff", "#e3eef9", "#c6dbef", "#a6cbe3", "#7fb6d8", "#5599c9", "#2f7bb8", "#12599b", "#083a6f", "#04203f", "#02101f", "#010810"]
cnmap = ListedColormap(cn_cols[:len(cn_vals)])
cnmap2 = BoundaryNorm([v - 0.5 for v in cn_vals] + [cn_vals[-1] + 0.5], cnmap.N)
print("CN values present:", cn_vals)

fig, axes = plt.subplots(1, 2, figsize=(11.69, 7.4), dpi=165)
for ax, data, cmap, norm, ttl in [
        (axes[0], lc, lcmap, lcnorm, "(a)  ESA WorldCover 2021 land cover"),
        (axes[1], cn, cnmap, cnmap2, "(b)  Curve number, AMC II (TR-55)")]:
    d = np.where(bmask, data, np.nan)
    im = ax.imshow(d, extent=[lon0, lon1, lat0, lat1], origin="upper", cmap=cmap,
                   norm=norm, interpolation="nearest")
    bl = np.where(bmask, 1.0, np.nan)
    ax.contour(lon, lat, bl, levels=[0.5], colors="#0b3d91", linewidths=1.6)
    ax.set_xlim(lon0, lon1); ax.set_ylim(lat0, lat1)
    carto.neat_frame(ax, lon0, lon1, lat0, lat1, n=4, fs=6.6)
    ax.set_title(ttl, fontsize=9.6, fontweight="bold", pad=6)
    ax.text(0.5, -0.135, f"basin area {cs['area_km2_30m']:.0f} km²   •   "
            f"area-weighted CN {cs['cn_weighted']:.1f}", transform=ax.transAxes,
            ha="center", fontsize=7.6, color="#333333")

h1 = [Patch(fc=col, ec="none", label=nm) for _, nm, col in lc_classes
      if (lc[bmask] == _).any()]
h1 = [Patch(fc=col, ec="none", label=f"{nm}  ({cs['land_cover_pct'].get(nm, 0):.1f}%)")
      for c, nm, col in lc_classes if cs["land_cover_pct"].get(nm, 0) > 0]
carto.legend(axes[0], h1, loc="lower left", fs=6.2, title="Land cover")
h2 = []
for v in cn_vals:
    share = (cn[bmask] == v).sum() / bmask.sum() * 100
    if share < 0.05:
        continue
    h2.append(Patch(fc=cn_cols[cn_vals.index(v)], ec="none",
                    label=f"CN {v:.0f}  ({share:.0f}%)"))
carto.legend(axes[1], h2, loc="lower left", fs=6.2, title="Curve number")
carto.northarrow(axes[0], lon0, lon1, lat0, lat1, loc=(0.90, 0.90), size=0.07)
carto.scalebar(axes[0], lon0, lon1, lat0, lat1, length_km=10, loc=(0.35, 0.04), fs=6.4)

fig.text(0.012, 0.972, "Figure 2  |  Land cover and curve numbers of the study basin",
         fontsize=12.5, fontweight="bold", va="top")
fig.text(0.012, 0.947, "Wadi Abu Nashifa system, Tabuk  —  DEMONSTRATION STUDY ON OPEN DATA "
         "(not a design or approved study)", fontsize=8.2, va="top", color="#a03024")
fig.text(0.012, 0.014,
         "Land cover: ESA WorldCover 2021 v200 (10 m, resampled to 30 m). Curve numbers: USDA-NRCS TR-55 "
         "(1986) Table 2-2 for the mapped land-cover class and hydrologic soil group; soil group from "
         "SoilGrids v2.0 texture (85 valid points, 4 km lattice) mapped through the USDA texture triangle. "
         "Assumption: antecedent moisture condition II.", fontsize=5.9, va="bottom", color="#555555")
fig.subplots_adjust(left=0.055, right=0.985, top=0.895, bottom=0.135, wspace=0.13)
fig.savefig(f"{OUT}/fig02_cn.png")
print("saved fig02_cn.png")
