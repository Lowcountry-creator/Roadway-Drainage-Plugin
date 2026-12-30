# Using the plugin for South Carolina roadway drainage

Working notes for the SC / US customary fork (1.3.0-sc.1). Read `SC_REVIEW.md` first for what is
verified and what is not. Assumed area: Lowcountry (Beaufort / Jasper). Criteria marked UNVERIFIED
there need a check against the agency document.

## 0. Install

1. Do not install this next to the official QEHT plugin. Both register the Processing provider
   `qeht`. Uninstall one before installing the other.
2. Build a zip whose top folder is `qeht`:
   `git archive --format=zip --prefix=qeht/ -o qeht_sc.zip HEAD`
3. QGIS: Plugins > Manage and Install Plugins > Install from ZIP.

The tools appear under Plugins > QEHT Engineering Hydrology and in the Processing Toolbox.

## 1. Data to collect

| Input | SC source | Notes |
|---|---|---|
| DEM | USGS 3DEP 1 m lidar DEM tiles | UTM zone 17N, metres, elevations in metres. No unit conversion needed. Easiest path. |
| DEM (alternative) | SCDNR county lidar DEMs on NOAA Digital Coast | State Plane feet with elevations in feet. Example: Beaufort County 2013, international feet, 5 ft cells. Must go through Prepare DEM (step 2). Read the unit in the product metadata. |
| Road centerline | SCDOT or county GIS, or the design alignment | Any CRS. One line in station order is best. |
| Land cover | NLCD (MRLC) | Class codes are recognised. The CN match is a proxy. |
| Soils | NRCS SSURGO / gSSURGO | Polygons with a hydrologic soil group field (`hydgrp`). Dual groups are used as D. SSURGO `kwfact` is in US units: multiply by 0.1317 before using it as the K field. |
| Mapped streams (optional) | NHD or 3DHP flowlines, county ditch inventory | Used only to check the DEM streams. |
| P2 | NOAA Atlas 14, Vol. 2, Ver. 3.0, point value at the site | 2-yr 24-h depth in inches. |

Vertical datum: NAVD88 in, NAVD88 out. The plugin does not change the datum.

## 2. Prepare the DEM

Processing Toolbox > QEHT > Prepare DEM for hydrology.

1. DEM raster(s): all tiles of one product.
2. Clip to polygons or extent: the project corridor. Keep the 2,000 m (6,562 ft) buffer unless the
   contributing area is known to be larger.
3. Target CRS: "South Carolina: NAD83(2011) / UTM zone 17N (EPSG:6346)".
4. Cell size: blank (native). A 5 ft DEM becomes 1.5 m.
5. Elevation unit of the input DEM: Metres for 3DEP. International feet or US survey feet for
   county DEMs, as the metadata says. Leave Auto only if the file states its unit; Auto refuses a
   feet CRS with no stated unit.
6. Resampling: Bilinear.
7. DEM source: the product name and year, for the record.

Check the log line "Input elevation unit". If any routing tool reports "not metres", the DEM
skipped this step.

Memory: there is no tiling. Each tool prints a memory estimate before it runs. If it is close to
free RAM, clip tighter or resample to 3 m.

## 3. Run the pipeline

Plugins > QEHT Engineering Hydrology > Run hydrology pipeline.

| Setting | SC value |
|---|---|
| DEM | The prepared DEM |
| Road alignment | The centerline |
| Start chainage (m) | Start station in metres (station in ft x 0.3048). Output stationing is in feet. |
| Run | "Stop after crossing candidates" on the first pass |
| Stream threshold in acres | 10 to 25 to start (judgement). Leave the km² box at its default; the acres box wins. |
| Flat resolution | Barnes 2014 |
| Burn crossings through embankments | On. Lidar sees the embankment, not the pipe. |
| Land cover | NLCD raster |
| Soil polygons + HSG field | SSURGO with `hydgrp` |
| Hydrologic condition | Per site |
| Antecedent moisture | II, or III where the Southern Lowcountry manual governs (verify) |
| P2 in inches | NOAA Atlas 14 value. Leave the mm box blank. |
| Mapped waterways | NHD / 3DHP lines, if available |
| DEM uncertainty | Custom sigma 0.10 m for QL2 lidar, or the value in the lidar report |
| US customary tables and workbook | On (default) |

First pass: edit `layers/crossing_candidates.gpkg`. Accept, reject, move or add candidates and set
`on_site` to yes where a pipe or culvert exists. Second pass: run again from the run's
`settings.json` with Run set to the full run.

## 4. Package tool settings worth changing

If you run "Build design hydrology package" directly (Processing Toolbox), set:

1. Sheet-flow cap: 30.48 (100 ft) instead of 100.
2. Channel Manning n: per site instead of 0.035.

## 5. Read the results

| File | Units | Use |
|---|---|---|
| `tables/catchment_characteristics_us.csv` | ft, mi, ac, mi², in. Row 2 is the units row. | Design input sheet |
| `tables/time_of_concentration_us.csv` | minutes, ft, ac | Tc comparison |
| `exports/design_hydrology.xlsx` | US customary, with a Units sheet | Same tables, formatted |
| `tables/*.csv` without `_us`, `package/design_hydrology.gpkg` | SI | Record of the run |
| `report/run_report.html`, `report/crossing_sheets.html`, KMZ | SI (not converted yet) | Review |
| `tables/review_register.csv` | SI text | Work the high findings first |

Columns to use downstream:

1. `area_ac` for Rational and NRCS methods. `area_mi2` for the USGS regression equations
   (SIR 2023-5006 rural; SIR 2014-5030 urban and small rural).
2. `lfp_length_ft`, `lfp_slope_1085`, and the overland / channel split for a hand Tc.
3. `cn_ii`, `cn_export` with `cn_coverage_pct`. If coverage is well under 100 %, wetlands or water
   are missing from the composite: fix the lookup before using the CN.
4. `tc_tr55_min` and `tc_scs_lag_min`. Expect Kirpich to be flagged outside its slope range.
   Apply the agency minimum Tc yourself.
5. `station` for the crossing location along the alignment.

The plugin stops here. Peak flow, pipe size, headwater, tailwater and tidal checks are done in
HY-8, PCSWMM, HEC-RAS or by hand.

## 6. Checks before trusting a crossing

1. Flat-method flag (`flat_sensitive`, `flat_moved`): the catchment depends on how flats were
   routed. Field check or compare with mapped ditches.
2. Fill-depression review: deep fills at the road usually mean a missing culvert in the DEM. Add
   the crossing and burn it.
3. Catchments that reach the clip edge (`clip_edge`, truncated flag): area is a lower bound.
4. Crossings in or near tidal marsh: the delineation is not meaningful. Use tidal analysis.
5. Compare two or three crossings with a hand delineation from contours before relying on a batch.

## 7. Known gaps

See `SC_REVIEW.md` section 6. Most dialog inputs and the HTML / KMZ outputs are still metric.

Quick conversions for the metric dialogs: 1 ft = 0.3048 m, 100 ft = 30.48 m, 1 ac = 0.004047 km²,
1 mi² = 2.59 km², 1 in = 25.4 mm.
