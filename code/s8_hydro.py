"""Step 8: design storm (two sources), SCS-CN losses, SCS unit hydrograph, peak flows."""
import json, sys
import numpy as np
from scipy import stats

sys.path.insert(0, "/downloads/tabuk/code")
import hydro

OUT = "/downloads/tabuk/work"
m = json.load(open(f"{OUT}/big90_meta.json"))
W, E, S, N = m["bbox"]; res = m["res"]; rows, cols = m["shape"]
dem = np.load(f"{OUT}/big90_dem.npy")
basin = np.load(f"{OUT}/basin90.npy")
path = np.load(f"{OUT}/mainstem90.npy")
st = json.load(open(f"{OUT}/basin_stats.json"))
cnstats = json.load(open(f"{OUT}/cn_stats.json"))
rain = json.load(open("/downloads/tabuk/data/design_rainfall.json"))

lon = W + (np.arange(cols) + .5) * res
lat = N - (np.arange(rows) + .5) * res
A = st["area_utm_km2"]
CN = cnstats["cn_weighted"]

# ---------------------------------------------------------------- 1. channel slope
rr = path // cols; cc = path % cols
z = dem[rr, cc]
cum = np.concatenate([[0], np.cumsum(np.hypot(np.diff(lon[cc]) * 111320 * np.cos(np.radians(28.2)),
                                               np.diff(lat[rr]) * 110574))])
L = cum[-1]
# 10-85 % slope (standard for channel slope)
i10 = np.searchsorted(cum, 0.10 * L); i85 = np.searchsorted(cum, 0.85 * L)
S_ch = (z[i85] - z[i10]) / (cum[i85] - cum[i10])
S_ch_all = (z[-1] - z[0]) / L
print("channel length %.0f m, slope (10-85%%) %.5f, overall %.5f" % (L, S_ch, S_ch_all))

# ---------------------------------------------------------------- 2. time of concentration
tc_kirpich = 0.0195 * L ** 0.77 * max(S_ch, 1e-4) ** -0.385      # minutes
H = st["relief_m"]
tc_giandotti = (4 * np.sqrt(A) + 1.5 * (L / 1000)) / (0.8 * np.sqrt(H)) * 60  # minutes
# velocity method: Manning along the channel, reach by reach
n_man = 0.035
dt_tot = 0.0
for k in range(len(path) - 1):
    dz = z[k + 1] - z[k]
    dl = cum[k + 1] - cum[k]
    sl = max(dz / dl, 1e-5)
    R = 1.5                                    # assumed hydraulic radius, m
    v = (1 / n_man) * R ** (2 / 3) * np.sqrt(sl)
    dt_tot += dl / max(v, 0.1)
tc_velocity = dt_tot / 60
tc_kirpich_basin = 0.0195 * L ** 0.77 * max(st["mean_slope_m_per_m"], 1e-4) ** -0.385
print("Tc: Kirpich(channel) %.0f | Kirpich(basin slope) %.0f | Giandotti %.0f | velocity %.0f min" %
      (tc_kirpich, tc_kirpich_basin, tc_giandotti, tc_velocity))
Tc = tc_giandotti
lag = 0.6 * Tc

# ---------------------------------------------------------------- 3. design storm, two sources
T_ret = [10, 25, 50, 100]
pub = rain["return_period_depths_mm"]
depth_pub = {t: (pub[str(t)] if str(t) in pub else rain["interpolated_25y_mm"]) for t in T_ret}

# second source: GEV fit to ERA5-Land annual maxima at the basin centroid
era = json.load(open(f"{OUT}/rain_era5.json"))
tvec = np.array(era["daily"]["time"])
pv = np.array(era["daily"]["precipitation_sum"], dtype=float)
years = np.array([int(x[:4]) for x in tvec])
am = np.array([pv[years == y].max() for y in np.unique(years)])
am = am[am > 0]
c, loc, sc = stats.genextreme.fit(am)          # scipy: c = -xi
depth_gev = {}
for t in T_ret:
    p = 1 - 1.0 / t
    depth_gev[t] = float(stats.genextreme.ppf(p, c, loc, sc))
print("ERA5-Land annual maxima: n=%d mean %.1f max %.1f mm" % (len(am), am.mean(), am.max()))
print("24-h depths  published:", {k: round(v, 1) for k, v in depth_pub.items()})
print("24-h depths  GEV/ERA5 :", {k: round(v, 1) for k, v in depth_gev.items()})

# ---------------------------------------------------------------- 4. SCS-CN losses + UH
def scs_excess(P, cn, dt_h, pattern="II"):
    """Return cumulative excess (mm) for a 24-h storm with the SCS type-II pattern."""
    S_ = 25400.0 / cn - 254.0
    Ia = 0.2 * S_
    n = int(round(24 / dt_h))
    # SCS type II cumulative fractions, 24 h, hourly (TR-55 table 4-2 style)
    h = np.arange(0, 25)
    frac = np.array([0, .011, .022, .034, .048, .063, .080, .098, .120, .147, .181, .235,
                     .663, .735, .772, .799, .820, .838, .854, .868, .880, .891, .902, .912, 1.0])
    tgt = np.linspace(0, 24, n + 1)
    cumf = np.interp(tgt, h, frac)
    Pcum = P * cumf
    Qcum = np.where(Pcum > Ia, (Pcum - Ia) ** 2 / (Pcum + 0.8 * S_), 0.0)
    return np.diff(Qcum), Pcum, S_, Ia


def scs_uh(A_km2, Tc_min, dt_h, n_steps):
    """SCS dimensionless unit hydrograph (TR-55 table 3-3), normalised to 1 mm."""
    Tp = dt_h / 2 + 0.6 * Tc_min / 60.0            # hours
    qp = 0.208 * A_km2 / Tp                        # m3/s per mm
    r_tab = np.array([0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0, 1.1, 1.2, 1.3, 1.4,
                      1.5, 1.6, 1.7, 1.8, 1.9, 2.0, 2.2, 2.4, 2.6, 2.8, 3.0, 3.5, 4.0, 4.5, 5.0])
    q_tab = np.array([0, .015, .075, .160, .280, .430, .600, .770, .890, .970, 1.000, .980,
                      .920, .840, .750, .660, .560, .460, .380, .310, .250, .150, .090, .055,
                      .035, .020, .005, .001, 0, 0])
    t = np.arange(n_steps) * dt_h
    q = np.interp(t / Tp, r_tab, q_tab, left=0.0, right=0.0) * qp
    vol = q.sum() * dt_h * 3600 / (A_km2 * 1e6) * 1000
    if vol > 0:
        q = q * (1.0 / vol)
    return q, Tp, qp


dt_h = 0.5
results = {}
for t in T_ret:
    for src, dmap in (("published", depth_pub), ("gev_era5", depth_gev)):
        P = dmap[t]
        exc, Pcum, S_, Ia = scs_excess(P, CN, dt_h)
        uh, Tp, qp = scs_uh(A, Tc, dt_h, 200)
        Q = np.convolve(exc, uh)[:200]
        results.setdefault(str(t), {})[src] = {
            "P24_mm": round(float(P), 2),
            "excess_mm": round(float(exc.sum()), 2),
            "runoff_coeff": round(float(exc.sum() / P), 3),
            "volume_Mm3": round(float(exc.sum() / 1000 * A), 2),
            "peak_m3s": round(float(Q.max()), 1),
            "time_to_peak_h": round(float(np.argmax(Q) * dt_h), 1),
            "hydrograph": [round(float(x), 1) for x in Q],
        }
    print("T=%3d yr  published P=%.1f Qpk=%.0f  |  ERA5 P=%.1f Qpk=%.0f" %
          (t, depth_pub[t], results[str(t)]["published"]["peak_m3s"],
           depth_gev[t], results[str(t)]["gev_era5"]["peak_m3s"]))

S_ = 25400 / CN - 254
out = {
    "basin": {"area_km2": A, "CN": CN, "S_mm": round(float(S_), 1),
              "Ia_mm": round(float(0.2 * S_), 1)},
    "channel": {"length_m": round(float(L), 0), "slope_10_85": round(float(S_ch), 5),
                "slope_overall": round(float(S_ch_all), 5)},
    "time_of_concentration_min": {"kirpich_channel_slope": round(float(tc_kirpich), 0),
                                  "kirpich_basin_slope": round(float(tc_kirpich_basin), 0),
                                  "giandotti": round(float(tc_giandotti), 0),
                                  "velocity_manning": round(float(tc_velocity), 0),
                                  "adopted": round(float(Tc), 0),
                                  "adopted_formula": "Giandotti (area, flow length, relief)"},
    "lag_min": round(float(lag), 0),
    "unit_hydrograph": {"Tp_h": round(float(Tp), 2), "qp_m3s_per_mm": round(float(qp), 2),
                        "dt_h": dt_h},
    "design_storm": {"pattern": "SCS Type II, 24 h, 10-30 min steps",
                     "published_source": rain["source"],
                     "depths_published_mm": depth_pub,
                     "depths_gev_era5_mm": {k: round(v, 2) for k, v in depth_gev.items()},
                     "era5_n_years": int(len(am))},
    "results": results,
}
# ---- sensitivity of peak discharge to Tc
sens = {}
for name, tcv in (("tc_331_kirpich_basin", tc_kirpich_basin), ("tc_767_giandotti", tc_giandotti),
                  ("tc_932_kirpich_channel", tc_kirpich)):
    row = {}
    for t in T_ret:
        exc, _, _, _ = scs_excess(depth_pub[t], CN, dt_h)
        uh, Tp_, _ = scs_uh(A, tcv, dt_h, 200)
        Q = np.convolve(exc, uh)[:200]
        row[str(t)] = round(float(Q.max()), 1)
    sens[name] = row
out["peak_sensitivity_to_Tc"] = sens
print("peak sensitivity to Tc:", json.dumps(sens))
json.dump(out, open(f"{OUT}/hydrology.json", "w"), indent=1)
print("saved hydrology.json")
