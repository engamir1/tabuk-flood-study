# Tabuk flash flood study — demonstration on open data

A complete, reproducible flash-flood assessment for the wadi system that enters Tabuk,
Saudi Arabia, from the south-east — built entirely from open data and open-source Python.

> **This is a demonstration study on open data.** It is not a design document, not an approved
> study, and must not be used for engineering design, land-use regulation or emergency planning.
> The hydrological model is not calibrated against observed flows and the hydraulic model is a
> one-dimensional approximation.

![Study basin](figures/fig01_basin.png)

## What was done

| Step | Method | Data |
|---|---|---|
| Basin delineation | Priority-flood fill + D8 routing on a 90 m DEM (3×3 mean of the 30 m product) | Copernicus GLO-30 |
| Curve numbers | Land cover × hydrologic soil group, TR-55 Table 2-2 (AMC II) | ESA WorldCover 2021, SoilGrids v2.0 |
| Design storm | Published 24-h depths, SCS Type II temporal pattern, checked against ERA5-Land / GEV | Abdelkarim et al. (2019) Table 2; ERA5-Land |
| Rainfall–runoff | SCS curve number losses + dimensionless SCS unit hydrograph | — |
| Hydraulics | HAND + reach-wise synthetic rating curves (Manning normal depth) | 30 m DEM |

HEC-RAS has no Linux build, so the hydraulic step uses an open alternative: Height Above
Nearest Drainage (Nobre et al. 2016) with synthetic rating curves built from the real 30 m
cross-sections.

## Key results

| Return period | 24-h rainfall (mm) | Peak discharge (m³/s) | Runoff volume (Mm³) | Inundated area (km²) | Max depth (m) |
|---|---|---|---|---|---|
| 10-year | 25.1 | 38 | 2.37 | 3.71 | 2.54 |
| 25-year | 42.4 | 186 | 10.70 | 6.84 | 3.22 |
| 50-year | 51.0 | 294 | 16.19 | 8.24 | 3.53 |
| 100-year | 65.5 | 509 | 26.76 | 10.11 | 4.00 |

- Basin area **1,089 km²**, relief 697 m (786–1,483 m), main channel **97 km**, mean slope 0.086 m/m.
- Area-weighted curve number **80.4** (96 % bare desert surface, hydrologic soil group C).
- Time of concentration 767 min (Giandotti); peak-discharge sensitivity to the formula spans
  446–952 m³/s at the 100-year event.

![Flood depth and extent](figures/fig03_flood.png)

## Figures

| File | Content |
|---|---|
| `figures/fig01_basin.png` | Basin divide, stream network, outlet, location inset |
| `figures/fig02_cn.png` | Land cover and curve-number maps |
| `figures/fig03_flood.png` | Flood depth and extent for the four return periods |
| `figures/fig04_xsections.png` | Representative cross-sections with modelled water surfaces |
| `figures/fig05_hydrograph.png` | Design storm and outlet hydrographs |

Reports:

- [`report/Tabuk_Flood_Study_Report.pdf`](report/Tabuk_Flood_Study_Report.pdf) - English, with a one-page Arabic summary.
- [`report/Tabuk_Flood_Study_Report_AR.pdf`](report/Tabuk_Flood_Study_Report_AR.pdf) - full Arabic edition,
  the same sections, tables and five figures with Arabic captions (RTL).

## Repository layout

```
code/            the pipeline, run in order
data/            design rainfall table and the country outline used for the locator map
figures/         output figures
work/            (generated) numpy arrays, JSON results, intermediate rasters
report/          the PDF reports (English and Arabic)
```

## Reproducing

```bash
pip install numpy scipy rasterio shapely pyproj matplotlib
python3 code/s3b_route_big.py      # DEM mosaic, fill, D8, flow accumulation
python3 code/s4_basin.py           # basin delineation + morphometry
python3 code/s5_map_basin.py       # Figure 1
python3 code/s6_soils.py           # SoilGrids point queries (network)
python3 code/s7_cn.py              # curve-number grid
python3 code/s8_hydro.py           # design storm, losses, unit hydrograph, peak flows
python3 code/s9_flood.py           # HAND, rating curves, inundation
python3 code/s10_map_flood.py      # Figure 4
python3 code/s11_xsections.py      # Figure 5
python3 code/s12_map_cn.py         # Figure 2
python3 code/s13_plot_hydro.py     # Figure 3
python3 code/s14_report.py         # the PDF (needs wkhtmltopdf)
```

DEM tiles are downloaded from the public AWS Open Data buckets:

```
https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_<TILE>_DEM/Copernicus_DSM_COG_10_<TILE>_DEM.tif
https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N27E036_Map.tif
```

Total run time on one CPU is about two minutes, excluding downloads.

## Data sources

- **Copernicus DEM GLO-30** — © DLR e.V. 2010-2014 and © Airbus DS (2022), AWS Open Data registry.
- **ESA WorldCover 2021 v200** — Zanaga et al. (2022), ESA WorldCover project, AWS Open Data registry.
- **SoilGrids v2.0** — Poggio et al. (2021), ISRIC World Soil Information, `rest.isric.org`.
- **Tabuk station TB001 rainfall** — Table 2 of Abdelkarim et al. (2019), after Ministry of Water
  and Electricity / PME records (1965–2004).
- **ERA5-Land** — Muñoz-Sabater et al. (2021), via the Open-Meteo historical API.
- **Natural Earth 1:50m** — public domain, for the locator map.

## Limitations

No calibration; DEM noise in a plain with a 1 m/km gradient; soil groups from a 4 km lattice, not a
soil survey; rainfall from a single station record ending in 2004; SCS-CN developed for US
agricultural catchments; one-dimensional normal-depth hydraulics with no backwater, bridges or
buildings; inundation mapped only within 600 m of the wadi centreline; land cover is the 2021
snapshot. See Section 7 of the report.

## References

Abdelkarim, A., Gaber, A.F.D., Youssef, A.M., Pradhan, B. (2019). Flood hazard assessment of the
urban area of Tabuk City, Kingdom of Saudi Arabia. *Sensors* 19(5), 1024.
https://doi.org/10.3390/s19051024

Nobre, A.D. et al. (2016). HAND contour: a new proxy predictor of inundation extent.
*Hydrological Processes* 30(2), 320–333.

USDA-NRCS (1986). *Urban Hydrology for Small Watersheds*, TR-55, 2nd edition.

Ewea, H.A., Elfeki, A.M., Al-Amri, N.S. (2016). Development of intensity–duration–frequency curves
for the Kingdom of Saudi Arabia. *Geomatics, Natural Hazards and Risk* 8(2), 570–584.

## Licence

Code: MIT. Figures and text: CC BY 4.0.
