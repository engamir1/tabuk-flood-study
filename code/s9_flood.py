"""Step 9: HAND-based inundation (HAND + synthetic rating curves from 30 m DEM).

HEC-RAS has no Linux build here, so the hydraulic step is an open alternative:
Height Above Nearest Drainage (Nobre et al. 2016) with reach-wise synthetic rating
curves built from the real 30 m cross-sections and Manning's equation
(normal depth; no backwater, no 2-D effects).
"""
import json, sys
import numpy as np, rasterio
from rasterio.windows import from_bounds
from rasterio.enums import Resampling

sys.path.insert(0, "/downloads/tabuk/code")
import hydro

OUT = "/downloads/tabuk/work"
m = json.load(open(f"{OUT}/big90_meta.json"))
W90, E90, S90, N90 = m["bbox"]; res90 = m["res"]; rows90, cols90 = m["shape"]
dem90 = np.load(f"{OUT}/big90_dem.npy")
dirs90 = np.load(f"{OUT}/big90_dir.npy")
acc90 = np.load(f"{OUT}/big90_acc.npy")
path90 = np.load(f"{OUT}/mainstem90.npy")
hydro_stats = json.load(open(f"{OUT}/hydrology.json"))
cellkm = (res90 * 111320) ** 2 / 1e6

# ---- corridor: outlet north-west through the city
COR = (36.40, 36.78, 28.32, 28.52)
lon0, lon1, lat0, lat1 = COR
RES = 1 / 3600.0
cols = int(round((lon1 - lon0) / RES)); rows = int(round((lat1 - lat0) / RES))
lon = lon0 + (np.arange(cols) + .5) * RES
lat = lat1 - (np.arange(rows) + .5) * RES
print("corridor", rows, cols)

# 30 m DEM
tiles = ["Copernicus_DSM_COG_10_N28_00_E036_00_DEM.tif"]
with rasterio.open(f"/downloads/tabuk/raw/{tiles[0]}") as ds:
    win = from_bounds(lon0, lat0, lon1, lat1, ds.transform)
    dem = ds.read(1, window=win, out_shape=(rows, cols),
                  resampling=Resampling.bilinear).astype("float32")
print("dem", dem.shape, float(np.nanmin(dem)), float(np.nanmax(dem)))

# ---- flow directions: upsample the 90 m D8 to 30 m (3x3 block replication)
r0 = int(round((N90 - lat1) / res90)); c0 = int(round((lon0 - W90) / res90))
d90 = dirs90[r0:r0 + rows // 3 + 1, c0:c0 + cols // 3 + 1]
dirs = np.repeat(np.repeat(d90, 3, axis=0), 3, axis=1)[:rows, :cols]
a90 = acc90[r0:r0 + rows // 3 + 1, c0:c0 + cols // 3 + 1]
acc30 = np.repeat(np.repeat(a90, 3, axis=0), 3, axis=1)[:rows, :cols]
print("dirs", dirs.shape, "channel cells (>=200 km2)", int((acc30 * cellkm >= 200).sum()))

# ---- HAND via pointer jumping
chan = acc30 * cellkm >= 200.0
ref = np.where(chan, dem, np.nan).astype("float64")
flat = dirs.ravel()
idx = np.arange(rows * cols).reshape(rows, cols)
nxt = np.full(rows * cols, -1, "int64")
ok = flat >= 0
rr = np.arange(rows * cols) // cols; cc = np.arange(rows * cols) % cols
r2 = rr[ok] + hydro.NDR[flat[ok]]; c2 = cc[ok] + hydro.NDC[flat[ok]]
good = (r2 >= 0) & (r2 < rows) & (c2 >= 0) & (c2 < cols)
nxt[ok] = -1
nxt[np.where(ok)[0][good]] = r2[good] * cols + c2[good]
reff = ref.ravel(); nx = nxt.copy()
for _ in range(60):
    hole = np.isnan(reff) & (nx >= 0)
    if not hole.any():
        break
    reff[hole] = reff[nx[hole]]
    nx[hole] = nx[nx[hole]]
hand = (dem - reff.reshape(rows, cols)).astype("float32")
print("HAND computed; cells with HAND:", int(np.isfinite(hand).sum()),
      "max HAND %.1f" % float(np.nanmax(hand[np.isfinite(hand)])))
np.save(f"{OUT}/corr_dem30.npy", dem); np.save(f"{OUT}/corr_hand30.npy", hand)
json.dump({"bbox": list(COR), "res": RES, "shape": [rows, cols]},
          open(f"{OUT}/corr_meta.json", "w"))

# ---- urban reach: walk DOWNSTREAM from the basin outlet (the wadi continues
# north-west through the city, outside the basin that was delineated above)
oi = int(path90[0])
cur = oi
pts = []
for _ in range(4000):
    r, c = divmod(cur, cols90)
    lo = W90 + (c + .5) * res90; la = N90 - (r + .5) * res90
    if not (lon0 - 0.01 < lo < lon1 + 0.01 and lat0 - 0.01 < la < lat1 + 0.01):
        break
    pts.append((lo, la))
    d = dirs90[r, c]
    if d < 0:
        break
    rr2, cc2 = r + hydro.NDR[d], c + hydro.NDC[d]
    if not (0 <= rr2 < rows90 and 0 <= cc2 < cols90):
        break
    cur = rr2 * cols90 + cc2
keep = np.array(pts)
seg = np.concatenate([[0], np.cumsum(np.hypot(np.diff(keep[:, 0]) * 111320 * np.cos(np.radians(28.4)),
                                              np.diff(keep[:, 1]) * 110574))])
print("urban reach points", len(keep), "length %.1f km" % (seg[-1] / 1000))
REACH_LEN = seg[-1]

nreach = max(4, int(REACH_LEN / 1500.0))
reach_id = np.minimum((np.arange(len(keep)) * nreach // len(keep)), nreach - 1)
mid = np.array([[keep[reach_id == k][:, 0].mean(), keep[reach_id == k][:, 1].mean()]
                for k in range(nreach)])

# assign every corridor cell to the nearest reach centre (within 900 m)
gx, gy = np.meshgrid(lon, lat)
px = gx.ravel(); py = gy.ravel()
dm = np.full(px.size, np.inf); ass = np.full(px.size, -1)
for k in range(nreach):
    dk = np.hypot((px - mid[k, 0]) * 111320 * np.cos(np.radians(28.4)),
                  (py - mid[k, 1]) * 110574)
    m2 = dk < dm
    dm[m2] = dk[m2]; ass[m2] = k
ass = ass.reshape(rows, cols); dm = dm.reshape(rows, cols)
print("cells per reach", [int(((ass == k) & (dm < 600)).sum()) for k in range(nreach)])

# local bed elevation and slope per reach
def z_at(lo, la):
    i = int(np.clip((lat1 - la) / RES, 0, rows - 1)); j = int(np.clip((lo - lon0) / RES, 0, cols - 1))
    return float(dem[i, j])
bed = np.array([min(z_at(lo, la) for lo, la in keep[reach_id == k]) if (reach_id == k).any()
                else np.nan for k in range(nreach)])
seg_len = REACH_LEN / nreach
slope = np.zeros(nreach)
for k in range(nreach):
    if k < nreach - 1:
        slope[k] = (bed[k] - bed[k + 1]) / seg_len
    else:
        slope[k] = slope[k - 1]
slope = np.clip(np.abs(slope), 2e-4, 0.01)
print("bed elevations", np.round(bed, 1), "slopes", np.round(slope, 5))

NMAN = 0.045
cell_m = RES * 111320.0
cell_area = cell_m * RES * 110574.0 * np.cos(np.radians(28.4))
stages = np.arange(0.0, 8.01, 0.1)
rating = np.zeros((nreach, stages.size))
ncell = np.zeros(nreach, int)
for k in range(nreach):
    msk = (ass == k) & (dm < 700) & np.isfinite(hand)
    hh = hand[msk]
    ncell[k] = hh.size
    if hh.size < 20:
        continue
    for i, h in enumerate(stages):
        depth = h - hh
        wet = depth > 0
        if not wet.any():
            continue
        A = (depth[wet] * cell_area).sum() / (seg_len)     # m2
        Wd = wet.sum() * cell_area / seg_len                # m
        P = Wd + 2 * h
        R = A / max(P, 1e-3)
        rating[k, i] = (1.0 / NMAN) * A * R ** (2.0 / 3.0) * np.sqrt(slope[k])
print("rating curves: Q at h=1..5 m for reach 0:", np.round(np.interp([1, 2, 3, 4, 5],
      stages, rating[0]), 1))

# ---- invert the rating curve for the design flows
design = {t: hydro_stats["results"][str(t)]["published"]["peak_m3s"] for t in (10, 25, 50, 100)}
inund = {}
stages_by_t = {}
for t, Q in design.items():
    depth = np.zeros((rows, cols), "float32")
    wse = np.full(nreach, np.nan)
    for k in range(nreach):
        Qh = rating[k]
        if Qh.max() <= 0 or ncell[k] < 800:
            h = np.nan
        elif Qh.max() <= Q:                      # extrapolate the last segment
            i = int(np.argmax(Qh))
            h = float(stages[i] + (Q - Qh[i]) / max(Qh[i] - Qh[i - 1], 1e-6) * (stages[i] - stages[i - 1]))
        else:
            h = float(np.interp(Q, Qh, stages))
        wse[k] = bed[k] + h if np.isfinite(h) else np.nan
        if not np.isfinite(h):
            continue
        msk = (ass == k) & (dm < 600) & np.isfinite(hand)
        depth[msk] = np.clip(h - hand[msk], 0, None)
    inund[t] = depth
    stages_by_t[str(t)] = [None if not np.isfinite(x) else round(float(x), 3) for x in (wse - bed)]
    wet = depth > 0.05
    area_km2 = wet.sum() * cell_area / 1e6
    print("T=%3d Q=%5.0f m3/s -> stage per reach %s m; inundated %.2f km2; max depth %.2f m" %
          (t, Q, np.round(wse - bed, 2), area_km2, float(depth.max())))
    inund[t] = depth

np.savez_compressed(f"{OUT}/inundation.npz", **{f"d{t}": inund[t] for t in inund})
res_json = {}
for t in design:
    d = inund[t]
    res_json[str(t)] = {
        "Q_m3s": design[t],
        "max_depth_m": round(float(d.max()), 2),
        "area_km2": round(float((d > 0.05).sum() * cell_area / 1e6), 2),
        "area_gt_0p5m_km2": round(float((d > 0.5).sum() * cell_area / 1e6), 2),
        "mean_depth_wet_m": round(float(d[d > 0.05].mean()), 2) if (d > 0.05).any() else 0,
    }
json.dump({"design": res_json, "stage_per_reach_m": stages_by_t,
           "reach_midpoints": [[round(float(x), 5), round(float(y), 5)] for x, y in mid],
           "reach_length_m": round(float(seg_len), 0),
           "manning_n": NMAN, "n_reaches": nreach,
           "reach_bed_m": [round(float(b), 1) for b in bed],
           "reach_slope": [round(float(s), 5) for s in slope],
           "method": "HAND (Nobre et al. 2016) + reach-wise synthetic rating curves, Manning normal depth"},
          open(f"{OUT}/hydraulics.json", "w"), indent=1)
print(json.dumps(res_json, indent=1))
