# -*- coding: utf-8 -*-
"""The upstream suites assert SI text and SI dialog values, so the tests run in
SI display units unless a test switches (tests/test_us_units.py, tests/qgis_us.py).
The plugin itself defaults to US customary units (core/units_us.py)."""
import os

os.environ.setdefault("QEHT_UNITS", "si")
