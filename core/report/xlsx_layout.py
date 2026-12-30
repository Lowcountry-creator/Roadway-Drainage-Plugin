# -*- coding: utf-8 -*-
# QEHT - QGIS Engineering Hydrology Toolkit
# Licensed under the GNU General Public License v2 or later.
"""Column order of the XLSX workbook (F11, v0.23).

One config list per sheet, so the order can be matched to a house
workbook later without code changes. Each entry:
(field, source layer, header, unit, number format). Source layers are
crossings, catchments, flowpaths and extra (values joined by outlet_uid
from outside the package, such as the flat-method check). Every column is
always written, empty where the package has no value, so the layout stays
fixed from one run to the next.

No QGIS imports, no GDAL.
"""

import json
import math

from ..interop import gpkg

CHARACTERISTICS = [
    # 1. identity and location
    ("outlet_uid", "crossings", "ID", "", None),
    ("status", "crossings", "Status", "", None),
    ("chainage_m", "crossings", "Chainage", "m", "0.0"),
    ("outlet_x", "crossings", "Easting", "m", "0.00"),
    ("outlet_y", "crossings", "Northing", "m", "0.00"),
    # 2. area
    ("area_km2", "catchments", "Area", "km²", "0.0000"),
    # 3. flow path length and drop
    ("lfp_length_m", "flowpaths", "LFP length", "m", "0.0"),
    ("lfp_drop_m", "flowpaths", "LFP drop", "m", "0.00"),
    # 4. elevations and relief
    ("elev_max_m", "catchments", "Elevation max", "m", "0.0"),
    ("elev_min_m", "catchments", "Elevation min", "m", "0.0"),
    ("elev_mean_m", "catchments", "Elevation mean", "m", "0.0"),
    ("relief_m", "catchments", "Relief", "m", "0.0"),
    # 5. slopes
    ("lfp_slope_1085", "flowpaths", "LFP slope 10-85", "m/m", "0.00000"),
    ("lfp_slope", "flowpaths", "LFP slope drop/length", "m/m", "0.00000"),
    ("catch_slope_horn", "catchments", "Catchment slope (Horn)", "m/m", "0.0000"),
    ("catch_relief_ratio", "catchments", "Relief ratio", "m/m", "0.0000"),
    # 6. flow-path segments
    ("lfp_overland_m", "flowpaths", "Overland length", "m", "0.0"),
    ("lfp_overland_slope", "flowpaths", "Overland slope", "m/m", "0.0000"),
    ("lfp_sheet_m", "flowpaths", "Sheet-flow length", "m", "0.0"),
    ("lfp_shallow_m", "flowpaths", "Shallow-flow length", "m", "0.0"),
    ("lfp_channel_m", "flowpaths", "Channel length", "m", "0.0"),
    ("lfp_channel_slope", "flowpaths", "Channel slope", "m/m", "0.00000"),
    # 7. channel slopes at the crossing
    ("ch_slope_us", "crossings", "Channel slope upstream", "m/m", "0.00000"),
    ("ch_slope_ds", "crossings", "Channel slope downstream", "m/m", "0.00000"),
    # 8. time of concentration
    ("tc_kirpich_min", "crossings", "Tc Kirpich", "min", "0.0"),
    ("tc_kerby_kirpich_min", "crossings", "Tc Kerby + Kirpich", "min", "0.0"),
    ("tc_scs_lag_min", "crossings", "Tc SCS lag", "min", "0.0"),
    ("tc_tr55_min", "crossings", "Tc TR-55", "min", "0.0"),
    ("tc_bransby_williams_min", "crossings", "Tc Bransby-Williams", "min", "0.0"),
    # 9. runoff
    ("cn_ii", "catchments", "CN (AMC II)", "", "0.0"),
    ("cn_amc", "catchments", "AMC", "", None),
    ("cn_export", "catchments", "CN exported", "", "0.0"),
    ("rational_c", "catchments", "Rational C", "", "0.00"),
    # 10. rainfall
    ("rain_zone", "catchments", "Rain zone", "", None),
    ("map_mm", "catchments", "Mean annual rainfall", "mm/yr", "0"),
    # 11. soils
    ("soil_texture", "catchments", "Soil texture", "", None),
    ("soil_hsg", "catchments", "HSG", "", None),
    ("usle_k", "catchments", "USLE K", "t.ha.h/(ha.MJ.mm)", "0.0000"),
    # 12. widths
    ("fp_w_1p0_m", "crossings", "Floodplain width (bed + 1 m)", "m", "0.0"),
    ("xs_bankfull_w_m", "crossings", "Channel bank-full width", "m", "0.0"),
    ("xs_bankfull_d_m", "crossings", "Channel bank-full depth", "m", "0.00"),
    ("xs_w_1p0_m", "crossings", "Channel width (bed + 1 m)", "m", "0.0"),
    # 13. flags
    ("flat_sensitive", "extra", "Flat-sensitive", "0/1", "0"),
    ("flat_moved", "extra", "Channel moves with flat method", "0/1", "0"),
    ("xs_quality", "crossings", "Channel section quality", "", None),
    ("map_agrees", "crossings", "Agrees with mapped drainage", "0/1", "0"),
    # 14. structure on site (1.3; appended so earlier columns keep their place)
    ("structure_on_site", "crossings", "Structure on site", "yes/no/unknown", None),
    ("structure_ref", "crossings", "Structure reference", "", None),
]

TC = [
    ("outlet_uid", "crossings", "ID", "", None),
    ("chainage_m", "crossings", "Chainage", "m", "0.0"),
    ("area_km2", "catchments", "Area", "km²", "0.0000"),
    ("lfp_length_m", "flowpaths", "LFP length", "m", "0.0"),
    ("lfp_slope_1085", "flowpaths", "LFP slope 10-85", "m/m", "0.00000"),
    ("tc_kirpich_min", "crossings", "Kirpich", "min", "0.0"),
    ("tc_kirpich_flag", "crossings", "Kirpich validity", "", None),
    ("tc_kerby_kirpich_min", "crossings", "Kerby + Kirpich", "min", "0.0"),
    ("tc_kerby_kirpich_flag", "crossings", "Kerby validity", "", None),
    ("tc_scs_lag_min", "crossings", "SCS lag", "min", "0.0"),
    ("tc_scs_lag_flag", "crossings", "SCS validity", "", None),
    ("tc_tr55_min", "crossings", "TR-55", "min", "0.0"),
    ("tc_tr55_flag", "crossings", "TR-55 validity", "", None),
    ("tc_bransby_williams_min", "crossings", "Bransby-Williams", "min", "0.0"),
    ("tc_bransby_williams_flag", "crossings", "Bransby-Williams validity", "", None),
    ("tc_note", "crossings", "Missing inputs", "", None),
]

COVERAGE = [
    ("issue", "Finding", "", None), ("chainage_m", "Chainage", "m", "0.0"),
    ("chainage_to_m", "To chainage", "m", "0.0"), ("area_km2", "Area", "km²", "0.0000"),
    ("uid", "Proposed / flagged crossing", "", None), ("nearest_uid", "Nearest input crossing", "", None),
    ("nearest_m", "Distance to it", "m", "0.0"), ("note", "Note", "", None),
]


def _ok(v):
    return v is not None and v != "" and not (isinstance(v, float) and not math.isfinite(v))


def joined(package_path, layout, extra=None):
    """Rows (lists) in layout order, sorted along the road when chainage exists."""
    tabs = dict(gpkg.list_tables(package_path))
    lay = {n: {r["outlet_uid"]: r for r in gpkg.read_table(package_path, n, with_geometry=False)}
           for n in ("crossings", "catchments", "flowpaths") if n in tabs}
    lay["extra"] = dict(extra or {})
    uids = list(lay.get("crossings", {}))
    rows = [[lay.get(src, {}).get(u, {}).get(f) for f, src, *_ in layout] for u in uids]
    chi = [f for f, *_ in layout].index("chainage_m") if any(f == "chainage_m" for f, *_ in layout) else None
    if chi is not None:
        rows.sort(key=lambda r: (0 if _ok(r[chi]) else 1, r[chi] if _ok(r[chi]) else 0))
    return [[v if _ok(v) else None for v in r] for r in rows]


US_FORMATS = {"ft": "0.0", "ac": "0.00", "mi2": "0.0000", "mi": "0.000", "in/yr": "0.0",
              "in": "0.00"}


def sheet_to_us(sheet, fields):
    """Convert a Sheet built from an SI layout to US customary units, in place
    (fork addition, 1.3.0-sc.1): lengths in ft, areas in acres with a square-mile
    column after the first area, rainfall in inches, USLE K in US units, and a
    Station column (100-ft stations) after the chainage. `fields` are the field
    names of the sheet's columns. Coordinates stay in the DEM CRS."""
    from ..units_us import BY_UNIT, KEEP, convert, station
    hdr, units, fmts, cols = [], [], [], []           # cols: (source index, function)
    widths = [] if sheet.widths else None
    area_done = False
    for i, f in enumerate(fields):
        u = (sheet.units[i] if sheet.units else "") or ""
        key = "km2" if u == "km²" else u
        spec = BY_UNIT.get(key) if f not in KEEP else None
        hdr.append(sheet.header[i])
        units.append(spec[0] if spec else (u + " (DEM CRS)" if f in KEEP and u else u))
        fmts.append(US_FORMATS.get(spec[0], "0.0000") if spec and sheet.formats[i] else sheet.formats[i])
        cols.append((i, (lambda v, key=key, f=f: convert(v, key, f))))
        if widths is not None:
            widths.append(sheet.widths[i])
        if f == "chainage_m":
            hdr.append("Station"); units.append("sta"); fmts.append(None)
            cols.append((i, station))
            if widths is not None:
                widths.append(12)
        if key == "km2" and not area_done:
            area_done = True
            hdr.append(sheet.header[i] + " (sq mi)"); units.append("mi²"); fmts.append("0.0000")
            cols.append((i, (lambda v: convert(v, "km2") / 640.0
                             if isinstance(v, (int, float)) else v)))
            if widths is not None:
                widths.append(12)
    sheet.rows = [[fn(r[i]) for i, fn in cols] for r in sheet.rows]
    sheet.header, sheet.units, sheet.formats, sheet.widths = hdr, units, fmts, widths
    return sheet


US_NOTE = [
    ["Units", "US customary: ft, mi, acres, square miles, inches. Converted from the SI values of "
              "the design hydrology package when this workbook was written; nothing was recomputed."],
    ["Length", "1 ft = 0.3048 m exactly (international foot)."],
    ["Area", "1 acre = 4046.8564224 m²; 1 mi² = 640 acres."],
    ["Rainfall", "1 in = 25.4 mm."],
    ["USLE K", "K (US) = K (SI) / 0.1317 (Foster et al. 1981, J. Soil and Water Conservation "
               "36(6):355-359; USDA Agriculture Handbook 703, 1997)."],
    ["Station", "Chainage along the road in 100-ft stations (12+34.56 = 1,234.56 ft)."],
    ["Coordinates", "Easting and Northing stay in the DEM CRS (metres)."],
    ["Slopes", "Dimensionless (ft/ft = m/m)."],
    ["SI record", "The sheets 'Run metadata' and 'Field dictionary', the GeoPackage and the CSVs "
                  "without the _us suffix are in SI and are the record of the run."],
]


def workbook_sheets(package_path, extra=None, register=None, sensitivity=None, units="si"):
    """The sheets of the QEHT workbook as core.report.xlsx.Sheet objects
    (five, plus the review register when one is given). units="us" converts
    the value sheets to US customary units and adds a 'Units' sheet at the end
    (sheet positions stay as in the SI workbook)."""
    from .xlsx import Sheet
    if units not in ("si", "us"):
        raise ValueError("units must be 'si' or 'us'")
    us = units == "us"
    tabs = dict(gpkg.list_tables(package_path))
    sheets = []
    for name, layout in (("Catchment characteristics", CHARACTERISTICS),
                         ("Time of concentration", TC)):
        sheets.append(Sheet(name, [h for _, _, h, _, _ in layout], joined(package_path, layout, extra),
                            units=[u for _, _, _, u, _ in layout],
                            formats=[f for *_, f in layout], freeze=(2, 1)))
        if us:
            sheet_to_us(sheets[-1], [f for f, *_ in layout])
    cov = gpkg.read_table(package_path, "coverage_check", with_geometry=False) \
        if "coverage_check" in tabs else []
    sheets.append(Sheet("Coverage findings", [h for _, h, _, _ in COVERAGE],
                        [[r.get(f) for f, *_ in COVERAGE] for r in cov],
                        units=[u for _, _, u, _ in COVERAGE], formats=[f for *_, f in COVERAGE],
                        freeze=(2, 0)))
    if us:
        sheet_to_us(sheets[-1], [f for f, *_ in COVERAGE])
    if register is not None:
        from ..review.register import REGISTER_FIELDS
        cols = [k for k, _ in REGISTER_FIELDS]
        sheets.append(Sheet("Review register", [c.replace("_", " ").capitalize() for c in cols],
                            [[r.get(c) for c in cols] for r in register],
                            formats=["0.0" if c == "chainage_m" else None for c in cols],
                            widths=[10, 9, 16, 10, 10, 44, 60, 50, 10, 40], freeze=(1, 1)))
    if sensitivity:
        from ..review.sensitivity import SENSITIVITY_FIELDS
        cols = [k for k, _ in SENSITIVITY_FIELDS]
        sheets.append(Sheet("Sensitivity", [c.replace("_", " ").capitalize() for c in cols],
                            [[r.get(c) for c in cols] for r in sensitivity],
                            units=["", "", "", "km²", "%", "m", "%", "0/1", "0/1", "0/1", "m", "km²"],
                            formats=[None, None, None, "0.000", "0.0", "0", "0.0", None, None, None, "0",
                                     "0.000"],
                            widths=[11, 16, 34, 11, 10, 11, 10, 10, 10, 10, 10, 11], freeze=(2, 1)))
        if us:
            sheet_to_us(sheets[-1], cols)
    from ..interop.field_dictionary import METADATA_KEYS
    meaning = dict(METADATA_KEYS)
    md = gpkg.read_table(package_path, "qeht_run_metadata")
    rows = []
    for r in md:
        v = r["value"]
        if isinstance(v, str) and len(v) > 32000:          # Excel cell limit
            v = v[:32000] + " ..."
        rows.append([r["key"], v, meaning.get(r["key"], "")])
    sheets.append(Sheet("Run metadata", ["Key", "Value", "Meaning"], rows, widths=[28, 80, 60],
                        freeze=(1, 0)))
    fdict = gpkg.read_table(package_path, "qeht_field_dictionary") \
        if "qeht_field_dictionary" in tabs else []
    cols = ["layer", "field", "type", "unit", "meaning", "method", "downstream_use"]
    sheets.append(Sheet("Field dictionary", [c.replace("_", " ").capitalize() for c in cols],
                        [[r.get(c) for c in cols] for r in fdict],
                        widths=[16, 26, 6, 12, 50, 60, 40], freeze=(1, 2)))
    if us:
        sheets.append(Sheet("Units", ["Item", "Note"], US_NOTE, widths=[14, 120], freeze=(1, 0)))
    return sheets


def write_workbook(package_path, out_path, extra=None, title="", register=None, sensitivity=None,
                   units="si"):
    from .xlsx import write_xlsx
    return write_xlsx(out_path, workbook_sheets(package_path, extra, register, sensitivity, units),
                      title=title)


def layout_json():
    return json.dumps([f for f, *_ in CHARACTERISTICS])
