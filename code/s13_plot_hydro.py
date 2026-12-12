"""Figure 5: design storm, excess rainfall and outlet hydrographs."""
import json, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, "/downloads/tabuk/code")
import carto

OUT = "/downloads/tabuk/work"
h = json.load(open(f"{OUT}/hydrology.json"))
dt = h["unit_hydrograph"]["dt_h"]
COLS = {"10": "#9ecae1", "25": "#4292c6", "50": "#2171b5", "100": "#08306b"}
T = [("10", "10-year"), ("25", "25-year"), ("50", "50-year"), ("100", "100-year")]

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.27, 8.0), dpi=170,
                               gridspec_kw={"height_ratios": [1, 1.35]})
t = np.arange(200) * dt
for k, lbl in T:
    q = h["results"][k]["published"]["hydrograph"]
    ax2.plot(t, q, color=COLS[k], lw=1.8,
             label=f"{lbl}:  Q$_{{peak}}$ = {h['results'][k]['published']['peak_m3s']:.0f} m³/s, "
                   f"V = {h['results'][k]['published']['volume_Mm3']:.1f} Mm³")
ax2.set_xlabel("time (hours)", fontsize=9)
ax2.set_ylabel("discharge (m³/s)", fontsize=9)
ax2.grid(alpha=0.25, ls=":")
ax2.legend(fontsize=7.4, loc="upper right", framealpha=0.93)
ax2.set_xlim(0, 60)
ax2.set_title("(b)  Simulated outlet hydrographs (SCS-CN losses + SCS unit hydrograph)",
              fontsize=9.4, fontweight="bold", loc="left")

# hyetograph (SCS type II) for the 100-year storm
P = h["design_storm"]["depths_published_mm"]["100"]
hh = np.arange(0, 25)
frac = np.array([0, .011, .022, .034, .048, .063, .080, .098, .120, .147, .181, .235,
                 .663, .735, .772, .799, .820, .838, .854, .868, .880, .891, .902, .912, 1.0])
tg = np.arange(0, 24.5, dt)
cum = np.interp(tg, hh, frac)
inc = np.diff(cum) * P
ax1.bar(tg[:-1] + dt / 2, inc, width=dt * 0.9, color="#4a6fa5", edgecolor="#1f3557", lw=0.3)
ax1.set_xlabel("time (hours)", fontsize=9)
ax1.set_ylabel("rainfall (mm per 30 min)", fontsize=9)
ax1.grid(alpha=0.25, ls=":")
ax1.set_xlim(0, 30)
ax1.set_title(f"(a)  100-year 24-h design storm, SCS Type II distribution "
              f"(total depth {P:.1f} mm, Tabuk station TB001)", fontsize=9.4,
              fontweight="bold", loc="left")

fig.text(0.012, 0.975, "Figure 5  |  Design storm and simulated outlet hydrographs",
         fontsize=12.5, fontweight="bold", va="top")
fig.text(0.012, 0.950, "Wadi Abu Nashifa system, Tabuk  —  DEMONSTRATION STUDY ON OPEN DATA "
         "(not a design or approved study)", fontsize=8, va="top", color="#a03024")
fig.text(0.012, 0.014,
         "Rainfall depths from Abdelkarim et al. (2019) Table 2 (Tabuk station TB001, 1965-2004). "
         f"Curve number {h['basin']['CN']:.1f}; time of concentration "
         f"{h['time_of_concentration_min']['adopted']:.0f} min (Giandotti); basin area "
         f"{h['basin']['area_km2']:.0f} km². No calibration against observed events was possible.",
         fontsize=6.0, va="bottom", color="#555555")
fig.subplots_adjust(left=0.095, right=0.98, top=0.905, bottom=0.085, hspace=0.35)
fig.savefig(f"{OUT}/fig05_hydrograph.png")
print("saved fig05_hydrograph.png")
