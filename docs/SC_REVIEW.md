# QEHT 1.3.0 review for South Carolina roadway drainage (units, methods, defaults)

Reviewed: upstream QEHT 1.3.0 (`EdmondAkello/qeht` at commit `95b5e3c`), 2026-12-30.
Assumed setting: South Carolina Lowcountry (Beaufort / Jasper County area), roadway cross drains
and outfalls, lidar terrain. Confirm the county or town; the agency criteria in section 4 change
with it.

## Grade

| Item | Grade | Color |
|---|---|---|
| Upstream 1.3.0 used as-is in SC | **C** | Yellow |
| This fork, first round (1.3.0-sc.1) | **B** | Yellow |
| This fork, second round (1.3.0-sc.2) | **B** | Yellow |

Why C as-is: the terrain engine is sound and well tested (845 checks pass here), but the plugin
assumes metres everywhere without checking, reports only SI, and its land-cover defaults are for a
global dataset. A State Plane feet DEM runs without an error and gives wrong areas and times.

Why 1.3.0-sc.1 was B and not A: tables and the workbook were US customary and the feet problem
was closed, but the HTML run report, crossing sheets, KMZ and most dialog inputs were still metric.

Why 1.3.0-sc.2 is still B: everything a person types or reads is now US customary (section 6
lists the few exceptions), and wetlands have a curve number. What holds it at B is outside the
units work: it has not been run on a real SC lidar DEM or loaded in the QGIS desktop, the NLCD
class match is a proxy, and tidal tailwater is outside the tool.

## 1. What the plugin does and does not do

It delineates and characterizes. From a DEM and a road centerline it finds crossings, catchments,
longest flow paths, slopes, curve number (CN), and time of concentration (Tc) by five methods.

It does not compute a peak discharge, size a pipe, or check headwater, spread or tailwater. Those
stay in HY-8, PCSWMM, HEC-RAS or a spreadsheet. Treat its output as the hydrology input sheet for
those tools, not as a design.

## 2. Units findings

| # | Finding | Severity | Fork action |
|---|---|---|---|
| U1 | Every tool assumes map units and elevations are metres. Nothing checks it. Only a geographic CRS is refused. | High | `read_dem` now refuses a CRS that is not in metres and a band that declares feet. |
| U2 | Common SC lidar DEMs are in feet. Example: 2013 SCDNR Beaufort County DEM, State Plane international feet, 5 ft cells, NAVD88 feet (NOAA InPort item 57197). Read as metres: lengths x 3.2808, areas x 10.764. | High | Prepare DEM converts elevations (international or US survey feet) to metres and reprojects to a metric CRS. It refuses to guess when the CRS is in feet and the file is silent. |
| U3 | Prepare DEM accepted a target CRS in feet. | Medium | Refused. Added a one-click target: NAD83(2011) / UTM zone 17N, EPSG:6346. |
| U4 | All outputs are SI: km², m, km, mm, t/ha/yr. | Medium | New `*_us.csv` tables and a US workbook: ft, mi, acres, mi², in. Stationing in 100-ft stations. SI files are kept as the record. |
| U5 | Stream threshold is entered in km² (default 1 km² = 247.1 ac). | Medium | New optional input in acres. Default not changed (section 5). |
| U6 | P2 for TR-55 sheet flow is entered in mm. | Low | New optional input in inches. |
| U7 | Sheet-flow cap for flow-path segments defaults to 100 m (328 ft). The Tc module itself caps sheet flow at 30 m (98.4 ft). NEH 630 Ch. 15 (2010) limits sheet flow to 100 ft (30.48 m). | Low | Not changed. Set the cap to 30.48 in the package tool (usage guide step 4). |
| U8 | Kirpich is coded in SI as 0.0195 L^0.77 S^-0.385. The original US form (0.0078, L in ft) converts to 0.01947. Difference 0.15 %. | None | No change. Recorded so a hand check in US units is not chased. |
| U9 | Tc validity ranges are stored in SI: Kirpich 0.004 to 0.45 km² (1.0 to 111 ac), SCS lag 8 km² (1,977 ac), Kerby overland 365 m (1,198 ft). | None | No change. Flags still print in SI. |

Internal computation stays in metres on purpose. Converting the core would break the upstream
validation and the package schema (`qeht-heas-1`, additive changes only). The fork converts at the
output boundary, so no computed value changes.

Conversion factors used (all in `core/units_us.py`): 1 ft = 0.3048 m exactly (NIST SP 811, 2008
ed.); 1 acre = 4046.8564224 m²; 1 mi² = 640 ac; 1 in = 25.4 mm. USLE K (US) = K (SI) / 0.1317 and
R (US) = R (SI) / 17.02 (Foster et al. 1981, J. Soil and Water Conservation 36(6):355-359). The US
survey foot (1200/3937 m) was retired on 2022-12-31 (85 FR 62698) and is kept only to read older
data. At 50 ft of elevation the two feet differ by 0.0001 ft, so the choice does not matter for
Lowcountry elevations. It matters for State Plane coordinates, which GDAL handles from the CRS.

## 3. Methods findings

| # | Finding | Severity | Fork action / recommendation |
|---|---|---|---|
| M1 | CN and sheet-flow n defaults are keyed to ESA WorldCover classes. US practice uses NLCD. Feeding NLCD into the upstream lookups gives no CN except on wetlands codes. | High | NLCD classes added to the CN (TR-55 1986 Table 2-2), sheet-flow n (TR-55 Table 3-1) and Kerby N lookups. The class match is a PROXY by judgement and is labelled so in the outputs. |
| M2 | WorldCover "built-up" maps to commercial, 85 % impervious (CN 89 to 95) for all development. | Medium | With NLCD, classes 21 to 24 map to open space, 1/4 acre, 1/8 acre and commercial. Still a proxy: use a site CN lookup CSV for design. |
| M3 | Wetlands get no CN (no TR-55 cover). In the Lowcountry wetlands are a large share of most catchments, so the composite CN covers only the uplands. | High | 1.3.0-sc.2: wetlands (NLCD 90 and 95, same codes in WorldCover) are CN 98 in every soil group, by decision of the project engineer (2026-12-30). This is not a TR-55 Table 2-2 cover; the lookup labels it "user decision". It treats wetlands as saturated or ponded, like open water, which is the conservative side for peak flow. It also raises AMC I and III conversions little, since 98 is near the cap. Agency acceptance of CN 98 for wetlands: UNVERIFIED. A lookup CSV still overrides it. |
| M4 | Dual soil groups (A/D, B/D, C/D) are taken as D. | None | Appropriate for undrained Lowcountry soils (NEH 630 Ch. 7, 2009: second letter is the undrained condition). Check drained sites. |
| M5 | Kirpich validity: slopes 3 to 10 %. Lowcountry flow paths are often under 0.5 %, so Kirpich is flagged "outside" on nearly every crossing. Example: 3,000 ft at 0.1 % gives 53 min. | Medium | No change. Use the TR-55 segmental value or the SCS lag, and check against the agency minimum Tc. |
| M6 | Bransby-Williams is not a US method. | Low | Ignore that column. |
| M7 | TR-55 channel velocity uses a bank-full section cut from the DEM. On 3 to 5 ft lidar with hydro-flattened water this is an indicator only. | Medium | Replace with surveyed sections where they exist. |
| M8 | D8 single flow direction on flat terrain. Road embankments, driveways and ditches without burned culverts act as dams and divert catchments. | High | Run with "Burn crossings" on, use the flat-method sensitivity table and the fill-depression review, and field check every flagged crossing. |
| M9 | No tidal or tailwater handling. Catchments in tidal marsh are not meaningful. | High | Outside the tool. SCDOT, Requirements for Hydraulic Design Studies (2009), Sec. 1.3.2.5: culverts in tidal streams are analyzed with HEC-RAS. |
| M10 | DEM-error presets are for AW3D30 (4.4 m) and FABDEM (2.5 m). Neither fits lidar. | Medium | Use the custom sigma: 0.10 m (USGS Lidar Base Specification, QL2, RMSEz 10 cm in non-vegetated terrain). Take the tested value from the project's lidar report. |
| M11 | Rainfall erosivity R from mean annual rainfall (Renard and Freimund 1994) is a US-derived relation but still an estimate. | Low | For erosion control design use the SCDES values, not this screen. |
| M12 | No tiling: the DEM is processed whole in memory. A county at 5 ft cells is too large. | Medium | Clip first (Prepare DEM clip, or the corridor auto-clip). |

## 4. Governing criteria to check results against

Verify each against the current agency document before design use.

| Source | What it governs | Status |
|---|---|---|
| SCDOT, Requirements for Hydraulic Design Studies, May 26, 2009 | Method by site, design frequencies, tidal analysis. Sec. 2.2.15 lists Rational, NRCS WinTR-55, USGS regression, USGS urban and Log Pearson III. Sec. 1.1.1: bridge design discharge 25-yr on secondary roads, 50-yr on primary and interstate. | Title, date and these two sections confirmed from the SCDOT PDF. Area limits per method, cross-line and storm drain frequencies, and minimum Tc: UNVERIFIED (could not read Sec. 2.2.15 body). |
| SCDOT Hydraulic Design Bulletin 2019-2 (Sept. 25, 2019) | Updated county rainfall intensity values. | Confirmed. The bulletin does not name its NOAA source: UNVERIFIED. |
| NOAA Atlas 14, Volume 2, Version 3.0 (2006) | Precipitation frequency for SC, including P2. | Current published standard. NOAA Atlas 15: no CONUS volume was final as of the NOAA status page read 2026-12-29 (preliminary CONUS estimates "no earlier than September 2026", published "no earlier than September 2027"). Check for a preliminary release. |
| USGS SIR 2023-5006 (Feaster and others, 2023) | Rural flood-frequency regression equations for GA, SC, NC, 2017. Inputs: drainage area and percentage of basin in each of five hydrologic regions. | Citation confirmed. Area limits of the equations: UNVERIFIED here, read them in the report. |
| USGS SIR 2014-5030 (Feaster, Gotvald and Weaver, 2014) | Urban and small rural streams, GA, SC, NC, 2011. | Cited from memory: UNVERIFIED. |
| Southern Lowcountry Stormwater Design Manual, March 2020 (Beaufort County, Bluffton and partners) | Local development criteria. Jan. 2020 draft Ch. 3: NRCS Type III, 24-h storms; Table 3.4 Beaufort County 2-, 10-, 25-, 50-, 100-yr depths 4.5, 6.9, 8.4, 9.7, 11.0 in; AMC III required for TR-55 calculations (Sec. 3.7.2). | Read from the January 2020 draft chapter. Adopted March 2020 text: UNVERIFIED. The AMC III requirement is unusual and raises CN: confirm before use. |
| NRCS TR-55 (1986) and NEH Part 630, Ch. 15 (2010) | CN tables, segmental Tc, 100 ft sheet-flow limit. | As coded. |

## 5. Defaults to change for SC work

| Default | Value | Recommendation |
|---|---|---|
| Stream threshold | 1 km² (247 ac, 0.39 mi²) | Far too coarse for cross drains. Start at 10 to 25 ac on lidar and tighten until the streams match the mapped ditches. This is judgement, not an agency value. 1.3.0-sc.2: the dialog default is 25 ac. |
| CN condition | fair | Per site. |
| Antecedent moisture | II | III where the Southern Lowcountry manual governs (verify, section 4). |
| Sheet-flow cap (segments) | 100 m | 30.48 m (100 ft). 1.3.0-sc.2: the default is 100 ft. |
| P2 | none | NOAA Atlas 14 point value in inches. 4.5 in for Beaufort County per the draft table above (114.3 mm). |
| Clip buffer | 2,000 m (6,562 ft) | Fine. |
| Floodplain width indicator | crossings of 10 km² (3.86 mi²) and up | Fine. Indicator only. |
| Coverage: sag depth | 0.3 m (0.98 ft) | Consider 0.15 m on lidar in flat terrain. Judgement. |
| Fill review depths | 0.5 m and 1.0 m (1.64 and 3.28 ft) | Consider 0.3 m and 0.6 m in flat terrain. Judgement. |
| Channel n | 0.035 | Per site. |

## 6. Units in 1.3.0-sc.2: what is US customary and what is not

Display units (a term used here for the units a person types and reads, as opposed to the units
the calculation and the files use) are US customary by default. The switch is the environment
variable `QEHT_UNITS`: `us` (default) or `si` (the upstream behaviour, used by the upstream tests).

US customary in 1.3.0-sc.2:

1. Every numeric dialog input of all 28 tools: label, default and limits. The typed value is
   converted to SI before the calculation. Lengths in ft, areas in acres, depths in inches,
   density in lb/ft³, K and R in US RUSLE units (factors 0.1317 and 17.02, Foster et al. 1981).
2. HTML run report, crossing review sheets, review register text, change report, alignment profile
   chart: ft, mi, acres (with mi² from 640 ac up), inches, 100-ft stationing, scale bars in ft or mi.
3. KMZ: balloons in US units, station posts every 1,000 ft in place of kilometre posts.
4. Tables `*_us.csv` and the workbook (since 1.3.0-sc.1).
5. Processing log lines, through a text filter (a pattern search that rewrites "12 m" as "39.4 ft"
   in a finished sentence). It is less exact than the items above; a metric value in an unusual
   sentence can slip through.

Still metric, by design or not done:

1. The calculation core, the rasters, the GeoPackage with its field names, and the CSVs without
   `_us`. These are the record of the run and the exchange format (schema `qeht-heas-1`), and
   keeping them SI keeps the 845 upstream checks and the golden fixture valid. A prepared DEM is
   therefore stored in metres.
2. Raster and field inputs: a P2 raster is read in mm, R and K rasters and the soil K field in SI
   RUSLE units, a DEM in metres (Prepare DEM converts feet). Only typed numbers are converted.
3. `tables/review_register.csv`, `tables/coverage_check.csv` and the other SI tables: column names
   keep `_m` and `_km2`. The finding and evidence text inside them is in US units.
4. JSON blocks in the package metadata (`tc_params_json`, `tc_basis_json` and similar).
5. Error messages raised by the core (for example a range check), the tool help panels, the
   bundled user guide (`help/`), `DOCUMENTATION.md` and the upstream README body.
6. Erosion land-cover lookups (C and P) are WorldCover only. Give a C raster for NLCD work.

Settings files record their units. A `settings.json` saved in one mode is converted when it is
re-run in the other; files from upstream or 1.3.0-sc.1 are read as SI.

## 7. License and attribution

QEHT is Copyright (C) 2026 Edmond Akello, GPL-2.0-or-later. This repository is a derived work, so
it must stay under the GPL: the placeholder MIT `LICENSE` that the new repository started with was
replaced by the upstream GPL v2 text. The upstream history, copyright notices, `CITATION.cff` and
DOI are kept. `NOTICE.md` lists the changed files and the date, as GPL v2 section 2(a) requires.

## 8. Verification

| Suite | Upstream baseline | 1.3.0-sc.1 | 1.3.0-sc.2 |
|---|---|---|---|
| Pure suites, SI mode (NumPy + GDAL 3.8.4) | 845 pass | 882 pass | 892 pass |
| QGIS smoke, SI mode (QGIS 3.34.4) | not run | 100 pass, 0 fail | 100 pass, 0 fail |
| QGIS end-to-end, SI mode (QGIS 3.34.4) | not run | 26 pass, 0 fail | 26 pass, 0 fail |
| QGIS US-units run (`tests/qgis_us.py`) | n/a | n/a | 21 pass, 0 fail |

The US-units run does the pipeline twice on the synthetic site, once in SI and once in US mode
with the same inputs typed in acres, feet and inches. It checks that both packages hold the same
numbers, that a US settings file re-run in SI mode reproduces the package, and that the visible
text of the HTML report, the crossing sheets and the KMZ holds no metric quantity. Two upstream
checks in `tests/test_runoff.py` were changed for the wetland CN of 98.

Not tested: a real SC lidar DEM, QGIS 3.44 or 4.x (the upstream CI matrix), and the plugin loaded
in the QGIS desktop interface.
