"""Step 6: soils. SoilGrids v2.0 point queries on a lattice -> texture -> HSG."""
import json, math, os, sys
from concurrent.futures import ThreadPoolExecutor
import urllib.request
import numpy as np

OUT = "/downloads/tabuk/work"
W, E, S, N = 36.60, 37.12, 27.70, 28.42
STEP = 0.04
lons = np.arange(W, E + 1e-9, STEP)
lats = np.arange(S, N + 1e-9, STEP)
pts = [(round(float(lo), 4), round(float(la), 4)) for la in lats for lo in lons]
print("points", len(pts))

BASE = ("https://rest.isric.org/soilgrids/v2.0/properties/query?lon={lon}&lat={lat}"
        "&property=sand&property=clay&property=silt&depth=0-5cm&depth=5-15cm&value=mean")


def fetch(p):
    lo, la = p
    url = BASE.format(lon=lo, lat=la)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=45) as r:
                d = json.load(r)
            out = {}
            for layer in d["properties"]["layers"]:
                vals = [dd["values"]["mean"] for dd in layer["depths"]
                        if dd["values"]["mean"] is not None]
                out[layer["name"]] = float(np.mean(vals)) / 10.0 if vals else None
            return (lo, la, out.get("sand"), out.get("clay"), out.get("silt"))
        except Exception as e:
            if attempt == 2:
                return (lo, la, None, None, None)
    return (lo, la, None, None, None)


with ThreadPoolExecutor(max_workers=14) as ex:
    res = list(ex.map(fetch, pts))
ok = [r for r in res if r[2] is not None]
print("fetched", len(ok), "of", len(res))
json.dump({"lattice": {"W": W, "E": E, "S": S, "N": N, "step": STEP},
           "points": res}, open(f"{OUT}/soilgrids_points.json", "w"))
s = np.array([r[2] for r in ok]); c = np.array([r[3] for r in ok]); si = np.array([r[4] for r in ok])
print("sand %%/clay %%/silt %%: %.0f/%.0f/%.0f  (means)" % (s.mean(), c.mean(), si.mean()))


def texture(sand, clay, silt):
    """USDA texture class (simplified, boundaries after USDA-NRCS)."""
    if clay >= 40 and silt >= 40: return "silty clay"
    if clay >= 40 and sand >= 45: return "sandy clay"
    if clay >= 40: return "clay"
    if clay >= 35 and sand >= 45: return "sandy clay"
    if clay >= 27 and sand <= 20: return "silty clay loam"
    if clay >= 27 and sand >= 45: return "sandy clay loam"
    if clay >= 27: return "clay loam"
    if clay >= 20 and sand >= 45: return "sandy clay loam"
    if silt >= 80 and clay < 12: return "silt"
    if silt >= 50 and clay >= 12: return "silt loam"
    if clay >= 18: return "loam"
    if sand >= 85 and clay < 10: return "sand"
    if sand >= 70: return "loamy sand"
    if sand >= 43: return "sandy loam"
    return "loam"


HSG = {"sand": "A", "loamy sand": "A", "sandy loam": "A",
       "loam": "B", "silt loam": "B", "silt": "B",
       "sandy clay loam": "C", "clay loam": "C", "silty clay loam": "C",
       "sandy clay": "D", "silty clay": "D", "clay": "D"}

rows = []
for lo, la, sa, cl, si in res:
    if sa is None:
        continue
    t = texture(sa, cl, si)
    rows.append({"lon": lo, "lat": la, "sand": sa, "clay": cl, "silt": si,
                 "texture": t, "hsg": HSG[t]})
from collections import Counter
cnt = Counter(r["hsg"] for r in rows)
print("HSG counts", dict(cnt), "textures", dict(Counter(r["texture"] for r in rows)))
json.dump(rows, open(f"{OUT}/hsg_points.json", "w"), indent=0)
