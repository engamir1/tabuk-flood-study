"""Build the 90 m routing on the enlarged domain (cached to work/)."""
import json, os, sys, time
import numpy as np
from scipy import ndimage

sys.path.insert(0, "/downloads/tabuk/code")
import hydro

BIG = (35.90, 37.60, 27.30, 29.00)   # W E S N
W, E, S, N = BIG
OUT = "/downloads/tabuk/work"
DEC = 3                              # 30 m -> 90 m

hydro.TILES = ["Copernicus_DSM_COG_10_N26_00_E036_00_DEM.tif",
               "Copernicus_DSM_COG_10_N26_00_E037_00_DEM.tif",
               "Copernicus_DSM_COG_10_N26_00_E038_00_DEM.tif",
               "Copernicus_DSM_COG_10_N27_00_E036_00_DEM.tif",
               "Copernicus_DSM_COG_10_N27_00_E037_00_DEM.tif",
               "Copernicus_DSM_COG_10_N27_00_E038_00_DEM.tif",
               "Copernicus_DSM_COG_10_N28_00_E036_00_DEM.tif",
               "Copernicus_DSM_COG_10_N28_00_E037_00_DEM.tif",
               "Copernicus_DSM_COG_10_N28_00_E038_00_DEM.tif"]

t0 = time.time()
dem, tr, res = hydro.read_mosaic(BIG, dec=DEC)
print("mosaic", dem.shape, "res", res, "%.1fs" % (time.time() - t0))
nan = np.isnan(dem)
print("NaN cells", nan.sum())
if nan.any():
    idx = ndimage.distance_transform_edt(nan, return_distances=False, return_indices=True)
    dem = dem[tuple(idx)]
np.save(f"{OUT}/big90_dem.npy", dem)
json.dump({"bbox": list(BIG), "res": res, "shape": list(dem.shape)},
          open(f"{OUT}/big90_meta.json", "w"))

t0 = time.time()
filled = hydro.fill_sinks(dem.astype("float32"), eps=2e-3)
print("filled %.1fs" % (time.time() - t0))
np.save(f"{OUT}/big90_filled.npy", filled)

t0 = time.time()
dirs = hydro.d8(filled)
print("d8 %.1fs" % (time.time() - t0))
np.save(f"{OUT}/big90_dir.npy", dirs)

t0 = time.time()
acc = hydro.flow_acc(dirs, np.argsort(filled.ravel())[::-1])
print("acc %.1fs" % (time.time() - t0))
np.save(f"{OUT}/big90_acc.npy", acc)
cellkm = (res * 111320) ** 2 / 1e6
out = dirs.ravel() < 0
print("check: outlets %d, sum acc %.0f, ncells %d" %
      (out.sum(), acc.ravel()[out].sum(), filled.size))
print("max uparea %.0f km2" % (acc.max() * cellkm))
r, c = np.unravel_index(np.argmax(acc), acc.shape)
print("at lon %.4f lat %.4f" % (W + (c + .5) * res, N - (r + .5) * res))
