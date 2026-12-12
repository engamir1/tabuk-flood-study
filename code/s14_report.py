"""Build the English PDF report + Arabic summary page (HTML -> wkhtmltopdf)."""
import json, subprocess, sys, datetime

W = "/downloads/tabuk/work"
h = json.load(open(f"{W}/hydrology.json"))
hy = json.load(open(f"{W}/hydraulics.json"))
st = json.load(open(f"{W}/basin_stats.json"))
cs = json.load(open(f"{W}/cn_stats.json"))
rain = json.load(open("/downloads/tabuk/data/design_rainfall.json"))
T = ["10", "25", "50", "100"]

def n(v, d=0):
    return f"{v:,.{d}f}"

# ---------------------------------------------------------------- tables
t_data = """
<colgroup><col style="width:19%"><col style="width:29%"><col style="width:19%"><col style="width:33%"></colgroup>
<tr><th>Dataset</th><th>What it provides</th><th>Resolution</th><th>Source / access</th></tr>
<tr><td>Copernicus DEM GLO-30</td><td>Surface elevation, slopes, flow routing, cross-sections</td>
<td>30 m (1 arc-second); routed at 90 m</td><td>&copy; DLR e.V. 2010-2014 / Airbus DS (2022), AWS Open Data bucket <i>copernicus-dem-30m</i></td></tr>
<tr><td>ESA WorldCover 2021 v200</td><td>Land cover (11 classes), built-up mask</td><td>10 m</td>
<td>ESA / VITO, AWS Open Data bucket <i>esa-worldcover</i></td></tr>
<tr><td>SoilGrids v2.0</td><td>Sand, clay and silt fractions (0-5 and 5-15 cm)</td><td>250 m (queried on a 4 km lattice)</td>
<td>ISRIC World Soil Information, REST API <i>rest.isric.org</i></td></tr>
<tr><td>Tabuk station TB001 rainfall</td><td>24-h rainfall depths for 2-100 year return periods</td><td>point, 1965-2004</td>
<td>Table 2 of Abdelkarim et al. (2019), after Ministry of Water and Electricity / PME records</td></tr>
<tr><td>ERA5-Land daily precipitation</td><td>Independent frequency check (1981-2025)</td><td>0.1&deg; grid point 28.20&deg;N 36.80&deg;E</td>
<td>Copernicus C3S reanalysis via the Open-Meteo historical API</td></tr>
<tr><td>Natural Earth 1:50m</td><td>Country outline for the locator map</td><td>1:50 000 000</td><td>Natural Earth (public domain)</td></tr>
"""

t_basin = f"""
<colgroup><col style="width:26%"><col style="width:22%"><col style="width:52%"></colgroup>
<tr><th>Property</th><th>Value</th><th>How it was derived</th></tr>
<tr><td>Basin area</td><td>{n(st['area_utm_km2'])} km&sup2;</td><td>Delineated on the 90 m DEM, projected to UTM 36N</td></tr>
<tr><td>Outlet</td><td>{st['outlet'][1]:.4f}&deg;N, {st['outlet'][0]:.4f}&deg;E</td><td>Where the wadi enters the built-up area</td></tr>
<tr><td>Elevation range</td><td>{n(st['elev_min_m'])}-{n(st['elev_max_m'])} m a.s.l.</td><td>DEM minimum / maximum inside the basin</td></tr>
<tr><td>Mean basin elevation</td><td>{n(st['elev_mean_m'])} m</td><td>Area-weighted mean</td></tr>
<tr><td>Total relief</td><td>{n(st['relief_m'])} m</td><td>Maximum minus minimum</td></tr>
<tr><td>Mean slope</td><td>{st['mean_slope_m_per_m']:.4f} m/m</td><td>Gradient of the 90 m DEM, averaged over the basin</td></tr>
<tr><td>Main channel length</td><td>{st['main_channel_km']:.1f} km</td><td>Traced upstream from the outlet along the maximum accumulation path</td></tr>
<tr><td>Channel slope (10-85%)</td><td>{h['channel']['slope_10_85']:.5f} m/m</td><td>Standard 10-85% slope of the main channel</td></tr>
<tr><td>Drainage density</td><td>{st['drainage_density_km_per_km2']:.2f} km/km&sup2;</td><td>Channel length (accumulation &gt; 2 km&sup2;) per unit area</td></tr>
<tr><td>Source point</td><td>{st['source_point'][1]:.3f}&deg;N, {st['source_point'][0]:.3f}&deg;E</td><td>Upstream end of the main channel</td></tr>
<tr><td>Basin area - smoothing test</td><td>1,380 km&sup2;</td><td>Same outlet, 6-cell Gaussian smoothing of the DEM (+27%)</td></tr>
"""

lc = cs["land_cover_pct"]; hsg = cs["hsg_pct"]
t_cn = f"""
<colgroup><col style="width:46%"><col style="width:27%"><col style="width:27%"></colgroup>
<tr><th>Land cover (ESA WorldCover)</th><th>Share of basin</th><th>Hydrologic soil group share</th></tr>
<tr><td>Bare / sparse vegetation</td><td>{lc.get('Bare / sparse',0):.2f} %</td><td rowspan="5">A: {hsg.get('A',0):.1f} %<br>B: {hsg.get('B',0):.1f} %<br>C: {hsg.get('C',0):.1f} %<br>D: {hsg.get('D',0):.1f} %</td></tr>
<tr><td>Cropland</td><td>{lc.get('Cropland',0):.2f} %</td></tr>
<tr><td>Grassland</td><td>{lc.get('Grassland',0):.2f} %</td></tr>
<tr><td>Built-up</td><td>{lc.get('Built-up',0):.2f} %</td></tr>
<tr><td>Shrubland, tree cover, water</td><td>{lc.get('Shrubland',0)+lc.get('Tree cover',0)+lc.get('Water',0):.2f} %</td></tr>
<tr><td colspan="2"><b>Area-weighted curve number (AMC II)</b></td><td><b>{cs['cn_weighted']:.1f}</b></td></tr>
"""

t_storm = """
<colgroup><col style="width:22%"><col style="width:28%"><col style="width:28%"><col style="width:22%"></colgroup>
<tr><th>Return period</th><th>Published 24-h depth, TB001 (mm)</th><th>ERA5-Land / GEV 24-h depth (mm)</th><th>Ratio</th></tr>
"""
for t in T:
    pub = h["design_storm"]["depths_published_mm"][t]
    gev = h["design_storm"]["depths_gev_era5_mm"][t]
    t_storm += f"<tr><td>{t}-year</td><td>{pub:.1f}</td><td>{gev:.1f}</td><td>{gev/pub:.2f}</td></tr>\n"

t_q = """
<colgroup><col style="width:17%"><col style="width:16%"><col style="width:17%"><col style="width:17%"><col style="width:17%"><col style="width:16%"></colgroup>
<tr><th>Return period</th><th>Rainfall (mm)</th><th>Runoff excess (mm)</th><th>Runoff coefficient</th>
<th>Runoff volume (Mm&sup3;)</th><th>Peak discharge (m&sup3;/s)</th></tr>
"""
for t in T:
    p = h["results"][t]["published"]
    t_q += (f"<tr><td>{t}-year</td><td>{p['P24_mm']:.1f}</td><td>{p['excess_mm']:.2f}</td>"
            f"<td>{p['runoff_coeff']:.2f}</td><td>{p['volume_Mm3']:.2f}</td>"
            f"<td><b>{p['peak_m3s']:.0f}</b></td></tr>\n")

t_flood = """
<colgroup><col style="width:17%"><col style="width:17%"><col style="width:17%"><col style="width:17%"><col style="width:16%"><col style="width:16%"></colgroup>
<tr><th>Return period</th><th>Peak discharge (m&sup3;/s)</th><th>Inundated area (km&sup2;)</th>
<th>Area deeper than 0.5 m (km&sup2;)</th><th>Maximum depth (m)</th><th>Mean depth over wet area (m)</th></tr>
"""
for t in T:
    d = hy["design"][t]
    t_flood += (f"<tr><td>{t}-year</td><td>{d['Q_m3s']:.0f}</td><td>{d['area_km2']:.2f}</td>"
                f"<td>{d['area_gt_0p5m_km2']:.2f}</td><td>{d['max_depth_m']:.2f}</td>"
                f"<td>{d['mean_depth_wet_m']:.2f}</td></tr>\n")

sens = h["peak_sensitivity_to_Tc"]
t_sens = f"""
<colgroup><col style="width:40%"><col style="width:12%"><col style="width:12%"><col style="width:12%"><col style="width:12%"><col style="width:12%"></colgroup>
<tr><th>Time of concentration</th><th>Value (min)</th><th>Q10 (m&sup3;/s)</th><th>Q25</th><th>Q50</th><th>Q100</th></tr>
<tr><td>Kirpich, basin slope (as in the published Tabuk study)</td><td>{h['time_of_concentration_min']['kirpich_basin_slope']:.0f}</td>
<td>{sens['tc_331_kirpich_basin']['10']:.0f}</td><td>{sens['tc_331_kirpich_basin']['25']:.0f}</td>
<td>{sens['tc_331_kirpich_basin']['50']:.0f}</td><td>{sens['tc_331_kirpich_basin']['100']:.0f}</td></tr>
<tr><td>Giandotti (adopted)</td><td>{h['time_of_concentration_min']['giandotti']:.0f}</td>
<td>{sens['tc_767_giandotti']['10']:.0f}</td><td>{sens['tc_767_giandotti']['25']:.0f}</td>
<td>{sens['tc_767_giandotti']['50']:.0f}</td><td>{sens['tc_767_giandotti']['100']:.0f}</td></tr>
<tr><td>Kirpich, channel slope</td><td>{h['time_of_concentration_min']['kirpich_channel_slope']:.0f}</td>
<td>{sens['tc_932_kirpich_channel']['10']:.0f}</td><td>{sens['tc_932_kirpich_channel']['25']:.0f}</td>
<td>{sens['tc_932_kirpich_channel']['50']:.0f}</td><td>{sens['tc_932_kirpich_channel']['100']:.0f}</td></tr>
"""

t_pub = """
<colgroup><col style="width:30%"><col style="width:14%"><col style="width:11%"><col style="width:11%"><col style="width:11%"><col style="width:23%"></colgroup>
<tr><th>Wadi (published)</th><th>Area (km&sup2;)</th><th>Q10</th><th>Q50</th><th>Q100</th>
<th>Specific discharge at Q100 (m&sup3;/s/km&sup2;)</th></tr>
<tr><td>Wadi Dabban</td><td>603.8</td><td>15.4</td><td>118.8</td><td>201.3</td><td>0.33</td></tr>
<tr><td>Wadi Al-Baqar</td><td>658.9</td><td>24.6</td><td>187.2</td><td>317.3</td><td>0.48</td></tr>
<tr><td>Wadi Al-Ghowail</td><td>2,343.5</td><td>46.4</td><td>385.4</td><td>659.7</td><td>0.28</td></tr>
<tr><td>Wadi Abu Nashifa</td><td>2,771.3</td><td>55.0</td><td>456.9</td><td>782.3</td><td>0.28</td></tr>
<tr><td>Wadi Al-Akhader</td><td>10,345.7</td><td>145.3</td><td>1,058.9</td><td>1,768.4</td><td>0.17</td></tr>
<tr style="background:#eef3f8"><td><b>This study (south-eastern tributary)</b></td>
<td><b>{n(st['area_utm_km2'])}</b></td><td><b>{h['results']['10']['published']['peak_m3s']:.0f}</b></td>
<td><b>{h['results']['50']['published']['peak_m3s']:.0f}</b></td>
<td><b>{h['results']['100']['published']['peak_m3s']:.0f}</b></td>
<td><b>{h['results']['100']['published']['peak_m3s']/st['area_utm_km2']:.2f}</b></td></tr>
"""

CSS = """
@page { size: A4; margin: 20mm 18mm 18mm 18mm; }
body { font-family: "DejaVu Sans", sans-serif; font-size: 9.4pt; line-height: 1.45; color: #1a1a1a; }
h1 { font-size: 19pt; color: #0b2d52; margin: 0 0 4mm 0; line-height: 1.2; }
h2 { font-size: 12.5pt; color: #0b2d52; border-bottom: 1.2pt solid #0b3d91; padding-bottom: 1.5mm;
     margin: 8mm 0 3mm 0; page-break-after: avoid; }
h3 { font-size: 10.2pt; color: #12395f; margin: 5mm 0 2mm 0; page-break-after: avoid; }
p { margin: 0 0 2.6mm 0; text-align: justify; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 4mm 0; font-size: 8.3pt;
        page-break-inside: avoid; table-layout: fixed; border: 0.4pt solid #b9c3cc; }
td, th { word-wrap: break-word; }
th { background: #0b2d52; color: #ffffff; text-align: left; padding: 1.6mm 2mm; font-weight: bold; }
td { padding: 1.3mm 2mm; border: 0.4pt solid #d5dbe1; vertical-align: top; }
tr:nth-child(even) td { background: #f4f7fa; }
figure { margin: 4mm 0 5mm 0; page-break-inside: avoid; text-align: center; }
figure img { width: 100%; border: 0.4pt solid #b9c3cc; }
figcaption { font-size: 8pt; color: #333; margin-top: 1.6mm; text-align: left; }
.caption-num { font-weight: bold; color: #0b2d52; }
.tabnum { font-weight: bold; color: #0b2d52; }
.cover { text-align: left; }
.rule { height: 3pt; background: #0b3d91; margin: 6mm 0; }
.warn { border: 1pt solid #a03024; background: #fdf2f0; padding: 4mm; margin: 8mm 0; font-size: 9pt; }
.warn b { color: #a03024; }
.meta { font-size: 9pt; color: #444; }
ul, ol { margin: 0 0 3mm 5mm; padding-left: 4mm; }
li { margin-bottom: 1.4mm; }
.small { font-size: 8pt; color: #555; }
.pb { page-break-before: always; }
.kv td { border: none !important; padding: 1mm 2mm 1mm 0; }
.kv { border: none !important; table-layout: auto; }
.kv td:first-child { color: #555; width: 32%; }
.ar { direction: rtl; text-align: right; font-family: "Noto Kufi Arabic", sans-serif;
      font-size: 9.6pt; line-height: 1.85; }
.ar h2 { text-align: right; }
.ar li { margin-bottom: 2mm; }
.num { direction: ltr; unicode-bidi: embed; }
"""

today = datetime.date.today().strftime("%d %B %Y")
html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>

<div class="cover">
<div class="rule"></div>
<h1>Flash flood modelling of the Wadi Abu Nashifa system at Tabuk</h1>
<p style="font-size:12.5pt;color:#12395f;margin-bottom:1mm">
Basin delineation, design storms, rainfall&ndash;runoff and inundation mapping</p>
<p style="font-size:11pt;color:#a03024;font-weight:bold;margin-top:4mm">
DEMONSTRATION STUDY ON OPEN DATA</p>
<div class="rule"></div>

<table class="kv" style="margin-top:10mm">
<tr><td>Study area</td><td>Wadi Abu Nashifa system, Tabuk, Kingdom of Saudi Arabia</td></tr>
<tr><td>Basin area</td><td>{n(st['area_utm_km2'])} km&sup2;</td></tr>
<tr><td>Prepared by</td><td>Mohamed Amir &mdash; water resources engineering portfolio</td></tr>
<tr><td>Date</td><td>{today}</td></tr>
<tr><td>Data</td><td>Open data only (Copernicus DEM, ESA WorldCover, SoilGrids, published rainfall table)</td></tr>
<tr><td>Software</td><td>Python 3 (numpy, scipy, rasterio, shapely, matplotlib); no licensed software</td></tr>
</table>

<div class="warn">
<b>What this document is.</b> This is a demonstration study produced to show a complete, reproducible
open-data workflow for flash flood assessment, as a portfolio sample. It is <b>not</b> a design
document, <b>not</b> an approved or reviewed study, and it must not be used for engineering design,
land-use regulation, emergency planning or any decision affecting people or property.
<br><br>
<b>What it is not.</b> The hydrological model is <b>not calibrated</b> against observed flows, the
hydraulic model is a simplified one-dimensional approximation, and the DEM cannot resolve the
individual wadi channels inside the urban area. All of these are quantified in Section 7.
</div>
</div>

<div class="pb"></div>
<h2 style="margin-top:0">Contents</h2>
<table class="kv">
<tr><td>1</td><td>Introduction and scope</td></tr>
<tr><td>2</td><td>Study area</td></tr>
<tr><td>3</td><td>Data sources</td></tr>
<tr><td>4</td><td>Methodology</td></tr>
<tr><td>5</td><td>Results</td></tr>
<tr><td>6</td><td>Comparison with published studies</td></tr>
<tr><td>7</td><td>Limitations and assumptions</td></tr>
<tr><td>8</td><td>References</td></tr>
<tr><td>Appendix A</td><td>Reproducing this study</td></tr>
<tr><td>Appendix B</td><td>Arabic summary &mdash; ملخص عربي</td></tr>
</table>

<h2>1&nbsp;&nbsp;Introduction and scope</h2>
<p>Tabuk is an inland city in north-western Saudi Arabia built on a broad alluvial plain at the foot of
the Hijaz escarpment. Several wadis drain the escarpment and cross the city on their way north-west
towards the Kaa Sharouraa depression. Published accounts document destructive flash floods in 1981, 1988,
2008, 2010, 2012, 2013 and 2016, with the 2008, 2013 and 2016 events paralysing the city
(Abdelkarim et al., 2019).</p>

<p>This study builds a complete flood assessment for one of those wadi systems, from the watershed
divide to the inundation depth in the street, using open data and open-source software only. The
objectives are:</p>
<ol>
<li>Delineate the basin of the wadi that enters Tabuk from the south-east and characterise its morphometry.</li>
<li>Derive curve numbers from open land cover and soil data.</li>
<li>Build 24-hour design storms for the 10-, 25-, 50- and 100-year return periods from a documented source,
and check them against an independent open precipitation record.</li>
<li>Convert rainfall to runoff with the SCS curve number method and an SCS unit hydrograph, and estimate peak discharges.</li>
<li>Map flood depth and extent along the reach that crosses the city.</li>
</ol>

<p>The study deliberately stops at the level of a demonstration: it is designed to be transparent and
repeatable, not to be a substitute for a calibrated engineering study.</p>

<h2>2&nbsp;&nbsp;Study area</h2>
<p>The basin is the upstream catchment of the wadi channel that enters the built-up area of Tabuk on its
south-eastern side (outlet {st['outlet'][1]:.4f}&deg;N, {st['outlet'][0]:.4f}&deg;E). From the outlet the
wadi continues north-west across the city for about 33 km within the modelled reach.</p>

<p>The naming follows the published descriptions of the Tabuk wadi system: the southern and south-eastern
drainage is described as the Wadi Abu Nashifa system, whose distributaries (Shu'ayb Rawdan and Shu'ayb
Al-Salihiyya) pass through the southern neighbourhoods and the city centre. The delineated basin corresponds
to the upstream catchment of the channel that enters the city from that direction. <b>No open vector dataset
of wadi names exists for this area</b> (OpenStreetMap contains no named wadi features here), so the name
association rests on published descriptions rather than on a georeferenced name layer.</p>

<figure>
<img src="file:///downloads/tabuk/work/fig01_basin.png">
<figcaption><span class="caption-num">Figure 1.</span> Study basin: divide, stream network, outlet and
location. Elevation from Copernicus GLO-30; contours at 200 m.</figcaption>
</figure>

<h2>3&nbsp;&nbsp;Data sources</h2>
<p>Every input is open and publicly accessible. Table 1 lists them with the exact product and access route.</p>
<p class="small"><span class="tabnum">Table 1.</span> Data sources.</p>
<table>{t_data}</table>

<h2>4&nbsp;&nbsp;Methodology</h2>
<h3>4.1&nbsp;&nbsp;Basin delineation and flow routing</h3>
<p>The 30 m Copernicus DEM was mosaicked over a 1.7&deg; &times; 1.7&deg; window centred on Tabuk and
resampled to 90 m by 3 &times; 3 block averaging. Routing was performed on the 90 m grid because the
alluvial plain around Tabuk has a regional gradient of only about 1 m/km, while the 30 m surface carries
&plusmn;1-2 m of noise; at 30 m the derived channels fragment into artefacts of that noise, at 90 m the
regional drainage pattern is stable.</p>
<p>Depressions were removed with a priority-flood fill using a 2 mm increment, and flow directions assigned
with the D8 method. Flow accumulation, the basin mask and the stream network follow from those directions.
The 30 m DEM is retained for slope statistics, cross-sections and the inundation surface.</p>

<h3>4.2&nbsp;&nbsp;Curve numbers</h3>
<p>Land cover is taken from ESA WorldCover 2021 (10 m, resampled to 30 m). Hydrologic soil groups were
derived from SoilGrids v2.0 sand, clay and silt fractions, classified through the USDA texture triangle and
mapped to groups A-D following the SCS convention. SoilGrids was queried at 266 lattice points on a 4 km
grid; 85 returned valid values (89 % group C, sandy clay loam and clay loam; 11 % group B, loam). The
lattice was interpolated bilinearly to the 30 m grid.</p>
<p>Curve numbers for antecedent moisture condition II are taken from USDA-NRCS TR-55 (1986), Table 2-2,
for the mapped land-cover class and soil group. The basin value is the area-weighted mean.</p>

<h3>4.3&nbsp;&nbsp;Design storm</h3>
<p>Two independent estimates were produced. The <b>primary</b> source is the published 24-hour rainfall
depth table for Tabuk station TB001 (1965-2004, log-normal fit), reproduced in Table 2 of Abdelkarim et al.
(2019). The <b>check</b> is a generalised extreme value fit to the annual maximum daily precipitation of
ERA5-Land at the basin centroid (1981-2025, 45 years), retrieved through the Open-Meteo historical API.
The 25-year depth of the published table was obtained by log-log interpolation between the published
20- and 50-year values.</p>
<p>The temporal distribution is the SCS Type II 24-hour pattern, the same choice made in the published
Tabuk study, applied at 30-minute steps. About 60 % of the depth falls in the central 2 hours.</p>

<h3>4.4&nbsp;&nbsp;Rainfall&ndash;runoff</h3>
<p>Losses follow the SCS curve number method with an initial abstraction of 0.2 S, where
S = 25400/CN &minus; 254 mm. Excess rainfall is convolved with a dimensionless SCS unit hydrograph
(TR-55 Table 3-3) scaled to 1 mm of runoff. The time of concentration is the Giandotti value computed from
basin area, main channel length and relief; three alternative estimates are carried through a sensitivity
table.</p>

<h3>4.5&nbsp;&nbsp;Hydraulic model</h3>
<p>HEC-RAS has no Linux build, so the hydraulic step uses an open alternative: Height Above Nearest
Drainage (HAND, Nobre et al. 2016) combined with reach-wise synthetic rating curves. The 33 km urban reach
is divided into {hy['n_reaches']} reaches of 1.5 km. For each reach the real 30 m cross-sections within
700 m of the centreline are integrated to give a stage-area-width relation, converted to discharge with
Manning's equation (n = 0.045, normal depth, local reach slope). The rating curve is inverted for the design
discharge to give a water-surface height above the local channel bed, and the depth of every cell follows as
the stage minus its HAND value.</p>
<p>This is a one-dimensional, normal-depth approximation. It has no backwater, no two-dimensional flow
around buildings, and no bridges or culverts. It is appropriate for screening and for demonstrating a
workflow; it is not a substitute for a two-dimensional model.</p>

<h2 class="pb">5&nbsp;&nbsp;Results</h2>
<h3>5.1&nbsp;&nbsp;Basin morphometry</h3>
<p class="small"><span class="tabnum">Table 2.</span> Morphometric properties of the study basin.</p>
<table>{t_basin}</table>

<h3>5.2&nbsp;&nbsp;Land cover and curve numbers</h3>
<p>The basin is overwhelmingly bare desert surface: {lc.get('Bare / sparse',0):.1f} % of the area is
classified as bare or sparse vegetation, with {lc.get('Cropland',0):.1f} % of irrigated cropland around the
city and only {lc.get('Built-up',0):.2f} % built-up. Combined with a dominant hydrologic soil group C this
gives a high area-weighted curve number of {cs['cn_weighted']:.1f}, which is consistent with the flashy
response of these wadis.</p>
<p class="small"><span class="tabnum">Table 3.</span> Land cover and soil group composition.</p>
<table>{t_cn}</table>
<figure>
<img src="file:///downloads/tabuk/work/fig02_cn.png">
<figcaption><span class="caption-num">Figure 2.</span> Land cover (a) and curve number (b) of the study basin.</figcaption>
</figure>

<h3>5.3&nbsp;&nbsp;Design storm</h3>
<p class="small"><span class="tabnum">Table 4.</span> 24-hour design depths from the two sources.</p>
<table>{t_storm}</table>
<p>The reanalysis record gives depths 40-44 % lower than the published station analysis at every return
period. This is the expected behaviour of a 0.1&deg; reanalysis in an arid, convective setting: the
gridded product smooths the short, intense cells that produce the station extremes. The published station
table is therefore adopted as the design storm, and the difference is carried into the limitations.</p>

<h3>5.4&nbsp;&nbsp;Peak discharges</h3>
<p class="small"><span class="tabnum">Table 5.</span> Rainfall&ndash;runoff results at the basin outlet.</p>
<table>{t_q}</table>
<p>The runoff coefficient rises from {h['results']['10']['published']['runoff_coeff']:.2f} at the 10-year
event to {h['results']['100']['published']['runoff_coeff']:.2f} at the 100-year event: below about 30 mm of
24-hour rainfall almost the entire depth is absorbed by the initial abstraction, and the basin only begins to
produce significant runoff above that threshold. This threshold behaviour is the dominant feature of the
hydrology here and is the reason the peak discharge rises by a factor of thirteen between the 10- and
100-year events.</p>

<figure>
<img src="file:///downloads/tabuk/work/fig05_hydrograph.png">
<figcaption><span class="caption-num">Figure 3.</span> 100-year design storm (a) and simulated outlet
hydrographs for the four return periods (b).</figcaption>
</figure>

<p class="small"><span class="tabnum">Table 6.</span> Sensitivity of peak discharge to the time of concentration.</p>
<table>{t_sens}</table>
<p>The choice of time-of-concentration formula changes the 100-year peak by a factor of two. The Giandotti
value is adopted because it uses only basin area, flow length and relief and is the middle of the three
physically based estimates. The Kirpich value computed with the basin slope reproduces the published Tabuk
time of concentration (322 min for the neighbouring basin) and gives the upper bound of the range.</p>

<h3>5.5&nbsp;&nbsp;Inundation</h3>
<p class="small"><span class="tabnum">Table 7.</span> Simulated inundation along the 33 km urban reach.</p>
<table>{t_flood}</table>
<figure>
<img src="file:///downloads/tabuk/work/fig03_flood.png">
<figcaption><span class="caption-num">Figure 4.</span> Simulated flood depth and extent for the four return
periods. The mapped floodplain is limited to 600 m either side of the wadi centreline.</figcaption>
</figure>
<figure>
<img src="file:///downloads/tabuk/work/fig04_xsections.png">
<figcaption><span class="caption-num">Figure 5.</span> Representative cross-sections with the modelled water
surfaces. Vertical exaggeration about 20:1.</figcaption>
</figure>
<p>The flooded area grows from {hy['design']['10']['area_km2']:.1f} km&sup2; at the 10-year event to
{hy['design']['100']['area_km2']:.1f} km&sup2; at the 100-year event, an average wetted width of about
{hy['design']['10']['area_km2']*1e6/33000:.0f} m and {hy['design']['100']['area_km2']*1e6/33000:.0f} m
respectively. The wadi is incised between one and three metres below the surrounding plain, so the flood
stays largely within its channel and the immediately adjacent low ground; the depth increases faster than the
width. The wide, shallow sheet near the outlet (Section A) and the narrow, deeper channel through the city
centre (Section B) show the two contrasting behaviours along the same reach.</p>

<h2 class="pb">6&nbsp;&nbsp;Comparison with published studies</h2>
<p>Abdelkarim et al. (2019) estimated peak discharges for five wadis around Tabuk using a 5 m DEM, WMS and
HEC-1 with the same SCS Type II design storm. Table 8 sets those values against this study. The comparison is
indicative only: the basins, the DEM, the rainfall record and the curve numbers all differ.</p>
<p class="small"><span class="tabnum">Table 8.</span> Published peak discharges for Tabuk wadis compared with this study.</p>
<table>{t_pub}</table>
<p>The specific discharge of this basin at the 100-year event
({h['results']['100']['published']['peak_m3s']/st['area_utm_km2']:.2f} m&sup3;/s/km&sup2;) sits inside the
0.17-0.48 m&sup3;/s/km&sup2; range spanned by the five published basins, which is a reasonable consistency
check given that this basin carries a higher curve number than the larger ones. The absolute discharges are
not directly comparable because the delineated areas differ substantially.</p>

<h2>7&nbsp;&nbsp;Limitations and assumptions</h2>
<p>The following limitations are material and are stated so that no reader mistakes this for an engineering
study.</p>
<ul>
<li><b>No calibration.</b> No observed flow, water level or inundation record was used. The model is
entirely a priori. Discharges carry an uncertainty of at least a factor of two, as Table 6 shows for the
time of concentration alone.</li>
<li><b>DEM resolution and noise.</b> Copernicus GLO-30 cannot resolve the shallow wadi channels inside the
urban area; the plain around Tabuk has a gradient comparable to the vertical noise of the product. Routing
at 90 m was necessary, and the basin divide in the plain is correspondingly uncertain: a 6-cell smoothing of
the DEM changes the basin area from {n(st['area_utm_km2'])} to 1,380 km&sup2;.</li>
<li><b>Soils.</b> The hydrologic soil group comes from a 4 km SoilGrids lattice with 85 valid points, not
from a soil survey. The group D behaviour expected on shallow rocky slopes is not represented; the basin is
95 % group C. A field soil survey would raise curve numbers on the steeper parts of the catchment.</li>
<li><b>Design rainfall.</b> The adopted depths come from a single station record ending in 2004. The
independent reanalysis record is 40-44 % lower (Table 4). Neither source is sub-daily, so the 24-hour depth
was distributed with a standard synthetic pattern rather than with observed storm profiles.</li>
<li><b>Losses.</b> The SCS curve number method was developed for agricultural catchments in the United
States. Its initial abstraction ratio of 0.2 is used unchanged; arid wadis with transmission losses into
alluvium may lose more, which would lower the peaks.</li>
<li><b>Hydraulics.</b> One-dimensional normal depth, no backwater, no two-dimensional effects, no bridges,
culverts or buildings, single Manning coefficient (0.045), no sediment transport or bed change. The
inundation mapping is restricted to a 600 m band around the centreline, so any flow spreading further across
the plain is not represented.</li>
<li><b>Naming.</b> No open vector dataset of wadi names exists for the area; the association with the Wadi
Abu Nashifa system rests on published descriptions.</li>
<li><b>Urban growth.</b> Land cover is the 2021 snapshot. Built-up area in Tabuk grew from 1.6 km&sup2; in
1975 to 118 km&sup2; in 2018, so both the curve numbers and the exposure are changing quickly.</li>
</ul>

<h2>8&nbsp;&nbsp;References</h2>
<p class="small">
Abdelkarim, A., Gaber, A.F.D., Youssef, A.M., Pradhan, B. (2019). Flood hazard assessment of the urban area
of Tabuk City, Kingdom of Saudi Arabia by integrating spatial-based hydrologic and hydrodynamic modeling.
<i>Sensors</i>, 19(5), 1024. https://doi.org/10.3390/s19051024<br><br>
Nobre, A.D., Cuartas, L.A., Momo, M.R., Severo, D.L., Pinheiro, A., Nobre, C.A. (2016). HAND contour: a new
proxy predictor of inundation extent. <i>Hydrological Processes</i>, 30(2), 320-333.<br><br>
USDA-NRCS (1986). <i>Urban Hydrology for Small Watersheds</i>, Technical Release 55 (TR-55), 2nd edition.
United States Department of Agriculture, Natural Resources Conservation Service.<br><br>
Ewea, H.A., Elfeki, A.M., Al-Amri, N.S. (2016). Development of intensity&ndash;duration&ndash;frequency
curves for the Kingdom of Saudi Arabia. <i>Geomatics, Natural Hazards and Risk</i>, 8(2), 570-584.<br><br>
Copernicus DEM GLO-30: &copy; DLR e.V. 2010-2014 and &copy; Airbus DS (2022), distributed through the AWS
Open Data registry.<br><br>
ESA WorldCover 2021 v200: Zanaga, D. et al. (2022), ESA WorldCover project, available through the AWS Open
Data registry.<br><br>
SoilGrids v2.0: Poggio, L. et al. (2021). SoilGrids 2.0: producing soil information for the globe with
quantified spatial uncertainty. <i>SOIL</i>, 7, 217-240.<br><br>
ERA5-Land: Mu&ntilde;oz-Sabater, J. et al. (2021). ERA5-Land: a state-of-the-art global reanalysis dataset
for land applications. <i>Earth System Science Data</i>, 13, 4349-4383. Retrieved through the Open-Meteo
historical API.
</p>

<h2 class="pb">Appendix A&nbsp;&nbsp;Reproducing this study</h2>
<p>All code, figures and intermediate results are published in the repository
<i>github.com/engamir1/tabuk-flood-study</i>. The pipeline runs in order:</p>
<table class="kv">
<tr><td>s1&ndash;s3</td><td>DEM mosaic, depression filling, D8 routing, flow accumulation</td></tr>
<tr><td>s4</td><td>Basin delineation, morphometry, outline</td></tr>
<tr><td>s5</td><td>Figure 1 &mdash; basin map</td></tr>
<tr><td>s6&ndash;s7</td><td>SoilGrids queries, texture classification, curve-number grid</td></tr>
<tr><td>s8</td><td>Design storm, SCS losses, unit hydrograph, peak discharges</td></tr>
<tr><td>s9</td><td>HAND, rating curves, inundation depths</td></tr>
<tr><td>s10&ndash;s13</td><td>Figures 2&ndash;5</td></tr>
<tr><td>s14</td><td>This report</td></tr>
</table>
<p>Each script reads and writes plain numpy arrays and JSON files in a <i>work/</i> directory, so any step
can be re-run in isolation. Total run time on one CPU is about two minutes, excluding downloads.</p>

<div class="pb"></div>
<div class="ar">
<h2 style="border-bottom:1.2pt solid #0b3d91">ملخص عربي</h2>
<p><b>الموضوع:</b> دراسة فيضان تجريبية على بيانات مفتوحة لحوض وادي أبو نشيفة عند مدخل مدينة تبوك من
الناحية الجنوبية الشرقية، مقدَّمة كعينة عمل في بورتفوليو هندسة الموارد المائية.</p>
<p><b>تنبيه:</b> هذه دراسة تجريبية لعرض منهجية قابلة للتكرار، وليست تصميمًا هندسيًا ولا دراسة معتمدة من
أي جهة، ولا تصلح لاتخاذ قرارات تخص التخطيط أو السلامة أو الطوارئ.</p>
<p><b>البيانات:</b> نموذج الارتفاع الرقمي Copernicus GLO-30 بدقة 30 مترًا، وغطاء أرضي ESA WorldCover
لسنة 2021، وتربة من SoilGrids، وأعماق أمطار 24 ساعة من جدول منشور لمحطة تبوك TB001 للفترة 1965 إلى 2004،
وبيانات ERA5-Land كمصدر مستقل للمقارنة.</p>
<p><b>النتائج الرئيسية:</b></p>
<ul>
<li>مساحة الحوض 1089 كيلومترًا مربعًا، ومدى الارتفاعات من 786 إلى 1483 مترًا، وطول المجرى الرئيسي 97 كيلومترًا، ومتوسط الميل 0.086 متر لكل متر.</li>
<li>رقم المنحنى 80.4 بعد ترجيح المساحات، لأن 96 بالمئة من الحوض أرض جرداء والمجموعة الهيدرولوجية الغالبة C.</li>
<li>أعماق الأمطار التصميمية لـ 24 ساعة: 25.1 ملم لسنة العودة 10، و42.4 ملم لسنة 25، و51.0 ملم لسنة 50، و65.5 ملم لسنة 100.</li>
<li>ذروة التصرف: 38 مترًا مكعبًا في الثانية لسنة 10، و187 لسنة 25، و294 لسنة 50، و509 لسنة 100.</li>
<li>مساحة الفيضان: 3.7 كيلومتر مربع لسنة 10 مقابل 10.1 كيلومتر مربع لسنة 100، وأقصى عمق 4.0 مترًا.</li>
</ul>
<p><b>القيود الأساسية:</b> لا توجد معايرة على قياسات ميدانية؛ دقة النموذج الرقمي لا تكفي لتمثيل مجاري
الأودية داخل المدينة؛ التربة مستنبطة من شبكة بأبعاد 4 كيلومترات وليست من مسح ميداني؛ الهيدروليكا بعد واحد
بعمق عادي وبدون تأثيرات الرجوع المائي؛ واستُخدم HAND بديلًا عن HEC-RAS لأنه لا يعمل على لينكس؛ ونطاق رسم
الفيضان محدود بـ 600 متر من محور الوادي.</p>
<p><b>التوصية:</b> الخطوة التالية لأي استخدام جدي هي معايرة النموذج على حدث مسجَّل، ومسح ميداني للتربة،
ونموذج ثنائي الأبعاد للمقطع الحضري.</p>
</div>

</body></html>
"""

open(f"{W}/report.html", "w").write(html)
subprocess.run(["wkhtmltopdf", "--enable-local-file-access", "-q",
                "--footer-font-size", "7", "--footer-right", "[page] / [topage]",
                "--footer-left", "Tabuk flood demonstration study on open data",
                f"{W}/report.html", "/downloads/tabuk/Tabuk_Flood_Study_Report.pdf"], check=True)
print("PDF written")
