# -*- coding: utf-8 -*-
"""South Carolina / US customary fork (1.3.0-sc.1): unit conversions, the
foot-grid guard, elevation-unit conversion in Prepare DEM, NLCD lookups and
the US tables and workbook. NumPy + the GDAL bindings, no QGIS.

    python -m qeht.tests.test_us_units
"""

import csv
import math
import os
import sys
import tempfile

import numpy as np

from ..core import units_us as U
from ..core.conditioning.prepare import prepare_dem, resolve_z_unit, Z_UNITS
from ..core.raster import RasterError, check_metric_grid, linear_unit_m, read_dem
from ..core.report.characteristics import (characteristics_rows, write_characteristics_us_csv,
                                           write_tc_us_csv)
from ..core.report.xlsx_layout import CHARACTERISTICS, write_workbook
from ..core.runoff.curve_number import LC_GROUPS, NLCD_CLASSES, runoff_block, tr55_lookup, value_grid
from ..core.runoff.tc import KERBY_N, SHEET_N, tc_block
from .test_exports import package, read_xlsx_cells

FAILURES = []


def check(name, condition, detail=""):
    print(f"  [{'PASS' if condition else 'FAIL'}] {name}" + (f"   {detail}" if detail else ""))
    if not condition:
        FAILURES.append(name)


def close(a, b, rel=1e-9):
    return a is not None and math.isclose(a, b, rel_tol=rel, abs_tol=1e-12)


def wkt(epsg):
    from osgeo import osr
    s = osr.SpatialReference()
    s.ImportFromEPSG(epsg)
    return s.ExportToWkt()


def write_dem(path, epsg, x0, y0, cell, data, unit=None):
    from osgeo import gdal
    gdal.UseExceptions()
    rows, cols = data.shape
    ds = gdal.GetDriverByName("GTiff").Create(path, cols, rows, 1, gdal.GDT_Float32)
    ds.SetGeoTransform((x0, cell, 0.0, y0, 0.0, -cell))
    ds.SetProjection(wkt(epsg))
    ds.GetRasterBand(1).WriteArray(data.astype(np.float32))
    if unit:
        ds.GetRasterBand(1).SetUnitType(unit)
    ds = None
    return path


def test_factors():
    print("conversion factors")
    check("1 mi = 5280 ft", close(U.FT_PER_M * 1000.0 / U.MI_PER_KM, 5280.0))
    check("1 km2 = 247.105 acres", close(U.AC_PER_KM2, 247.10538146716534))
    check("1 mi2 = 640 acres = 2.589988 km2", close(1.0 / U.MI2_PER_KM2, 2.589988110336))
    check("1 t/ha = 0.44609 short tons/acre", close(U.TON_PER_T / U.AC_PER_HA, 0.4460896, 1e-6))
    check("US survey foot is 2 ppm longer than the international foot",
          close(U.US_SURVEY_FT_M / 0.3048 - 1.0, 2.0e-6, 1e-3))
    check("stationing", U.station(376.428) == "12+35.00" and U.station(0.0) == "0+00.00"
          and U.station(30.48) == "1+00.00" and U.station(None) is None,
          str(U.station(376.428)))
    check("field names carry the US unit",
          [U.us_name(f, u) for f, u in (("lfp_length_m", "m"), ("area_km2", "km2"),
                                        ("perimeter_km", "km"), ("map_mm", "mm/yr"),
                                        ("fp_w_1p0_m", "m"), ("ero_a_mean_tha", "t/ha/yr"),
                                        ("outlet_x", "m"), ("usle_k", "t.ha.h/(ha.MJ.mm)"))]
          == ["lfp_length_ft", "area_ac", "perimeter_mi", "map_in", "fp_w_1p0m_ft",
              "ero_a_mean_tons_ac", "outlet_x", "usle_k_us"])
    check("coordinates are not converted", U.convert(500000.0, "m", "outlet_x") == 500000.0)
    check("K: 0.0395 SI = 0.30 US", close(U.convert(0.0395, "t.ha.h/(ha.MJ.mm)"), 0.0395 / 0.1317))
    cols, rows = U.to_us(["outlet_uid", "chainage_m", "area_km2", "lfp_length_m", "lfp_slope_1085",
                          "tc_kirpich_min", "flat_note"],
                         [{"outlet_uid": "X1", "chainage_m": 304.8, "area_km2": 2.589988110336,
                           "lfp_length_m": 1609.344, "lfp_slope_1085": 0.004,
                           "tc_kirpich_min": 31.0, "flat_note": None}])
    r = rows[0]
    check("to_us: one square mile, one mile, station 10+00",
          cols == ["outlet_uid", "chainage_ft", "station", "area_ac", "area_mi2", "lfp_length_ft",
                   "lfp_slope_1085", "tc_kirpich_min", "flat_note"]
          and close(r["area_ac"], 640.0) and close(r["area_mi2"], 1.0)
          and close(r["lfp_length_ft"], 5280.0) and r["station"] == "10+00.00"
          and r["lfp_slope_1085"] == 0.004 and r["tc_kirpich_min"] == 31.0, str(r))
    check("units row lines up with the columns",
          U.units_row(["chainage_m", "area_km2", "lfp_slope_1085"]) == ["ft", "sta", "ac", "mi2", "m/m"])


def test_guard(tmp):
    print("foot-grid guard")
    z = np.add.outer(np.arange(40.0), np.arange(40.0))
    ft = write_dem(os.path.join(tmp, "sp_ft.tif"), 6570, 2000000.0, 200000.0, 5.0, z)
    m = write_dem(os.path.join(tmp, "utm.tif"), 6346, 500000.0, 3570000.0, 2.0, z)
    mz = write_dem(os.path.join(tmp, "utm_ftz.tif"), 6346, 500000.0, 3570000.0, 2.0, z, unit="ft")
    f, name = linear_unit_m(wkt(6570))
    check("State Plane SC (ft) reads as 0.3048 m per unit", close(f, 0.3048), f"{f} {name}")
    try:
        read_dem(ft)
        check("a State Plane feet DEM is refused", False)
    except RasterError as e:
        check("a State Plane feet DEM is refused, with the remedy",
              "Prepare DEM" in str(e) and "not metres" in str(e))
    a, v, info = read_dem(m)
    check("a UTM 17N DEM in metres is read", a.shape == (40, 40) and v.all())
    try:
        read_dem(mz)
        check("elevations declared in feet are refused", False)
    except RasterError as e:
        check("elevations declared in feet are refused", "elevations" in str(e))
    check_metric_grid("", "")
    check("a grid without a CRS passes the unit guard (other checks handle it)", True)


def test_prepare(tmp):
    print("Prepare DEM: feet to metres")
    c, r = np.meshgrid(np.arange(120) + 0.5, np.arange(120) + 0.5)
    z_ft = 20.0 + 0.02 * c * 5.0 + 0.01 * r * 5.0            # feet, a plane
    src = write_dem(os.path.join(tmp, "bft.tif"), 6570, 2050000.0, 210000.0, 5.0, z_ft)
    try:
        prepare_dem([src], os.path.join(tmp, "x.tif"))
        check("feet CRS with no stated elevation unit is refused in auto", False)
    except ValueError as e:
        check("feet CRS with no stated elevation unit is refused in auto", "will not guess" in str(e))
    out = os.path.join(tmp, "prep.tif")
    log = prepare_dem([src], out, target=6346, z_unit="international_foot")
    a, v, info = read_dem(out)
    check("output CRS is metric and cells are the native 5 ft in metres (1.5 m)",
          close(linear_unit_m(info.projection_wkt)[0], 1.0) and close(info.cell_width, 1.5),
          f"{info.cell_width}")
    lo, hi = float(a[v].min()), float(a[v].max())
    check("elevations are in metres (20-38 ft plane -> 6.1-11.6 m)",
          6.0 < lo < 6.6 and 11.0 < hi < 11.7, f"{lo:.2f}-{hi:.2f}")
    check("the log records the unit and the factor",
          log["input_elevation_unit"] == "international_foot"
          and close(log["elevation_factor_to_m"], 0.3048) and "converted from" in log["qeht_prep"])
    # slope of the plane survives: 0.02 ft/ft east, 0.01 ft/ft south -> |grad| = 0.02236
    gy, gx = np.gradient(np.where(v, a, np.nan), info.cell_height, info.cell_width)
    g = np.hypot(gx, gy)
    g = g[np.isfinite(g)]
    check("the plane's slope is unchanged by the conversion (0.0224 ft/ft)",
          abs(float(np.median(g)) - math.hypot(0.02, 0.01)) < 2e-4, f"{float(np.median(g)):.5f}")
    try:
        prepare_dem([src], os.path.join(tmp, "y.tif"), target=6570, z_unit="international_foot")
        check("a target CRS in feet is refused", False)
    except ValueError as e:
        check("a target CRS in feet is refused", "not metres" in str(e))
    check("unit resolution", resolve_z_unit("auto", "US survey foot", 1.0)[0] == "us_survey_foot"
          and resolve_z_unit("auto", "", 1.0)[0] == "metre"
          and resolve_z_unit("metre", "ft", 0.3048)[0] == "metre"
          and close(Z_UNITS["us_survey_foot"], 0.3048006096012192))


def test_nlcd():
    print("NLCD land cover")
    lut = tr55_lookup("fair")
    check("NLCD classes have TR-55 curve numbers; wetlands 98 (user decision); ice none",
          all(c in lut for c in NLCD_CLASSES if c != 12) and lut[90] == (98, 98, 98, 98)
          and lut[95] == (98, 98, 98, 98) and 12 not in lut)
    check("TR-55 Table 2-2 values: 1/4 acre, 1/8 acre, commercial, woods fair, open space good",
          lut[22] == (61, 75, 83, 87) and lut[23] == (77, 85, 90, 92) and lut[24] == (89, 92, 94, 95)
          and lut[41] == (36, 60, 73, 79) and tr55_lookup("good")[21] == (39, 61, 74, 80))
    cls = np.array([[41, 22, 90], [82, 24, 11]])
    hsg = np.array([[1, 2, 4], [14, 3, 2]])
    cn = value_grid(cls, hsg, lut)
    check("per-cell CN: woods A 36, 1/4 acre B 75, wetland 98, crops on dual group as D 89",
          cn[0, 0] == 36 and cn[0, 1] == 75 and cn[0, 2] == 98 and cn[1, 0] == 89
          and cn[1, 1] == 94 and cn[1, 2] == 100)
    b = runoff_block(np.ones((2, 3), bool), cls, cn)
    check("land-cover shares from NLCD codes",
          close(b["lc_pct_tree"], 100 / 6) and close(b["lc_pct_built"], 200 / 6)
          and close(b["lc_pct_wetland"], 100 / 6) and close(b["lc_pct_water"], 100 / 6)
          and close(b["cn_coverage_pct"], 100.0))
    codes = [c for g in LC_GROUPS.values() for c in g]
    check("no class code is in two groups", len(codes) == len(set(codes)))
    check("sheet-flow n and Kerby N for NLCD; none on water and wetland",
          SHEET_N[41] == 0.40 and SHEET_N[24] == 0.011 and SHEET_N[11] is None
          and KERBY_N[42] == 0.80 and KERBY_N[23] == 0.02 and KERBY_N[95] is None)


def test_tc_inches():
    print("time of concentration in US units")
    # 1 mile path, 0.5 % slope, 1 sq mi: Kirpich in the original US form
    # Tc [min] = 0.0078 L^0.77 S^-0.385, L in ft (Kirpich 1940)
    fp = {"lfp_length_m": 1609.344, "lfp_slope_1085": 0.005}
    out = tc_block(fp, {"area_km2": 2.589988})
    us = 0.0078 * 5280.0 ** 0.77 * 0.005 ** -0.385
    # 0.0078 x 3.28084^0.77 = 0.01947, rounded to 0.0195 in the SI form: 0.15 % apart
    check("Kirpich: the SI form equals the US form within 0.2 % (coefficient rounding)",
          abs(out["tc_kirpich_min"] / us - 1.0) < 2e-3, f"{out['tc_kirpich_min']:.2f} vs {us:.2f} min")
    check("Kirpich is flagged outside its range on a 0.5 % slope",
          out["tc_kirpich_flag"].startswith("outside"))


def test_tables(tmp):
    print("US tables and workbook")
    pkg, cr = package(tmp)
    cols, rows = characteristics_rows(pkg)
    out, n = write_characteristics_us_csv(pkg, os.path.join(tmp, "chars_us.csv"))
    with open(out, newline="", encoding="utf-8") as f:
        data = list(csv.reader(f))
    hdr, units, body = data[0], data[1], data[2:]
    check("US table: one row per crossing under a units row",
          n == len(rows) == len(body) and len(units) == len(hdr))
    check("US table: acres and square miles, feet, no metric lengths",
          "area_ac" in hdr and "area_mi2" in hdr and "lfp_length_ft" in hdr
          and "area_km2" not in hdr and "lfp_length_m" not in hdr
          and units[hdr.index("area_ac")] == "ac" and units[hdr.index("lfp_length_ft")] == "ft")
    by = {r["outlet_uid"]: r for r in rows}
    uid = body[0][hdr.index("outlet_uid")]
    check("US table: values converted from the SI table",
          close(float(body[0][hdr.index("area_ac")]), by[uid]["area_km2"] * U.AC_PER_KM2, 1e-5)
          and close(float(body[0][hdr.index("lfp_length_ft")]), by[uid]["lfp_length_m"] / 0.3048, 1e-5)
          and close(float(body[0][hdr.index("outlet_x")]), by[uid]["outlet_x"], 1e-9))
    tc, _ = write_tc_us_csv(pkg, os.path.join(tmp, "tc_us.csv"))
    with open(tc, newline="", encoding="utf-8") as f:
        th = next(csv.reader(f))
    check("Tc table in US units keeps minutes", "tc_kirpich_min" in th and "lfp_length_ft" in th)
    wb = write_workbook(pkg, os.path.join(tmp, "wb_us.xlsx"), units="us")
    cc = read_xlsx_cells(wb, 1)
    last = read_xlsx_cells(wb, 6)                    # 5 SI sheets, then 'Units'
    row1 = {v: k for k, v in cc.items() if k[-1] == "1" and not k[-2].isdigit()}
    ai = row1["Area"][:-1]
    check("workbook: Units sheet last, area in acres with a square-mile column",
          last.get("A1") == "Item" and cc[f"{ai}2"] == "ac"
          and "Area (sq mi)" in row1 and cc[row1["Area (sq mi)"][:-1] + "2"] == "mi²"
          and "Station" in row1, str(sorted(row1)[:6]))
    si = write_workbook(pkg, os.path.join(tmp, "wb_si.xlsx"))
    check("workbook: the SI layout is unchanged by default",
          read_xlsx_cells(si, 1)["F2"] == "km²" and len(CHARACTERISTICS) > 40)


def test_display_mode():
    """Fork 1.3.0-sc.2: the display-unit switch (QEHT_UNITS) and its text helpers."""
    print("\nDisplay mode (US default, SI for the upstream suites)")
    from ..core.report import kmz
    from ..core.runoff.curve_number import tr55_lookup
    check("the test package runs in SI mode", U.mode() == "si" and not U.is_us())
    check("SI text is the upstream text", U.tlen(12.0) == "12 m" and U.scale_bar(260.0)[1] == "200 m"
          and U.us_text("moved 3.2 m") == "moved 3.2 m" and kmz.fmt(1.5, 3, "km²") == "1.5 km²")
    try:
        U.set_mode("us")
        check("lengths in feet, long lengths in miles", U.tlen(100.0) == "328 ft"
              and U.tlen_long(1609.344).endswith("mi"), f"{U.tlen(100.0)} | {U.tlen_long(1609.344)}")
        check("areas in acres, with square miles from 640 ac up",
              U.tarea(0.1).endswith(" ac") and "mi²" in U.tarea(10.0), f"{U.tarea(0.1)} | {U.tarea(10.0)}")
        bar_m, label = U.scale_bar(260.0)
        check("scale bar is a round number of feet", label == "500 ft" and close(bar_m, 152.4), label)
        check("stationing replaces chainage", U.chain(304.8) == "10+00.00" and kmz.chainage(304.8) == "10+00.00")
        check("KMZ values convert by unit", kmz.fmt(1.0, 3, "km²") == "247.1 ac"
              and kmz.fmt(1000.0, 0, "m") == "3,281 ft" and kmz.fmt(0.01, 4, "m/m") == "0.01 ft/ft",
              f"{kmz.fmt(1.0, 3, 'km²')} | {kmz.fmt(1000.0, 0, 'm')} | {kmz.fmt(0.01, 4, 'm/m')}")
        check("dialog label and factor: km2 -> acres, mm -> in, m -> ft",
              U.us_param("X", "Stream threshold (km2)") == ("Stream threshold (acres)", 1.0 / U.AC_PER_KM2)
              and close(U.us_param("X", "Depth (mm)")[1], 25.4) and close(U.us_param("X", "Width (m)")[1], 0.3048))
        check("log filter", U.us_text("cells of 5 x 5 m, A=0.5 km2")
              == "cells of 16.4 x 16.4 ft, A=124 ac", U.us_text("cells of 5 x 5 m, A=0.5 km2"))
    finally:
        U.set_mode("si")
    lut = tr55_lookup("fair")
    check("wetlands (NLCD and WorldCover 90, 95) are CN 98 in every soil group",
          all(tuple(lut[k]) == (98, 98, 98, 98) for k in (90, 95)), str(lut[90]))


def main(argv=None):
    tmp = tempfile.mkdtemp(prefix="qeht_us_")
    test_display_mode()
    test_factors()
    test_guard(tmp)
    test_prepare(tmp)
    test_nlcd()
    test_tc_inches()
    test_tables(tmp)
    print()
    if FAILURES:
        print(f"{len(FAILURES)} CHECK(S) FAILED: " + "; ".join(FAILURES))
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
