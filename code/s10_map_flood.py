"""Figure: inundation depth and extent for the 10/25/50/100-year events."""
import json, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

sys.path.insert(0, "/downloads/tabuk/code")
import maps, carto, hydro

OUT = "/downloads/tabuk/work"
cm = json.load(open(f"{OUT}/corr_meta.json"))
lon0, lon1, lat0, lat1 = cm["bbox"]; RES = cm["res"]; rows, cols = cm["shape"]
dem = np.load(f"{OUT}/corr_dem30.npy")
hand = np.load(f"{OUT}/corr_hand30.npy")
inn = np.load(f"{OUT}/inundation.npz")
hyd = json.load(open(f"{OUT}/hydraulics.json"))
hy = json.load(open(f"{OUT}/hydrology.json"))
m90 = json.load(open(f"{OUT}/big90_meta.json"))
urban90 = np.load(f"{OUT}/big90_urban.npy")
path90 = np.load(f"{OUT}/mainstem90.npy")
dirs90 = np.load(f"{OUT}/big90_dir.npy")
W90, E90, S90, N90 = m90["bbox"]; r90 = m90["res"]; r90rows, c90cols = m90["shape"]

lon = lon0 + (np.arange(cols) + .5) * RES
lat = lat1 - (np.arange(rows) + .5) * RES

# urban mask on the corridor grid
u0 = int(round((N90 - lat1) / r90)); u1 = u0 + rows // 3 + 1
v0 = int(round((lon0 - W90) / r90)); v1 = v0 + cols // 3 + 1
urb = np.repeat(np.repeat(urban90[u0:u1, v0:v1], 3, axis=0), 3, axis=1)[:rows, :cols]
if urb.shape != (rows, cols):
    p = np.zeros((rows, cols), bool); p[:urb.shape[0], :urb.shape[1]] = urb; urb = p

# wadi centreline: downstream walk from the basin outlet
oi = int(path90[0]); cur = oi; line = []
for _ in range(4000):
    r, c = divmod(cur, c90cols)
    lo = W90 + (c + .5) * r90; la = N90 - (r + .5) * r90
    if not (lon0 - 0.01 < lo < lon1 + 0.01 and lat0 - 0.01 < la < lat1 + 0.01):
        break
    line.append((lo, la))
    d = dirs90[r, c]
    if d < 0:
        break
    rr2, cc2 = r + hydro.NDR[d], c + hydro.NDC[d]
    if not (0 <= rr2 < r90rows and 0 <= cc2 < c90cols):
        break
    cur = rr2 * c90cols + cc2
line = np.array(line)

d100 = inn["d100"]
keep = []
for lo, la in line:
    i0 = int(np.clip((lat1 - la) / RES - 6, 0, rows - 1)); i1 = int(np.clip((lat1 - la) / RES + 7, 0, rows))
    j0 = int(np.clip((lo - lon0) / RES - 6, 0, cols - 1)); j1 = int(np.clip((lo - lon0) / RES + 7, 0, cols))
    keep.append(bool((d100[i0:i1, j0:j1] > 0.05).any()))
keep = np.array(keep)
end = 0
while end < len(keep) and keep[end]:
    end += 1
line = line[:max(end, 10)]

base = maps.hillshade_rgb(dem, RES, vert=3.5, blend="overlay", vmin=728, vmax=845)
LX0, LX1 = line[:, 0].min() - 0.035, line[:, 0].max() + 0.030
LY0, LY1 = line[:, 1].min() - 0.030, line[:, 1].max() + 0.030
ext = [lon[0], lon[-1], lat[-1], lat[0]]
levels = [0.05, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 10.0]
cmap = ListedColormap(["#d7ecfb", "#a5d0f0", "#6fb2e2", "#3f8fcd", "#2166a8",
                       "#12447e", "#06213f"])
norm = BoundaryNorm(levels, cmap.N)

fig = plt.figure(figsize=(11.69, 8.27), dpi=170)
fig.text(0.012, 0.965, "Figure 3  |  Simulated flood depth and extent, wadi crossing Tabuk",
         fontsize=13.5, fontweight="bold", va="top")
fig.text(0.012, 0.933, "Wadi Abu Nashifa system, Tabuk, Kingdom of Saudi Arabia  —  "
         "DEMONSTRATION STUDY ON OPEN DATA (not a design or approved study)",
         fontsize=8.8, va="top", color="#a03024")
fig.text(0.012, 0.912,
         "Method: HAND (Nobre et al. 2016) with reach-wise synthetic rating curves from the 30 m DEM "
         "and Manning normal depth (n = 0.045). HEC-RAS is not used: no Linux build.",
         fontsize=7.2, va="top", color="#333333")

pos = [(0.052, 0.520, 0.410, 0.345), (0.540, 0.520, 0.410, 0.345),
       (0.052, 0.095, 0.410, 0.345), (0.540, 0.095, 0.410, 0.345)]
for (px, py, pw, ph), t in zip(pos, ["10", "25", "50", "100"]):
    ax = fig.add_axes([px, py, pw, ph])
    ax.imshow(base, extent=ext, origin="upper", zorder=1)
    ovu = np.zeros((*urb.shape, 4)); ovu[urb] = [0.34, 0.31, 0.28, 0.55]
    ax.imshow(ovu, extent=ext, origin="upper", zorder=2)
    d = inn[f"d{t}"]
    dm = np.where(d > 0.05, d, np.nan)
    im = ax.imshow(dm, extent=ext, origin="upper", cmap=cmap, norm=norm, zorder=3)
    ax.plot(line[:, 0], line[:, 1], color="#7b241c", lw=0.9, ls=(0, (4, 2)), zorder=5)
    if t != "100":
        ax.contour(lon, lat, np.where(d100 > 0.05, 1.0, np.nan), levels=[0.5],
                   colors="#3b0a06", linewidths=0.7, zorder=6)
    ax.plot(line[0, 0], line[0, 1], marker="v", ms=7, mfc="#c0392b", mec="white",
            mew=0.8, zorder=6)
    q = hyd["design"][t]["Q_m3s"]; ar = hyd["design"][t]["area_km2"]
    mx = hyd["design"][t]["max_depth_m"]
    ax.set_title(f"{t}-year return period  —  Q$_{{peak}}$ = {q:,.0f} m³/s",
                 fontsize=9.0, pad=3.5, fontweight="bold")
    ax.text(0.012, 0.028, f"inundated area {ar:.1f} km²\nmaximum depth {mx:.1f} m",
            transform=ax.transAxes, fontsize=6.6, va="bottom", zorder=12,
            bbox=dict(fc="white", ec="#999999", alpha=0.9, pad=2.2, lw=0.6))
    ax.set_xlim(LX0, LX1); ax.set_ylim(LY0, LY1)
    carto.neat_frame(ax, LX0, LX1, LY0, LY1, n=4, fs=6.4)
    if t == "10":
        carto.northarrow(ax, LX0, LX1, LY0, LY1, loc=(0.055, 0.80), size=0.10)
        carto.scalebar(ax, LX0, LX1, LY0, LY1, length_km=5, loc=(0.60, 0.055), fs=6.4)
    if t == "100":
        cb = fig.colorbar(im, ax=ax, orientation="horizontal", fraction=0.035,
                          pad=0.16, aspect=45, extend="max")
        cb.set_label("flood depth (m)", fontsize=6.8)
        cb.ax.tick_params(labelsize=6.2)

handles = [Patch(fc="#5ea3d8", ec="none", label="flood depth 0.5-1.0 m"),
           Patch(fc="#2468a8", ec="none", label="1.5-2.0 m"),
           Patch(fc="#0b2f5c", ec="none", label="> 3.0 m"),
           Line2D([], [], color="#7b241c", lw=0.9, ls=(0, (4, 2)), label="wadi centreline"),
           Line2D([], [], color="#3b0a06", lw=0.7, label="100-year extent"),
           Line2D([], [], marker="v", color="none", mfc="#c0392b", mec="white", ms=7,
                  label="basin outlet"),
           Patch(fc=(0.30, 0.28, 0.26, 0.42), ec="none", label="built-up area (2021)")]
carto.legend(fig.axes[0], handles, loc="upper right", fs=6.0, title="Legend")

src = ("Data: Copernicus GLO-30 DEM (© DLR e.V. 2010-2014 / Airbus DS, 2022); ESA WorldCover 2021 v200; "
       "design rainfall from Abdelkarim et al. (2019) Table 2 (Tabuk station TB001). Hydrology and hydraulics: this study. "
       "WGS 84 / EPSG:4326. The mapped floodplain is limited to 600 m either side of the wadi centreline. "
       "Normal-depth rating curves: no backwater or 2-D effects.")
fig.text(0.012, 0.012, "\n".join(__import__("textwrap").wrap(src, 168)), fontsize=5.9,
         va="bottom", color="#555555", linespacing=1.35)
fig.savefig(f"{OUT}/fig03_flood.png")
print("saved fig03_flood.png")
