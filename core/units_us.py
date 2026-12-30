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


# ---------------------------------------------------------------------------
# Display units (fork 1.3.0-sc.2): one switch for everything a person types or
# reads. "us" is the default. "si" reproduces upstream QEHT exactly and is what
# the upstream test suites run in. Set it with the environment variable
# QEHT_UNITS=si before QGIS starts, or with set_mode() in a script. The core
# always computes in metres; the switch only changes labels, dialog values and
# printed text.
# ---------------------------------------------------------------------------
import os as _os

_MODE = None
FT3_PER_M3 = FT_PER_M ** 3
FT2_PER_M2 = FT_PER_M ** 2
LB_FT3_PER_KG_M3 = 0.45359237 ** -1 / FT3_PER_M3      # 1 lb = 0.45359237 kg exactly


def mode():
    """'us' or 'si'."""
    global _MODE
    if _MODE is None:
        m = (_os.environ.get("QEHT_UNITS") or "us").strip().lower()
        _MODE = m if m in ("us", "si") else "us"
    return _MODE


def set_mode(m):
    global _MODE
    if m not in ("us", "si"):
        raise ValueError("units mode must be 'us' or 'si'")
    _MODE = m
    return m


def is_us():
    return mode() == "us"


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _nice(v):
    """A converted value at a readable precision (about three significant figures)."""
    a = abs(v)
    if a >= 100:
        return f"{v:,.0f}"
    if a >= 10:
        return f"{v:.1f}"
    if a >= 1:
        return f"{v:.2f}"
    return f"{v:.3g}"


def tlen(m, spec=".0f", si="m"):
    """Length text. SI: the upstream text ('37 m'); US: feet at the same format."""
    if not _num(m):
        return "–"
    return f"{m * FT_PER_M:{spec}} ft" if is_us() else f"{m:{spec}} {si}"


def tlen_long(m):
    """A long distance: miles above 1,000 ft in US mode, km above 1,000 m in SI."""
    if not _num(m):
        return "–"
    if is_us():
        ft = m * FT_PER_M
        return f"{ft / 5280.0:.2f} mi" if ft >= 5280.0 else f"{ft:,.0f} ft"
    return f"{m / 1000:g} km" if m >= 1000 else f"{m:g} m"


def tarea(km2, spec=".3g", si="km²"):
    """Area text. SI: upstream ('1.23 km²'); US: acres, with square miles
    added from one square mile up."""
    if not _num(km2):
        return "–"
    if not is_us():
        return f"{km2:{spec}} {si}"
    ac = km2 * AC_PER_KM2
    return f"{_nice(ac)} ac" + (f" ({ac / 640.0:.2f} mi²)" if ac >= 640.0 else "")


def tarea_m2(m2, spec=",.0f", si="m²"):
    if not _num(m2):
        return "–"
    return f"{m2 * FT2_PER_M2:{spec}} ft²" if is_us() else f"{m2:{spec}} {si}"


def tvol(m3, spec=",.0f", si="m³"):
    if not _num(m3):
        return "–"
    return f"{m3 * FT3_PER_M3:{spec}} ft³" if is_us() else f"{m3:{spec}} {si}"


def tdepth(mm, spec=".0f"):
    if not _num(mm):
        return "–"
    return f"{mm * IN_PER_MM:.2f} in" if is_us() else f"{mm:{spec}} mm"


def disp(value, unit, field=""):
    """Value in the display unit of the current mode (unchanged in SI)."""
    return convert(value, unit, field) if is_us() else value


def disp_unit(unit, field=""):
    """Label of the display unit ('km2' -> 'ac' in US mode)."""
    if not is_us() or field in KEEP:
        return unit
    return BY_UNIT.get("km2" if unit == "km²" else unit, (unit,))[0]


def disp_field(field, units=None):
    """Column heading for a package field in the current mode (area_km2 -> area_ac)."""
    if not is_us():
        return field
    return us_name(field, unit_of(field, units))


def disp_value(field, value, units=None):
    """A package field's value in the current mode."""
    if not is_us():
        return value
    return convert(value, unit_of(field, units), field)


def chain(m, spec=",.1f"):
    """Chainage text: 100-ft stationing in US mode, metres in SI."""
    if not _num(m):
        return "–"
    return station(m) if is_us() else f"{m:{spec}}"


# -- dialog inputs ----------------------------------------------------------
# (token in the upstream label, US label text, SI value = typed value x factor)
_PARAM_RULES = (
    ("(m/m)", "(ft/ft)", 1.0),
    ("(kg/m3)", "(lb/ft3)", 1.0 / LB_FT3_PER_KG_M3),
    ("(km2", "(acres", 1.0 / AC_PER_KM2),
    ("(mm", "(in", 25.4),
    ("(cm)", "(in)", 2.54),
    ("(m)", "(ft)", 0.3048),
    ("(m;", "(ft;", 0.3048),
    ("(m ", "(ft ", 0.3048),
)
_PARAM_TEXT = (
    ("about 1 for OSM, 10 for HydroRIVERS", "about 250 for NHD or OSM, 2,500 for HydroRIVERS"),
    ("validity ~100 m slope length", "validity ~330 ft slope length"),
    ("blank = native, converted to metres", "blank = native; the prepared DEM is stored in metres"),
    ("0 = stream threshold", "0 = stream threshold"),
    ("chainage", "station"), ("Chainage", "Station"),
)
# name -> (US label, factor): inputs whose upstream label carries no unit
_PARAM_NAMED = {
    "K_VALUE": ("K erodibility, US units (ton.ac.h per 100 ac.ft-tonf.in), single value (used when "
                "no raster)", K_SI_PER_US),
    "R_VALUE": ("R erosivity, US units (100 ft-tonf.in per ac.h.yr), single value (used when no "
                "raster)", R_SI_PER_US),
}
# US-mode defaults that are not a plain conversion of the upstream default
US_DEFAULTS = {
    "STREAM_KM2": 25.0,        # acres: cross-drain scale on lidar (judgement, see docs/SC_REVIEW.md)
    "SHEET_CAP": 100.0,        # ft: sheet-flow limit of NEH 630 Ch. 15 (2010)
}


def us_param(name, description):
    """-> (US label, factor to SI) for a numeric dialog input, or (None, None)
    when the input has no unit to convert."""
    if name in _PARAM_NAMED:
        return _PARAM_NAMED[name]
    for token, new, factor in _PARAM_RULES:
        if token in description:
            text = description.replace(token, new)
            for a, b in _PARAM_TEXT:
                text = text.replace(a, b)
            return text, factor
    return None, None


_LABEL_TEXT = (
    ("chainage", "stationing"), ("Chainage", "Stationing"),
    ("FABDEM 30 m, bilinear to UTM 37S", "SCDNR lidar 5 ft, bilinear to UTM 17N"),
    ("e.g. 'ALOS 30 m'", "e.g. 'SCDNR lidar 5 ft'"),
    ("(raw, projected, metres)", "(raw, projected, metres; use Prepare DEM for a DEM in feet)"),
)


def us_label(description):
    """The label of an input that has no number to convert, in US wording."""
    for a, b in _LABEL_TEXT:
        description = description.replace(a, b)
    return description


def round3(v):
    """Three significant figures, for converted dialog defaults."""
    if not _num(v) or v == 0:
        return v
    return round(v, 2 - int(math.floor(math.log10(abs(v)))))


def scale_bar(target_m):
    """Length (in metres on the map) and label of a scale bar no longer than
    target_m: a round number of feet or miles in US mode, of m or km in SI."""
    def nice(t):
        mag = 10 ** math.floor(math.log10(t))
        return max(m * mag for m in (1, 2, 5) if m * mag <= t)
    if not is_us():
        bar = nice(target_m)
        return bar, (f"{bar / 1000:g} km" if bar >= 1000 else f"{bar:g} m")
    ft = target_m * FT_PER_M
    if ft >= 5280.0:
        mi = nice(ft / 5280.0)
        return mi * 5280.0 / FT_PER_M, f"{mi:g} mi"
    bar = nice(ft)
    return bar / FT_PER_M, f"{bar:,.0f} ft"


_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def convert_numbers(text, unit):
    """Convert every number in a metadata string ('10 x 10', '0-20') from the SI
    unit to its US unit; unchanged in SI mode or when the unit has no US form."""
    spec = BY_UNIT.get(unit)
    if not is_us() or spec is None or text in (None, ""):
        return text
    return _NUMBER.sub(lambda m: _nice(float(m.group()) * spec[1]).replace(",", ""), str(text))


CHAINAGE_FIELDS = ("chainage_m", "chainage_to_m", "chainage_from_m")


# -- free text (log lines) ---------------------------------------------------
# us_text is a text filter (a pattern search over a finished sentence), used
# only for Processing log lines, where the wording comes from many tools. Every
# report, sheet, table and KMZ value is converted from the number instead.

_TXT_UNITS = {"km2": ("ac", AC_PER_KM2), "km²": ("ac", AC_PER_KM2),
              "km": ("mi", MI_PER_KM), "mm": ("in", IN_PER_MM),
              "m3": ("ft³", FT_PER_M ** 3), "m³": ("ft³", FT_PER_M ** 3),
              "m2": ("ft²", FT_PER_M ** 2), "m²": ("ft²", FT_PER_M ** 2),
              "m": ("ft", FT_PER_M)}
_TXT_NUM = r"-?\d[\d,]*(?:\.\d+)?"
_TXT = re.compile(r"(?<![\w.+])((?:" + _TXT_NUM + r"\s(?:x|/|-|to)\s)*)(" + _TXT_NUM
                  + r")(\s?)(km2|km²|km|mm|m3|m³|m2|m²|m)(?![\w/²³])")
_TXT_ONE = re.compile(_TXT_NUM)
_TXT_CH = re.compile(r"\bch (" + _TXT_NUM + r")(?:\sm\b)?")


def us_text(text):
    """A log line with its metric quantities ('12.5 m', '0.4 km2', '5 x 5 m')
    rewritten in US customary units. Unchanged in SI mode."""
    if not is_us() or not isinstance(text, str):
        return text

    def one(m, factor):
        return _nice(float(m.group(0).replace(",", "")) * factor)

    def repl(m):
        unit, factor = _TXT_UNITS[m.group(4)]
        lead = _TXT_ONE.sub(lambda n: one(n, factor), m.group(1))
        return lead + one(_TXT_ONE.match(m.group(2)), factor) + (m.group(3) or " ") + unit
    text = _TXT_CH.sub(lambda m: "Sta " + station(float(m.group(1).replace(",", ""))), text)
    return _TXT.sub(repl, text)
