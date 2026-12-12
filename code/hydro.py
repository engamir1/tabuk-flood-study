"""Reusable DEM / flow-routing helpers (pure numpy + rasterio)."""
import heapq, os
import numpy as np
import rasterio
from rasterio.windows import from_bounds

RAW = "/downloads/tabuk/raw"
TILES = ["Copernicus_DSM_COG_10_N27_00_E036_00_DEM.tif",
         "Copernicus_DSM_COG_10_N28_00_E036_00_DEM.tif",
         "Copernicus_DSM_COG_10_N28_00_E037_00_DEM.tif",
         "Copernicus_DSM_COG_10_N27_00_E037_00_DEM.tif"]
NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
NDR = np.array([n[0] for n in NB]); NDC = np.array([n[1] for n in NB])
NDIST = np.array([np.sqrt(2), 1, np.sqrt(2), 1, 1, np.sqrt(2), 1, np.sqrt(2)])


def read_mosaic(bbox, dec=1):
    W, E, S, N = bbox
    arr = None
    res = None
    for t in TILES:
        p = os.path.join(RAW, t)
        if not os.path.exists(p):
            continue
        with rasterio.open(p) as ds:
            tb = ds.bounds
            if tb.right <= W or tb.left >= E or tb.top <= S or tb.bottom >= N:
                continue
            win = from_bounds(max(W, tb.left), max(S, tb.bottom),
                              min(E, tb.right), min(N, tb.top), ds.transform)
            a = ds.read(1, window=win).astype("float32")
            tr = ds.window_transform(win)
            res = abs(tr.a)
            if arr is None:
                rows = int(round((N - S) / res)); cols = int(round((E - W) / res))
                arr = np.full((rows, cols), np.nan, "float32")
            r0 = int(round((N - tr.f) / res)); c0 = int(round((tr.c - W) / res))
            r1 = min(r0 + a.shape[0], arr.shape[0]); c1 = min(c0 + a.shape[1], arr.shape[1])
            arr[r0:r1, c0:c1] = a[:r1 - r0, :c1 - c0]
    if dec > 1:
        rows = (arr.shape[0] // dec) * dec; cols = (arr.shape[1] // dec) * dec
        a = arr[:rows, :cols].reshape(rows // dec, dec, cols // dec, dec)
        cnt = np.isfinite(a).sum(axis=(1, 3))
        s = np.nansum(a, axis=(1, 3))
        arr = np.where(cnt > 0, s / np.maximum(cnt, 1), np.nan).astype("float32")
        res = res * dec
    transform = rasterio.transform.from_origin(W, N, res, res)
    return arr, transform, res


def fill_sinks(dem, eps=1e-3):
    rows, cols = dem.shape
    out = np.full(dem.shape, np.inf, "float32")
    closed = np.zeros(dem.shape, bool)
    h = []
    push = heapq.heappush
    for r in range(rows):
        push(h, (dem[r, 0], r, 0)); closed[r, 0] = True
        push(h, (dem[r, cols - 1], r, cols - 1)); closed[r, cols - 1] = True
    for c in range(cols):
        if not closed[0, c]:
            push(h, (dem[0, c], 0, c)); closed[0, c] = True
        if not closed[rows - 1, c]:
            push(h, (dem[rows - 1, c], rows - 1, c)); closed[rows - 1, c] = True
    pop = heapq.heappop
    while h:
        e, r, c = pop(h)
        out[r, c] = e
        for dr, dc in NB:
            rr, cc = r + dr, c + dc
            if 0 <= rr < rows and 0 <= cc < cols and not closed[rr, cc]:
                closed[rr, cc] = True
                push(h, (max(dem[rr, cc], e + eps), rr, cc))
    return out


def d8(filled):
    rows, cols = filled.shape
    pad = np.pad(filled, 1, constant_values=np.inf)
    best = np.full(filled.shape, -1, "int8")
    bestslope = np.zeros(filled.shape, "float32")
    for k, ((dr, dc), d) in enumerate(zip(NB, NDIST)):
        nbv = pad[1 + dr:1 + dr + rows, 1 + dc:1 + dc + cols]
        slope = (filled - nbv) / d
        m = (slope > bestslope) & np.isfinite(nbv)
        bestslope[m] = slope[m]
        best[m] = k
    return best


def flow_acc(dirs, order_flat):
    rows, cols = dirs.shape
    flat = dirs.ravel()
    acc = np.ones(flat.size, "float64")
    for idx in order_flat:
        d = flat[idx]
        if d < 0:
            continue
        r = idx // cols
        c = idx - r * cols
        rr = r + NDR[d]; cc = c + NDC[d]
        if 0 <= rr < rows and 0 <= cc < cols:
            acc[rr * cols + cc] += acc[idx]
    return acc.reshape(rows, cols)


def basin_mask(dirs, order_asc, idx0):
    """Boolean mask of cells draining to flat index idx0 (single pass, downstream
    first). order_asc = argsort of the filled DEM ascending."""
    rows, cols = dirs.shape
    flat = dirs.ravel()
    m = np.zeros(flat.size, bool)
    m[idx0] = True
    dr = NDR; dc = NDC
    for idx in order_asc:
        if m[idx]:
            continue
        d = flat[idx]
        if d < 0:
            continue
        r = idx // cols; c = idx - r * cols
        rr = r + dr[d]; cc = c + dc[d]
        if 0 <= rr < rows and 0 <= cc < cols and m[rr * cols + cc]:
            m[idx] = True
    return m.reshape(rows, cols)


def upstream_mask(dirs, row, col):
    """All cells draining to (row,col), via reverse traversal."""
    rows, cols = dirs.shape
    # build upstream lists on demand: iterate repeatedly is slow, so use a queue
    # over the reverse graph built once.
    flat = dirs.ravel()
    start = row * cols + col
    seen = np.zeros(flat.size, bool)
    seen[start] = True
    stack = [start]
    # reverse adjacency: cell i's downstream is (r+dr, c+dc)
    while stack:
        i = stack.pop()
        r = i // cols; c = i - r * cols
        # look at the 8 neighbours; if their dir points to i, they drain into i
        for k, (dr, dc) in enumerate(NB):
            rr = r - dr; cc = c - dc
            if 0 <= rr < rows and 0 <= cc < cols:
                j = rr * cols + cc
                if not seen[j] and flat[j] >= 0:
                    # direction of j must be the opposite of (dr,dc)
                    d = flat[j]
                    if rr + NDR[d] == r and cc + NDC[d] == c:
                        seen[j] = True
                        stack.append(j)
    return seen.reshape(rows, cols)
