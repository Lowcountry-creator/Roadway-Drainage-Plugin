# Notice of modification

This repository is a modified copy of **QEHT: QGIS Engineering Hydrology Toolkit** 1.3.0.

- Original work: Copyright (C) 2026 Edmond Akello, https://github.com/EdmondAkello/qeht
  (commit `95b5e3c`), DOI 10.5281/zenodo.23393476.
- License: GNU General Public License, version 2 or (at your option) any later version. See
  `LICENSE`. This modified copy is distributed under the same license.
- Cite the original work as given in `CITATION.cff`.

## Changes (South Carolina / US customary fork, 1.3.0-sc.1), 2026-12-30

Changed files:

| File | Change |
|---|---|
| `core/raster.py` | `read_dem` refuses a grid whose CRS or elevations are in feet |
| `core/conditioning/prepare.py` | Elevation unit of the input (feet to metres); a target CRS in feet is refused |
| `core/runoff/curve_number.py` | NLCD classes in the TR-55 curve number lookup and land-cover groups |
| `core/runoff/tc.py` | NLCD classes in the sheet-flow n and Kerby N lookups |
| `core/report/characteristics.py` | US customary characteristics and Tc tables |
| `core/report/xlsx_layout.py` | US customary workbook |
| `processing_provider/alg_prepare_dem.py` | Elevation unit input; EPSG:6346 target option |
| `processing_provider/alg_pipeline.py` | Stream threshold in acres, P2 in inches, US tables and workbook |
| `processing_provider/alg_build_exchange.py` | P2 in inches |
| `processing_provider/alg_export_package.py` | Workbook units option |
| `processing_provider/base.py` | Land cover label |
| `tests/qgis_smoke.py`, `tests/qgis_e2e.py` | Checks for the changes above |
| `metadata.txt`, `README.md`, `CHANGELOG.md` | Fork identity and change record |

New files: `core/units_us.py`, `tests/test_us_units.py`, `docs/SC_REVIEW.md`, `docs/SC_USAGE.md`,
`NOTICE.md`.

## Changes (1.3.0-sc.2), 2026-12-30

Changed files:

| File | Change |
|---|---|
| `processing_provider/base.py` | Dialog inputs shown and typed in US customary units; log lines filtered to US units |
| `processing_provider/alg_pipeline.py`, `processing_provider/alg_build_exchange.py` | Defaults through the units hook; settings file records its units |
| `core/runoff/curve_number.py` | Wetlands (classes 90 and 95) are CN 98 |
| `core/report/run_report.py`, `core/report/kmz.py`, `core/review/sheets.py`, `core/review/register.py`, `core/review/changes.py`, `core/network/profile.py` | Text, tables, scale bars and stationing in display units |
| `core/network/coverage.py`, `core/network/mapped.py`, `core/network/floodplain.py`, `core/watershed/section.py`, `core/review/depressions.py`, `core/review/sensitivity.py`, `core/runoff/tc.py` | Note and flag text in display units |
| `tests/__init__.py` | The upstream suites run in SI mode |
| `tests/test_runoff.py` | Two expectations changed for the wetland CN |
| `.github/workflows/tests.yml` | Runs `tests/qgis_us.py` |
| `core/units_us.py`, `tests/test_us_units.py`, `docs/`, `metadata.txt`, `README.md`, `CHANGELOG.md` | Display-units switch, checks and change record |

New file: `tests/qgis_us.py`.

The numerical core, the rasters and the design hydrology package (schema `qeht-heas-1`) remain in
SI units. With `QEHT_UNITS=si` every output text is the upstream text, except the wetland curve
number.
