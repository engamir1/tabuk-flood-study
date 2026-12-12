"""Step 1: build a coarse (90 m) DEM mosaic around Tabuk, fill sinks, D8 flow
accumulation, and save a hillshade + drainage overlay to inspect the wadis."""
import heapq, json, os
import numpy as np
import rasterio
from rasterio.windows import from_bounds

RAW = "/downloads/tabuk/raw"
OUT = "/downloads/tabuk/work"
os.makedirs(OUT, exist_ok=True)

TILES = ["Copernicus_DSM_COG_10_N27_00_E036_00_DEM.tif",
         "Copernicus_DSM_COG_10_N28_00_E036_00_DEM.tif",
         "Copernicus_DSM_COG_10_N28_00_E037_00_DEM.tif"]

W, E, S, N = 35.98, 37.0, 27.90, 28.90   # study region (Tabuk + surroundings)


def read_mosaic(bbox, dec=1):
    W, E, S, N = bbox
    arr = None
    prof = None
    for t in TILES:
        with rasterio.open(os.path.join(RAW, t)) as ds:
            tb = ds.bounds
            if tb.right <= W or tb.left >= E or tb.top <= S or tb.bottom >= N:
                continue
            win = from_bounds(max(W, tb.left), max(S, tb.bottom),
                              min(E, tb.right), min(N, tb.top), ds.transform)
            a = ds.read(1, window=win).astype("float32")
            tr = ds.window_transform(win)
            res = abs(tr.a)
            if arr is None:
                # allocate full grid at this tile's resolution
                rows = int(round((N - S) / res))
                cols = int(round((E - W) / res))
                arr = np.full((rows, cols), np.nan, "float32")
            r0 = int(round((N - tr.f) / res))
            c0 = int(round((tr.c - W) / res))
            arr[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a
            prof = dict(crs=ds.crs, res=abs(tr.a))
    if dec > 1:
        rows = (arr.shape[0] // dec) * dec
        cols = (arr.shape[1] // dec) * dec
        arr = arr[:rows, :cols].reshape(rows // dec, dec, cols // dec, dec)
        arr = np.nanmean(arr, axis=(1, 3)).astype("float32")
    res = prof["res"] * dec
    transform = rasterio.transform.from_origin(W, N, res, res)
    return arr, transform, res


def fill_sinks(dem):
    """Priority-flood (Barnes et al. 2014) with epsilon."""
    rows, cols = dem.shape
    out = np.full(dem.shape, np.inf, "float32")
    closed = np.zeros(dem.shape, bool)
    h = []
    # seed: all border cells
    for r in range(rows):
        for c in (0, cols - 1):
            heapq.heappush(h, (dem[r, c], r, c))
            closed[r, c] = True
    for c in range(cols):
        for r in (0, rows - 1):
            if not closed[r, c]:
                heapq.heappush(h, (dem[r, c], r, c))
                closed[r, c] = True
    eps = 1e-4
    nb = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    while h:
        e, r, c = heapq.heappop(h)
        out[r, c] = e
        for dr, dc in nb:
            rr, cc = r + dr, c + dc
            if 0 <= rr < rows and 0 <= cc < cols and not closed[rr, cc]:
                closed[rr, cc] = True
                heapq.heappush(h, (max(dem[rr, cc], e + eps), rr, cc))
    return out


def d8(filled):
    rows, cols = filled.shape
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    dist = [np.sqrt(2), 1, np.sqrt(2), 1, 1, np.sqrt(2), 1, np.sqrt(2)]
    pad = np.pad(filled, 1, constant_values=np.inf)
    best = np.full(filled.shape, -1, "int8")
    bestslope = np.zeros(filled.shape, "float32")
    for k, ((dr, dc), d) in enumerate(zip(nb, dist)):
        nbv = pad[1 + dr:1 + dr + rows, 1 + dc:1 + dc + cols]
        slope = (filled - nbv) / d
        m = (slope > bestslope) & np.isfinite(nbv)
        bestslope[m] = slope[m]
        best[m] = k
    # flat cells: point to the lowest neighbour (filled surface is monotone so
    # eps slope guarantees a direction except at the border)
    return best, bestslope


def flow_acc(dirs, order):
    """dirs: int8 index into 8-neighbour list, -1 = outlet. order: cell ids sorted
    by descending filled elevation (valid topological order on a filled DEM)."""
    rows, cols = dirs.shape
    flat = dirs.ravel()
    dr = np.array([-1, -1, -1, 0, 0, 1, 1, 1])
    dc = np.array([-1, 0, 1, -1, 1, -1, 0, 1])
    acc = np.ones(flat.size, "float32")
    for idx in order:
        d = flat[idx]
        if d < 0:
            continue
        r, c = divmod(int(idx), cols)
        rr, cc = r + dr[d], c + dc[d]
        if 0 <= rr < rows and 0 <= cc < cols:
            acc[rr * cols + cc] += acc[idx]
    return acc.reshape(rows, cols)


if __name__ == "__main__":
    dem, tr, res = read_mosaic((W, E, S, N), dec=3)
    print("grid", dem.shape, "res", res, "min/max", np.nanmin(dem), np.nanmax(dem))
    dem = np.nan_to_num(dem, nan=float(np.nanmedian(dem)))
    filled = fill_sinks(dem)
    dirs, slope = d8(filled)
    order = np.argsort(filled.ravel())[::-1]
    acc = flow_acc(dirs, order)
    np.save(os.path.join(OUT, "coarse_dem.npy"), dem)
    np.save(os.path.join(OUT, "coarse_filled.npy"), filled)
    np.save(os.path.join(OUT, "coarse_dirs.npy"), dirs)
    np.save(os.path.join(OUT, "coarse_acc.npy"), acc)
    json.dump({"bbox": [W, E, S, N], "res": res, "shape": list(dem.shape)},
              open(os.path.join(OUT, "coarse_meta.json"), "w"))

    # where does the drainage enter the city?  report strongest channels in a
    # box around Tabuk city centre (28.3838N, 36.5550E)
    rows, cols = dem.shape
    lon = W + (np.arange(cols) + 0.5) * res
    lat = N - (np.arange(rows) + 0.5) * res
    cell = res * 111320.0
    city = (lon > 36.42) & (lon < 36.72)
    cityr = (lat > 28.30) & (lat < 28.50)
    sub = acc[np.ix_(cityr, city)]
    print("max acc in city box (km2):", float(sub.max()) * cell * cell / 1e6)
    # top channels: local maxima of accumulation on a 1 km grid
    idx = np.argsort(acc.ravel())[::-1][:4000]
    pts = []
    for i in idx:
        r, c = divmod(int(i), cols)
        if city[c] and cityr[r]:
            pts.append((round(float(lon[c]), 4), round(float(lat[r]), 4),
                        round(float(acc[r, c]) * cell * cell / 1e6, 1)))
    seen = []
    for p in pts:
        if all(abs(p[0] - q[0]) > 0.02 or abs(p[1] - q[1]) > 0.02 for q in seen):
            seen.append(p)
        if len(seen) >= 25:
            break
    print("strong channels inside city box (lon,lat,km2):")
    for p in seen:
        print("   ", p)
