"""Cartography helpers: neat frame, graticule, scale bar, north arrow, legend."""
import numpy as np
from matplotlib.patches import Rectangle, FancyArrow
import matplotlib.ticker as mticker


def neat_frame(ax, lon0, lon1, lat0, lat1, n=5, fs=7.5, color="#333333", lw=0.9):
    """Graticule + ticks labelled with degrees/minutes on all four sides."""
    lons = np.linspace(lon0, lon1, n)
    lats = np.linspace(lat0, lat1, n)
    ax.set_xticks(lons)
    ax.set_yticks(lats)

    def dms(v, pos="lon"):
        h = "E" if v >= 0 else "W"
        if pos == "lat":
            h = "N" if v >= 0 else "S"
        v = abs(v)
        d = int(v)
        m = (v - d) * 60
        return f"{d}°{m:04.1f}'{h}"

    ax.set_xticklabels([dms(v, "lon") for v in lons], fontsize=fs)
    ax.set_yticklabels([dms(v, "lat") for v in lats], fontsize=fs)
    ax.grid(color=color, alpha=0.22, lw=0.5, ls=":")
    ax.tick_params(direction="out", length=3, width=lw, colors=color)
    for s in ax.spines.values():
        s.set_linewidth(1.2); s.set_color(color)
    ax.set_xlabel("Longitude", fontsize=fs + 1, color=color, labelpad=3)
    ax.set_ylabel("Latitude", fontsize=fs + 1, color=color, labelpad=3)


def scalebar(ax, lon0, lon1, lat0, lat1, length_km=None, loc=(0.06, 0.045),
             fs=7.5, color="#111111"):
    """Alternating black/white scale bar, correct at the middle latitude."""
    latm = 0.5 * (lat0 + lat1)
    km_per_deg = 111.32 * np.cos(np.radians(latm))
    width_deg = lon1 - lon0
    width_km = width_deg * km_per_deg
    if length_km is None:
        cand = [1, 2, 5, 10, 20, 25, 50, 100, 200]
        length_km = min(cand, key=lambda c: abs(c - width_km / 4.5))
    frac = (length_km / km_per_deg) / width_deg
    x0 = lon0 + loc[0] * width_deg
    y0 = lat0 + loc[1] * (lat1 - lat0)
    h = 0.008 * (lat1 - lat0)
    half = frac / 2
    ax.add_patch(Rectangle((x0, y0), half * width_deg, h, fc="black", ec="black",
                           lw=.7, zorder=20, clip_on=False))
    ax.add_patch(Rectangle((x0 + half * width_deg, y0), half * width_deg, h,
                           fc="white", ec="black", lw=.7, zorder=20, clip_on=False))
    ax.text(x0, y0 + h * 1.9, "0", fontsize=fs, ha="center", va="bottom",
            color=color, zorder=21)
    ax.text(x0 + frac * width_deg, y0 + h * 1.9, f"{length_km:g} km", fontsize=fs,
            ha="center", va="bottom", color=color, zorder=21)


def northarrow(ax, lon0, lon1, lat0, lat1, loc=(0.945, 0.90), size=0.055):
    w = lon1 - lon0; h = lat1 - lat0
    x = lon0 + loc[0] * w; y = lat0 + loc[1] * h
    ax.annotate("", xy=(x, y + size * h), xytext=(x, y),
                arrowprops=dict(arrowstyle="-|>", color="#111111", lw=1.4),
                zorder=22)
    ax.text(x, y + size * h * 1.12, "N", fontsize=9, ha="center", va="bottom",
            fontweight="bold", zorder=22)


def titleblock(fig, title, subtitle=None, note=None, source=None):
    fig.text(0.012, 0.975, title, fontsize=13.5, fontweight="bold", va="top",
             ha="left", color="#111111")
    y = 0.942
    if subtitle:
        fig.text(0.012, y, subtitle, fontsize=9.5, va="top", ha="left",
                 color="#333333", style="italic")
        y -= 0.022
    if note:
        fig.text(0.012, y, note, fontsize=7.6, va="top", ha="left", color="#444444")
    if source:
        fig.text(0.012, 0.012, source, fontsize=6.6, va="bottom", ha="left",
                 color="#555555")


def legend(ax, handles, loc="lower right", fs=7.5, title=None, ncol=1):
    lg = ax.legend(handles=handles, loc=loc, fontsize=fs, title=title,
                   frameon=True, framealpha=0.92, edgecolor="#999999",
                   ncol=ncol, borderpad=0.6, labelspacing=0.45)
    if title:
        lg.get_title().set_fontsize(fs)
        lg.get_title().set_fontweight("bold")
    return lg
