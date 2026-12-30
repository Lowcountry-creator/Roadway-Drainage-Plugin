# -*- coding: utf-8 -*-
# QEHT - QGIS Engineering Hydrology Toolkit (South Carolina / US customary fork)
# Licensed under the GNU General Public License v2 or later.
"""US customary presentation of QEHT results (fork addition, 1.3.0-sc.1).

The numerical core, the rasters and the design hydrology package (schema
qeht-heas-1) stay in SI: that is what the 845 upstream checks and the
golden package fixture validate. This module converts the *tables* an
engineer reads (characteristics, time of concentration, workbook) at the
output boundary, so no computed value changes, only how it is printed.

Conversion factors
    length      1 ft = 0.3048 m exactly (international foot; NIST SP 811,
                2008 ed., App. B.8). The US survey foot (1200/3937 m) was
                retired by NIST/NGS on 2022-12-31 (Federal Register
                85 FR 62698, 2020-10-05); it is used here only to read
                older State Plane data (see core.conditioning.prepare).
    area        1 acre = 4046.8564224 m2; 1 mi2 = 640 acres
    depth       1 in = 25.4 mm exactly
    mass        1 short ton = 0.90718474 t
    volume      1 yd3 = 0.764554857984 m3
    USLE/RUSLE  K_US = K_SI / 0.1317, R_US = R_SI / 17.02
                (Foster, McCool, Renard & Moldenhauer 1981, "Conversion of
                the universal soil loss equation to SI metric units",
                J. Soil and Water Conservation 36(6):355-359; the same
                factors are in USDA Agriculture Handbook 703, 1997).

No QGIS imports, no GDAL.
"""

import math
import re

FT_PER_M = 1.0 / 0.3048
US_SURVEY_FT_M = 1200.0 / 3937.0
MI_PER_KM = 1.0 / 1.609344
AC_PER_KM2 = 1.0e6 / 4046.8564224
MI2_PER_KM2 = AC_PER_KM2 / 640.0
IN_PER_MM = 1.0 / 25.4
TON_PER_T = 1.0 / 0.90718474
AC_PER_HA = 1.0e4 / 4046.8564224
YD3_PER_M3 = 1.0 / 0.764554857984
K_SI_PER_US = 0.1317
R_SI_PER_US = 17.02

# Coordinates stay in the DEM CRS (metres): converting them would give
# numbers that match no coordinate system.
KEEP = {"outlet_x", "outlet_y", "input_x", "input_y", "x", "y"}

# unit (as written in the field dictionary or a workbook layout)
#   -> (US unit, factor, name suffix to replace, new suffix)
BY_UNIT = {
    "m": ("ft", FT_PER_M, "_m", "_ft"),
    "km": ("mi", MI_PER_KM, "_km", "_mi"),
    "km2": ("ac", AC_PER_KM2, "_km2", "_ac"),
    "km²": ("ac", AC_PER_KM2, "_km2", "_ac"),
    "mm": ("in", IN_PER_MM, "_mm", "_in"),
    "mm/yr": ("in/yr", IN_PER_MM, "_mm", "_in"),
    "cm": ("in", IN_PER_MM * 10.0, "_cm", "_in"),
    "t/ha/yr": ("tons/ac/yr", TON_PER_T / AC_PER_HA, "_tha", "_tons_ac"),
    "t/yr": ("tons/yr", TON_PER_T, "_t_yr", "_tons_yr"),
    "m3/yr": ("yd3/yr", YD3_PER_M3, "_m3_yr", "_yd3_yr"),
    "km/km2": ("mi/mi2", MI_PER_KM / MI2_PER_KM2, None, None),
    "1/km2": ("1/mi2", 1.0 / MI2_PER_KM2, None, None),
    "t.ha.h/(ha.MJ.mm)": ("ton.ac.h/(100 ac.ft-tonf.in)", 1.0 / K_SI_PER_US, None, "_us"),
    "t ha h/(ha MJ mm)": ("ton.ac.h/(100 ac.ft-tonf.in)", 1.0 / K_SI_PER_US, None, "_us"),
    "MJ mm/(ha h yr)": ("100 ft-tonf.in/(ac.h.yr)", 1.0 / R_SI_PER_US, None, "_us"),
}
# Fields the package does not describe (joined from outside it): unit by suffix.
_SUFFIX_UNITS = (("_km2", "km2"), ("_km", "km"), ("_mm", "mm"), ("_m", "m"))
_BED = re.compile(r"_(\d+p\d+)_m$")          # widths at bed + 0.5 / 1 / 2 m


def _dictionary_units():
    from .interop.field_dictionary import dictionary_rows
    out = {}
    for r in dictionary_rows():
        out.setdefault(r[1], r[3])
    return out


def unit_of(field, units=None):
    """SI unit of a field: from the field dictionary, else from its suffix."""
    units = _dictionary_units() if units is None else units
    if field in units:
        return units[field]
    for suffix, unit in _SUFFIX_UNITS:
        if field.endswith(suffix):
            return unit
    return "-"


def us_name(field, unit):
    """Name of the converted column, with the US unit in it."""
    spec = BY_UNIT.get(unit)
    if spec is None or field in KEEP:
        return field
    _, _, old, new = spec
    m = _BED.search(field)
    if m and unit == "m":                    # fp_w_1p0_m -> fp_w_1p0m_ft (level stays metric)
        return field[:m.start()] + f"_{m.group(1)}m_ft"
    if old and field.endswith(old):
        return field[:-len(old)] + new
    if old and (old + "_") in field:
        return field.replace(old + "_", new + "_", 1)
    return field + (new or "")


def convert(value, unit, field=""):
    """Value in the US unit; text, None and non-finite values pass through."""
    spec = BY_UNIT.get(unit)
    if spec is None or field in KEEP or isinstance(value, bool):
        return value
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return value
    return value * spec[1]


def station(chainage_m):
    """Chainage in metres -> US stationing text in 100-ft stations (12+34.56)."""
    if not isinstance(chainage_m, (int, float)) or not math.isfinite(chainage_m):
        return None
    ft = round(chainage_m * FT_PER_M, 2)
    sign = "-" if ft < 0 else ""
    ft = abs(ft)
    return f"{sign}{int(ft // 100)}+{ft % 100:05.2f}"


def to_us(columns, rows, units=None):
    """(columns, row dicts) in SI -> (columns, row dicts) in US customary units.

    Every column is kept, in the same order. Added: `station` after the
    chainage and `area_mi2` after the area in acres (USGS regression
    equations take square miles). Columns with no length, area, depth or
    mass in them are copied unchanged.
    """
    units = _dictionary_units() if units is None else units
    plan = []                                 # (new name, source field, function)
    for c in columns:
        u = unit_of(c, units)
        plan.append((us_name(c, u), c, lambda v, u=u, c=c: convert(v, u, c)))
        if c == "chainage_m":
            plan.append(("station", c, station))
        if c == "area_km2":
            plan.append(("area_mi2", c, lambda v: convert(v, "km2") / 640.0
                         if isinstance(v, (int, float)) and math.isfinite(v) else v))
    return [n for n, _, _ in plan], [{n: f(r.get(src)) for n, src, f in plan} for r in rows]


def units_row(columns_si, units=None):
    """US unit label of every column that to_us() writes, in the same order."""
    units = _dictionary_units() if units is None else units
    out = []
    for c in columns_si:
        u = unit_of(c, units)
        out.append(u if c in KEEP else BY_UNIT.get(u, (u,))[0])
        if c == "chainage_m":
            out.append("sta")
        if c == "area_km2":
            out.append("mi2")
    return out
