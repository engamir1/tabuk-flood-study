"""Figure 1: study basin map (consultant style)."""
import json, sys, textwrap
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

sys.path.insert(0, "/downloads/tabuk/code")
import maps, carto

OUT = "/downloads/tabuk/work"
m = json.load(open(f"{OUT}/big90_meta.json"))
W, E, S, N = m["bbox"]; res = m["res"]; rows, cols = m["shape"]
dem = np.load(f"{OUT}/big90_dem.npy")
acc = np.load(f"{OUT}/big90_acc.npy")
dirs = np.load(f"{OUT}/big90_dir.npy")
basin = np.load(f"{OUT}/basin90.npy")
urban = np.load(f"{OUT}/big90_urban.npy")
stats = json.load(open(f"{OUT}/basin_stats.json"))
cellkm = (res * 111320) ** 2 / 1e6
lon = W + (np.arange(cols) + .5) * res
lat = N - (np.arange(rows) + .5) * res
up = acc * cellkm

rr, cc = np.where(basin)
pad = 14
LON0 = lon[max(cc.min() - pad, 0)]; LON1 = lon[min(cc.max() + pad, cols - 1)]
LAT0 = lat[min(rr.max() + pad, rows - 1)]; LAT1 = max(lat[max(rr.min() - pad, 0)], 28.455)
j0 = int(np.argmin(abs(lon - LON0))); j1 = int(np.argmin(abs(lon - LON1)))
i0 = int(np.argmin(abs(lat - LAT1))); i1 = int(np.argmin(abs(lat - LAT0)))

fig = plt.figure(figsize=(8.27, 11.69), dpi=170)
ax = fig.add_axes([0.085, 0.088, 0.855, 0.755])
rgb = maps.hillshade_rgb(dem[i0:i1, j0:j1], res, vert=3.0, blend="overlay")
ax.imshow(rgb, extent=[lon[j0], lon[j1], lat[i1], lat[i0]], origin="upper", zorder=1)

cs = ax.contour(lon[j0:j1], lat[i0:i1], dem[i0:i1, j0:j1],
                levels=np.arange(800, 1500, 200), colors="#6d5b49",
                linewidths=0.4, alpha=0.5, zorder=2)
ax.clabel(cs, fmt="%d", fontsize=4.4, inline=True, inline_spacing=3)

ov = np.zeros((*basin.shape, 4)); ov[basin] = [0.13, 0.40, 0.70, 0.17]
ax.imshow(ov, extent=[W, E, S, N], origin="upper", zorder=3)
ovu = np.zeros((*urban.shape, 4)); ovu[urban] = [0.42, 0.40, 0.38, 0.75]
ax.imshow(ovu, extent=[W, E, S, N], origin="upper", zorder=4)

# --- stream network as line segments
segs = {k: [] for k in range(4)}
cls_edges = [2, 20, 100, 300]
flat = dirs.ravel()
sel = np.where((basin & (up >= 2)).ravel())[0]
for idx in sel:
    r, c = divmod(int(idx), cols)
    d = flat[idx]
    if d < 0:
        continue
    rr2, cc2 = r + maps.hydro.NDR[d], c + maps.hydro.NDC[d]
    if not (0 <= rr2 < rows and 0 <= cc2 < cols):
        continue
    k = int(np.searchsorted(cls_edges, up[r, c], side="right") - 1)
    k = max(0, min(3, k))
    segs[k].append([(lon[c], lat[r]), (lon[cc2], lat[rr2])])
styles = [("#63a8d4", 0.55), ("#2f7ab8", 0.9), ("#175b90", 1.35), ("#062b4a", 2.0)]
for k in range(4):
    if segs[k]:
        ax.add_collection(LineCollection(segs[k], colors=styles[k][0],
                                         linewidths=styles[k][1], zorder=5,
                                         capstyle="round"))

bl = np.where(basin, 1.0, np.nan)
ax.contour(lon, lat, bl, levels=[0.5], colors="#0b3d91", linewidths=2.3, zorder=7)

ol, oa = stats["outlet"]
ax.plot(ol, oa, marker="v", ms=12, mfc="#c0392b", mec="white", mew=1.3, zorder=10)
ax.annotate("Basin outlet\n(wadi entering the city)", (ol, oa), xytext=(-88, -26),
            textcoords="offset points", fontsize=7.2, color="#7b241c", zorder=11,
            arrowprops=dict(arrowstyle="-", color="#7b241c", lw=0.8))

ax.text(0.76, 0.955, "Tabuk city", transform=ax.transAxes, fontsize=7.6,
        color="#4a3a2a", ha="center", style="italic", zorder=12)
maps.extent(ax, LON0, LON1, LAT0, LAT1)
carto.neat_frame(ax, LON0, LON1, LAT0, LAT1, n=6, fs=7.2)
carto.scalebar(ax, LON0, LON1, LAT0, LAT1, loc=(0.055, 0.035))
carto.northarrow(ax, LON0, LON1, LAT0, LAT1)

handles = [
    Line2D([], [], color="#0b3d91", lw=2.3, label="Basin divide"),
    Line2D([], [], color="#08365c", lw=1.7, label="Main channel (>300 km$^2$)"),
    Line2D([], [], color="#1c5f92", lw=1.15, label="Channel (100-300 km$^2$)"),
    Line2D([], [], color="#4a90c4", lw=0.75, label="Tributary (20-100 km$^2$)"),
    Line2D([], [], color="#8fc3e0", lw=0.45, label="Headwater (2-20 km$^2$)"),
    Line2D([], [], marker="v", color="none", mfc="#c0392b", mec="white", ms=8,
           label="Basin outlet"),
    Patch(fc=(0.10, 0.35, 0.62, 0.13), ec="none", label="Study basin"),
    Patch(fc=(0.35, 0.32, 0.30, 0.55), ec="none", label="Built-up area (2021)"),
]
carto.legend(ax, handles, loc="lower right", fs=7.0, title="Legend")

fig.text(0.012, 0.977, "Figure 1  |  Study basin draining into Tabuk from the south-east",
         fontsize=13, fontweight="bold", va="top")
fig.text(0.012, 0.951, "Wadi Abu Nashifa system, Tabuk, Kingdom of Saudi Arabia",
         fontsize=9.6, va="top", color="#222222")
fig.text(0.012, 0.933, "DEMONSTRATION STUDY ON OPEN DATA  —  not a design or approved study",
         fontsize=8.4, va="top", color="#a03024", fontweight="bold")
fig.text(0.012, 0.916,
         f"Basin area {stats['area_utm_km2']:.0f} km²   •   relief {stats['relief_m']:.0f} m   •   "
         f"main channel {stats['main_channel_km']:.0f} km   •   mean slope {stats['mean_slope_m_per_m']:.3f} m/m   •   "
         f"outlet {stats['outlet'][1]:.3f}°N, {stats['outlet'][0]:.3f}°E",
         fontsize=7.4, va="top", color="#333333")

src = ("Data: Copernicus GLO-30 DEM (© DLR e.V. 2010-2014 / Airbus DS, 2022) via AWS Open Data; "
       "ESA WorldCover 2021 v200 (built-up class 50). Basin divide, stream network and morphometry: this study "
       "(D8 routing, 90 m). WGS 84 / EPSG:4326. Contours 200 m. Scale bar valid at 28.1°N.")
fig.text(0.012, 0.014, "\n".join(textwrap.wrap(src, 150)), fontsize=6.0,
         va="bottom", color="#555555", linespacing=1.35)

maps.inset_locator(fig, "/downloads/tabuk/data/ne_countries.geojson",
                   (LON0, LON1, LAT0, LAT1), rect=(0.735, 0.845, 0.205, 0.098))
fig.savefig(f"{OUT}/fig01_basin.png")
print("saved", stats["area_utm_km2"], "segments", {k: len(v) for k, v in segs.items()})
