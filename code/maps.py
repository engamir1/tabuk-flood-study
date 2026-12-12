"""Map production for the Tabuk flood demonstration study."""
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, LinearSegmentedColormap
from matplotlib.patches import Patch, Rectangle
from matplotlib.lines import Line2D
import carto
import hydro

HYPSO = LinearSegmentedColormap.from_list("hypso", [
    (0.00, "#cfe3c8"), (0.18, "#e8e0c0"), (0.38, "#e0c99a"),
    (0.58, "#cfa87a"), (0.78, "#b98a6a"), (1.00, "#f2ece6")])


def hillshade_rgb(dem, res, az=315, alt=40, vert=2.2, cmap=HYPSO, vmin=None, vmax=None, blend="overlay"):
    ls = LightSource(azdeg=az, altdeg=alt)
    dx = res * 111320.0
    return ls.shade(np.asarray(dem, "float32"), cmap=cmap, blend_mode=blend,
                    vert_exag=vert, dx=dx, dy=dx,
                    vmin=vmin if vmin is not None else float(np.nanmin(dem)),
                    vmax=vmax if vmax is not None else float(np.nanmax(dem)))


def extent(ax, lon0, lon1, lat0, lat1):
    ax.set_xlim(lon0, lon1); ax.set_ylim(lat0, lat1)


def inset_locator(fig, ne_path, bbox, rect=(0.700, 0.660, 0.235, 0.215)):
    """Small locator map of Saudi Arabia with the study box."""
    d = json.load(open(ne_path))
    feat = [f for f in d["features"] if f["properties"].get("NAME") == "Saudi Arabia"][0]
    from shapely.geometry import shape as gshape
    g = gshape(feat["geometry"])
    ax = fig.add_axes(rect)
    for poly in (g.geoms if g.geom_type == "MultiPolygon" else [g]):
        x, y = poly.exterior.xy
        ax.fill(x, y, fc="#e9e4d8", ec="#8a8577", lw=0.6, zorder=1)
    lon0, lon1, lat0, lat1 = bbox
    ax.add_patch(Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0, fc="#c0392b",
                           ec="#7b241c", lw=0.8, alpha=.9, zorder=3))
    ax.set_xlim(33.5, 56.5); ax.set_ylim(15.5, 33.0)
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(0.8); s.set_color("#555555")
    ax.set_title("Location", fontsize=7.4, pad=2.5, color="#333333")
    ax.text(35.2, 20.5, "Saudi Arabia", fontsize=6.2, color="#6b6b6b", style="italic")
    return ax
