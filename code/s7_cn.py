"""Step 7: curve numbers. ESA WorldCover 30 m x hydrologic soil group -> CN (AMC II)."""
import json, sys
import numpy as np, rasterio
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from scipy.spatial import cKDTree

sys.path.insert(0, "/downloads/tabuk/code")
import hydro

OUT = "/downloads/tabuk/work"
m = json.load(open(f"{OUT}/big90_meta.json"))
res90 = m["res"]
basin90 = np.load(f"{OUT}/basin90.npy")
W90, E90, S90, N90 = m["bbox"]
rows90, cols90 = m["shape"]

rr, cc = np.where(basin90)
pad = 4
lon0 = W90 + (cc.min() - pad) * res90; lon1 = W90 + (cc.max() + pad) * res90
lat1 = N90 - (rr.min() - pad) * res90; lat0 = N90 - (rr.max() + pad) * res90
RES = 1 / 3600.0                      # 30 m
cols = int(round((lon1 - lon0) / RES)); rows = int(round((lat1 - lat0) / RES))
print("30 m window", rows, cols, "lon %.3f-%.3f lat %.3f-%.3f" % (lon0, lon1, lat0, lat1))
lon30 = lon0 + (np.arange(cols) + .5) * RES
lat30 = lat1 - (np.arange(rows) + .5) * RES

# ---- land cover (ESA WorldCover 2021 v200), resampled to 30 m
with rasterio.open("/downloads/tabuk/raw/ESA_WorldCover_10m_2021_v200_N27E036_Map.tif") as ds:
    win = from_bounds(lon0, lat0, lon1, lat1, ds.transform)
    lc = ds.read(1, window=win, out_shape=(rows, cols), resampling=Resampling.nearest)
print("land cover classes", dict(zip(*np.unique(lc, return_counts=True))))

# ---- HSG from SoilGrids lattice points
pts = json.load(open(f"{OUT}/hsg_points.json"))
hsg_code = {"A": 1, "B": 2, "C": 3, "D": 4}
plat = sorted(set(round(p["lat"], 4) for p in pts))
plon = sorted(set(round(p["lon"], 4) for p in pts))
grid = np.full((len(plat), len(plon)), np.nan)
for p in pts:
    grid[plat.index(round(p["lat"], 4)), plon.index(round(p["lon"], 4))] = hsg_code[p["hsg"]]
if np.isnan(grid).any():
    from scipy import ndimage as _nd
    idx = _nd.distance_transform_edt(np.isnan(grid), return_distances=False, return_indices=True)
    grid = grid[tuple(idx)]
from scipy.ndimage import zoom as _zoom
hz = np.clip(_zoom(grid, (rows / grid.shape[0], cols / grid.shape[1]), order=1), 1, 4)
hsg = np.rint(hz[:rows, :cols]).astype("uint8")
print("HSG grid classes", dict(zip(*np.unique(hsg, return_counts=True))))

# ---- TR-55 curve numbers (AMC II), USDA-NRCS TR-55 (1986) Table 2-2
CN = {
    10: {"name": "Tree cover", "A": 36, "B": 60, "C": 73, "D": 79},      # woods, fair
    20: {"name": "Shrubland", "A": 35, "B": 56, "C": 70, "D": 77},       # brush-weed, fair
    30: {"name": "Grassland", "A": 49, "B": 69, "C": 79, "D": 84},       # pasture, fair
    40: {"name": "Cropland", "A": 67, "B": 78, "C": 85, "D": 89},        # row crops, straight row, good
    50: {"name": "Built-up", "A": 61, "B": 75, "C": 83, "D": 87},        # residential 1/4 acre
    60: {"name": "Bare / sparse", "A": 55, "B": 72, "C": 81, "D": 86},   # desert shrub, fair
    70: {"name": "Snow / ice", "A": 90, "B": 90, "C": 90, "D": 90},
    80: {"name": "Water", "A": 98, "B": 98, "C": 98, "D": 98},
    90: {"name": "Wetland", "A": 85, "B": 85, "C": 85, "D": 85},
    95: {"name": "Mangrove", "A": 85, "B": 85, "C": 85, "D": 85},
    100: {"name": "Moss / lichen", "A": 60, "B": 70, "C": 78, "D": 82},
}
hsg_letter = {1: "A", 2: "B", 3: "C", 4: "D"}
cn = np.zeros((rows, cols), "float32")
unknown = []
for code, d in CN.items():
    msk = lc == code
    if not msk.any():
        continue
    for k, L in hsg_letter.items():
        sub = msk & (hsg == k)
        if sub.any():
            cn[sub] = d[L]
present = set(np.unique(lc).tolist()) - set(CN)
if present:
    unknown = sorted(present)
    print("land-cover classes without a CN entry:", unknown)

# ---- basin mask on the 30 m grid
b = basin90.astype("uint8")
with rasterio.open("/tmp/_b.tif", "w", driver="GTiff", height=rows90, width=cols90,
                   count=1, dtype="uint8", crs="EPSG:4326",
                   transform=rasterio.transform.from_origin(W90, N90, res90, res90)) as dst:
    dst.write(b, 1)
with rasterio.open("/tmp/_b.tif") as ds:
    win = from_bounds(lon0, lat0, lon1, lat1, ds.transform)
    bmask = ds.read(1, window=win, out_shape=(rows, cols),
                    resampling=Resampling.nearest).astype(bool)
print("basin cells at 30 m", bmask.sum())

cellarea = (RES * 111320) * (RES * 110574 * np.cos(np.radians(lat30)))  # m2 per row
w = np.repeat(cellarea[:, None], cols, axis=1)
area_km2 = (w[bmask].sum()) / 1e6
cn_w = (cn[bmask] * w[bmask]).sum() / w[bmask].sum()
print("basin area at 30 m %.1f km2 ; area-weighted CN %.2f" % (area_km2, cn_w))

# distribution of CN and land cover inside the basin
vals, counts = np.unique(cn[bmask], return_counts=True)
dist = {float(v): float(c * 0) for v, c in zip(vals, counts)}
lc_names = {10: "Tree cover", 20: "Shrubland", 30: "Grassland", 40: "Cropland",
            50: "Built-up", 60: "Bare / sparse", 70: "Snow / ice", 80: "Water",
            90: "Wetland", 95: "Mangrove", 100: "Moss / lichen"}
lc_frac = {}
for code in np.unique(lc[bmask]):
    frac = w[bmask & (lc == code)].sum() / w[bmask].sum()
    lc_frac[lc_names.get(int(code), str(code))] = round(float(frac) * 100, 2)
print("land cover (% of basin):", lc_frac)
hsg_frac = {}
for k, L in hsg_letter.items():
    f = w[bmask & (hsg == k)].sum() / w[bmask].sum()
    hsg_frac[L] = round(float(f) * 100, 2)
print("HSG (% of basin):", hsg_frac)

np.save(f"{OUT}/cn30.npy", cn)
np.save(f"{OUT}/hsg30.npy", hsg)
np.save(f"{OUT}/lc30.npy", lc)
np.save(f"{OUT}/basin30.npy", bmask)
json.dump({"window": [lon0, lon1, lat0, lat1], "res": RES, "shape": [rows, cols],
           "cn_weighted": round(float(cn_w), 2), "area_km2_30m": round(float(area_km2), 1),
           "land_cover_pct": lc_frac, "hsg_pct": hsg_frac,
           "unknown_lc_classes": unknown,
           "cn_table": {str(k): v for k, v in CN.items()}},
          open(f"{OUT}/cn_stats.json", "w"), indent=1)
print("saved cn30.npy")
