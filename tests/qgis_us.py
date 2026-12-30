# -*- coding: utf-8 -*-
"""US customary display mode, end to end through QGIS Processing (fork 1.3.0-sc.2).

The one-click pipeline runs twice on the synthetic site of qgis_e2e: once in SI
mode with SI inputs and once in US mode with the same inputs typed in US units
(acres, feet, inches). The two packages must hold the same SI numbers, and the
things a person reads from the US run (HTML report, crossing sheets, review
register, KMZ, workbook) must carry no metric quantity.

    QT_QPA_PLATFORM=offscreen python3.12 -m qeht.tests.qgis_us
"""

import glob
import html
import math
import os
import re
import sys
import tempfile
import zipfile

from . import qgis_e2e as E

FAILURES = []

# a number followed by a metric unit, or a metric unit in a column heading
METRIC = re.compile(r"(?<![\w.])\d[\d,.]*\s?(?:km²|km2|km|mm|m²|m³|m|ha)(?![\w/²³])"
                    r"|\((?:m|km|km²|km2|mm|m/m|mm/yr|t/ha/yr|m³/yr|km/km²)[);,]"
                    r"|\b[Cc]hainage\b|\b[Kk]ilometre")
AC_PER_KM2 = 1.0e6 / 4046.8564224
FT_PER_M = 1.0 / 0.3048


def check(name, condition, detail=""):
    print(f"  [{'PASS' if condition else 'FAIL'}] {name}" + (f"   {detail}" if detail else ""))
    if not condition:
        FAILURES.append(name)


def visible_text(markup):
    """Text a reader sees: no scripts, styles, tags or embedded data."""
    t = re.sub(r"(?s)<(script|style|svg:metadata)\b.*?</\1>", " ", markup)
    t = re.sub(r"(?s)<!--.*?-->", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return html.unescape(t)


def leaks(text, allow=()):
    found = []
    for m in METRIC.finditer(text):
        ctx = text[max(0, m.start() - 40):m.end() + 25].replace("\n", " ")
        if not any(a in ctx for a in allow):
            found.append(ctx.strip())
    return found


def main():
    from qgis.core import QgsApplication
    app = QgsApplication([], False)
    app.initQgis()
    sys.path.append("/usr/share/qgis/python/plugins")
    import processing
    from processing.core.Processing import Processing
    Processing.initialize()
    from ..processing_provider.provider import QehtProvider
    provider = QehtProvider()          # keep a reference: the registry does not own it
    QgsApplication.processingRegistry().addProvider(provider)
    from ..core import units_us as U
    from ..core.interop import gpkg

    tmp = tempfile.mkdtemp(prefix="qeht_us_")
    paths, _, _ = E.build(tmp)
    km2 = 400.0 * E.CS * E.CS / 1e6          # stream threshold (km2)
    start_m, p2_mm = 304.8, 114.3            # 1,000 ft and 4.5 in
    common = {"DEM": paths["dem"], "ROAD": paths["road"], "MAPPED": paths["mapped"],
              "MAPPED_NAME_FIELD": "name", "EXPORTS": True, "QUICKLOOKS": False,
              "SENSITIVITY": True, "COVERAGE": True, "LOAD": False, "PACKAGE": True, "RUN_NAME": "units check"}

    def run(mode, extra, folder):
        U.set_mode(mode)
        alg = QgsApplication.processingRegistry().algorithmById("qeht:hydrologypipeline").create()
        labels = {d.name(): d.description() for d in alg.parameterDefinitions()
                  if not d.flags() & d.FlagHidden}
        defaults = {d.name(): d.defaultValue() for d in alg.parameterDefinitions()}
        out = os.path.join(tmp, folder)
        processing.run("qeht:hydrologypipeline", dict(common, OUTPUT=out, **extra))
        return out, labels, defaults

    print("Dialog labels and defaults")
    si_dir, si_lab, si_def = run("si", {"STREAM_KM2": km2, "MAPPED_KM2": km2, "START": start_m,
                                        "TC_P2": p2_mm}, "run_si")
    us_dir, us_lab, us_def = run("us", {"STREAM_KM2": km2 * AC_PER_KM2, "MAPPED_KM2": km2 * AC_PER_KM2,
                                        "START": start_m * FT_PER_M, "TC_P2": p2_mm / 25.4}, "run_us")
    check("SI mode keeps the upstream labels", si_lab["STREAM_KM2"] == "Stream threshold (km2)"
          and si_lab["START"] == "Start chainage (m)" and si_def["STREAM_KM2"] == 1.0)
    check("US mode: stream threshold in acres, default 25 ac", "(acres" in us_lab["STREAM_KM2"]
          and us_def["STREAM_KM2"] == 25.0, f"{us_lab['STREAM_KM2']} = {us_def['STREAM_KM2']}")
    check("US mode: start station in feet, P2 in inches", "(ft)" in us_lab["START"]
          and "(in" in us_lab["TC_P2"], f"{us_lab['START']} | {us_lab['TC_P2'][:60]}")
    bad = [f"{k}: {v}" for k, v in us_lab.items() if leaks(v, allow=("to metres", "metric"))]
    check("US mode: no metric unit left in a pipeline input label", not bad, " | ".join(bad)[:400])

    print("\nSame SI numbers in both packages")
    pk = {}
    for tag, d in (("si", si_dir), ("us", us_dir)):
        pk[tag] = os.path.join(d, "package", "design_hydrology.gpkg")
    rows = {t: gpkg.read_table(pk[t], "crossings", with_geometry=False) for t in pk}
    cat = {t: gpkg.read_table(pk[t], "catchments", with_geometry=False) for t in pk}
    check("same number of crossings", len(rows["si"]) == len(rows["us"]) and rows["si"],
          f"{len(rows['si'])} vs {len(rows['us'])}")

    def same(a, b, keys):
        out = []
        for ra, rb in zip(a, b):
            for k in keys:
                va, vb = ra.get(k), rb.get(k)
                if isinstance(va, float) and isinstance(vb, float):
                    if not math.isclose(va, vb, rel_tol=1e-6, abs_tol=1e-6):
                        out.append(f"{k}: {va} vs {vb}")
                elif va != vb:
                    out.append(f"{k}: {va} vs {vb}")
        return out
    d1 = same(rows["si"], rows["us"], ("outlet_x", "outlet_y", "chainage_m", "acc_at_outlet_km2",
                                       "tc_kirpich_min", "tc_tr55_min", "xs_bankfull_w_m"))
    check("crossings: position, chainage, area, Tc and section agree", not d1, "; ".join(d1)[:300])
    d2 = same(cat["si"], cat["us"], ("area_km2", "perimeter_km", "elev_mean_m"))
    check("catchments: area, perimeter and elevation agree", not d2, "; ".join(d2)[:300])
    ch0 = min(r["chainage_m"] for r in rows["us"] if r.get("chainage_m") is not None)
    check("start station typed as 1,000 ft is stored as 304.8 m or more", ch0 >= start_m - 1e-6, f"{ch0:.3f} m")

    print("\nRe-run from settings across unit modes")
    import json
    with open(os.path.join(us_dir, "settings.json"), encoding="utf-8") as fh:
        st = json.load(fh)
    check("settings.json records the units and the typed (US) numbers",
          st.get("units") == "us" and math.isclose(st["parameters"]["TC_P2"], 4.5))
    U.set_mode("si")
    re_dir = os.path.join(tmp, "rerun_si")
    processing.run("qeht:hydrologypipeline", {"SETTINGS": os.path.join(us_dir, "settings.json"),
                                              "OUTPUT": re_dir})
    again = gpkg.read_table(os.path.join(re_dir, "package", "design_hydrology.gpkg"), "crossings",
                            with_geometry=False)
    d3 = same(rows["us"], again, ("chainage_m", "acc_at_outlet_km2", "tc_kirpich_min", "tc_tr55_min"))
    check("US settings re-run in SI mode gives the same package", len(again) == len(rows["us"]) and not d3,
          "; ".join(d3)[:300])
    U.set_mode("us")

    print("\nNothing metric in what a person reads (US run)")
    pages = [p for p in glob.glob(os.path.join(us_dir, "**", "*.html"), recursive=True)]
    check("the US run wrote HTML pages", len(pages) >= 1, f"{len(pages)} page(s)")
    for p in sorted(pages):
        with open(p, encoding="utf-8") as fh:
            found = leaks(visible_text(fh.read()), allow=("EPSG", "QEHT_UNITS", "stored in metres",
                                                          "computes in metres"))
        check(f"{os.path.relpath(p, us_dir)}", not found, f"{len(found)}: " + " | ".join(found[:6])[:600])
    for p in sorted(glob.glob(os.path.join(us_dir, "**", "*.kmz"), recursive=True)):
        kml = zipfile.ZipFile(p).read("doc.kml").decode()
        # ExtendedData keeps the package's SI field names for software; a person reads the balloons
        kml = re.sub(r"(?s)<ExtendedData>.*?</ExtendedData>", " ", kml)
        kml = re.sub(r"(?s)<coordinates>.*?</coordinates>", " ", kml)
        found = leaks(visible_text(html.unescape(kml)), allow=("EPSG",))
        check(f"{os.path.relpath(p, us_dir)}", not found, f"{len(found)}: " + " | ".join(found[:6])[:600])
        check("KMZ has 1,000-ft station posts, no kilometre posts",
              "1,000-ft stations" in kml and "Kilometre" not in kml)
    us_csv = glob.glob(os.path.join(us_dir, "**", "*_us.csv"), recursive=True)
    check("US tables written", len(us_csv) >= 2, ", ".join(os.path.basename(c) for c in us_csv))
    for c in sorted(us_csv):
        with open(c, encoding="utf-8") as fh:
            head = fh.readline().strip().split(",")
        bad = [h for h in head if re.search(r"_(m|km|km2|mm)$", h) and h not in U.KEEP]
        check(f"{os.path.basename(c)}: no metric column", not bad, ", ".join(bad))

    print("\nLog lines")
    check("text filter converts lengths, areas, lists and chainage",
          U.us_text("cells of 5 x 5 m, A=0.5 km2, moved 3.2 m, ch 304.8")
          == "cells of 16.4 x 16.4 ft, A=124 ac, moved 10.5 ft, Sta 10+00.00",
          U.us_text("cells of 5 x 5 m, A=0.5 km2, moved 3.2 m, ch 304.8"))
    check("text filter leaves rates and exponents alone",
          U.us_text("m = 0.4, 3 m/m, 60 min") == "m = 0.4, 3 m/m, 60 min")
    U.set_mode("si")
    check("text filter is off in SI mode", U.us_text("moved 3.2 m") == "moved 3.2 m")

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILURE(S): " + "; ".join(FAILURES))
        return 1
    print("ALL US-UNITS CHECKS PASSED")
    return 0


if __name__ == "__main__":
    _rc = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(_rc)
