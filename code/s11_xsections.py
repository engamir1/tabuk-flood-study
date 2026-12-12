"""Figure: representative cross-sections with the modelled water surface."""
import json, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, "/downloads/tabuk/code")
import carto

OUT = "/downloads/tabuk/work"
cm = json.load(open(f"{OUT}/corr_meta.json"))
lon0, lon1, lat0, lat1 = cm["bbox"]; RES = cm["res"]; rows, cols = cm["shape"]
dem = np.load(f"{OUT}/corr_dem30.npy")
hy = json.load(open(f"{OUT}/hydraulics.json"))
hyd = json.load(open(f"{OUT}/hydrology.json"))

lon = lon0 + (np.arange(cols) + .5) * RES
lat = lat1 - (np.arange(rows) + .5) * RES
mid = np.array(hy["reach_midpoints"])
bed = np.array(hy["reach_bed_m"])
stg = {t: np.array([np.nan if v is None else v for v in hy["stage_per_reach_m"][t]])
       for t in ("10", "25", "50", "100")}

COLS = {"10": "#9ecae1", "25": "#4292c6", "50": "#2171b5", "100": "#08306b"}
stations = [2, 7, 12]
titles = ["Section A-A'  (upstream, near the basin outlet)",
          "Section B-B'  (city centre)", "Section C-C'  (downstream, north-west)"]

fig, axes = plt.subplots(3, 1, figsize=(8.27, 9.2), dpi=170)
for ax, k, ttl in zip(axes, stations, titles):
    # local flow direction from the neighbouring reach centres
    a = mid[max(k - 1, 0)]; b = mid[min(k + 1, len(mid) - 1)]
    dx = (b[0] - a[0]) * 111320 * np.cos(np.radians(28.4)); dy = (b[1] - a[1]) * 110574
    nrm = np.hypot(dx, dy); dx, dy = dx / nrm, dy / nrm
    px, py = -dy, dx                                  # perpendicular
    s = np.linspace(-500, 500, 501)                   # metres from the centreline
    qlon = mid[k][0] + (px * s) / (111320 * np.cos(np.radians(28.4)))
    qlat = mid[k][1] + (py * s) / 110574
    ii = np.clip(((lat1 - qlat) / RES).astype(int), 0, rows - 1)
    jj = np.clip(((qlon - lon0) / RES).astype(int), 0, cols - 1)
    prof = dem[ii, jj]
    ax.fill_between(s, prof.min() - 1, prof, color="#e0d3bd", lw=0)
    ax.plot(s, prof, color="#6b5b4b", lw=1.0)
    base = float(prof.min())          # local channel bed at this section
    for t in ("10", "25", "50", "100"):
        if not np.isfinite(stg[t][k]):
            continue
        wse = base + stg[t][k]
        wet = prof < wse
        if wet.any():
            sw = np.where(wet, s, np.nan)
            ax.plot(sw, np.full_like(s, wse, dtype=float), color=COLS[t], lw=1.7,
                    label=f"{t}-yr: Q = {hy['design'][t]['Q_m3s']:.0f} m³/s, "
                          f"stage {stg[t][k]:.2f} m, width {wet.sum()*1.0:.0f} m")
            ax.fill_between(s, prof, np.minimum(wse, prof.max()), where=wet,
                            color=COLS[t], alpha=0.30, lw=0)
    ax.set_xlim(-500, 500)
    ax.set_ylim(prof.min() - 0.6, prof.min() + 7)
    ax.set_ylabel("elevation (m a.s.l.)", fontsize=8)
    ax.set_xlabel("distance from the wadi centreline (m)", fontsize=8)
    ax.set_title(f"{ttl}   —   local channel bed {base:.1f} m, reach slope "
                 f"{hy['reach_slope'][k]:.4f} m/m", fontsize=9, fontweight="bold")
    ax.axvline(0, color="#7b241c", lw=0.8, ls=(0, (3, 3)))
    ax.grid(alpha=0.25, ls=":")
    ax.tick_params(labelsize=7.5)
    ax.legend(fontsize=7, loc="upper right", framealpha=0.92)

fig.text(0.012, 0.975, "Figure 4  |  Representative cross-sections and modelled water surfaces",
         fontsize=12.5, fontweight="bold", va="top")
fig.text(0.012, 0.950, "Wadi Abu Nashifa system, Tabuk  —  DEMONSTRATION STUDY ON OPEN DATA "
         "(not a design or approved study)", fontsize=8, va="top", color="#a03024")
fig.text(0.012, 0.012,
         "Profiles sampled from the 30 m Copernicus GLO-30 DEM perpendicular to the wadi centreline. "
         "Water surfaces from the reach-wise rating curves (Manning normal depth, n = 0.045). "
         "Vertical scale is exaggerated about 20:1.", fontsize=6.2, va="bottom", color="#555555")
fig.subplots_adjust(left=0.10, right=0.985, top=0.905, bottom=0.075, hspace=0.42)
fig.savefig(f"{OUT}/fig04_xsections.png")
print("saved fig04_xsections.png")
