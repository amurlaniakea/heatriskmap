# SPDX-FileCopyrightText: 2026 Pedro Sordo Martínez <amurlaniakea@gmail.com>
#
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Copyright (C) 2026 Pedro Sordo Martínez
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public
# License along with this program. If not, see
# <https://www.gnu.org/licenses/>.

"""Tests Bloque 2 — núcleo: AC-1 (rango LST), AC-5 (GeoTIFF), AC-7 (wrapper)."""
from __future__ import annotations

import pathlib

import numpy as np

import heatrisk
from heatrisk.fixtures import make_tile
from heatrisk.lst import compute_lst
from heatrisk.raster import (
    default_transform,
    read_geotiff,
    write_geotiff,
)
from heatrisk.uhi import hotspots_mask, top_hotspots, uhi_delta


def test_ac1_lst_rango_fisico_verano():
    """AC-1: LST del fixture verano (DN 30000-42000, KI-3) en 20-60 °C."""
    b10, b4, b5 = make_tile()
    lst = compute_lst(b10, b4, b5)
    assert lst.shape == (20, 20)
    assert np.nanmin(lst) > 20.0
    assert np.nanmax(lst) < 60.0
    assert 30.0 < np.nanmean(lst) < 55.0


def test_ac5_geotiff_roundtrip(tmp_path):
    """AC-5: GeoTIFF escribible y legible, EPSG:4326, read-back coincide."""
    b10, b4, b5 = make_tile()
    lst = compute_lst(b10, b4, b5)
    out = tmp_path / "lst.tif"
    write_geotiff(lst, str(out))
    arr, transform, crs = read_geotiff(str(out))
    assert str(crs) == "EPSG:4326"
    assert arr.shape == lst.shape
    np.testing.assert_allclose(arr, lst, rtol=1e-5)


def test_ac5_default_transform():
    t = default_transform((20, 20))
    assert abs(t.c - (-4.5)) < 1e-9
    assert abs(t.f - 36.8) < 1e-9


def test_ac7_pylandtemp_solo_en_lst():
    """AC-7: pylandtemp solo se importa en heatrisk/lst.py."""
    pkg = pathlib.Path(heatrisk.__file__).parent
    violadores = [
        p.name
        for p in pkg.glob("*.py")
        if "pylandtemp" in p.read_text(encoding="utf-8") and p.name != "lst.py"
    ]
    assert violadores == []


def test_ac2_hotspot_detectable():
    """AC-2: la hot-zone del fixture produce delta UHI > +5 °C."""
    b10, b4, b5 = make_tile()
    lst = compute_lst(b10, b4, b5)
    delta = uhi_delta(lst)
    assert delta.max() > 5.0
    mask = hotspots_mask(lst)
    assert mask.any()
    # el maximo hotspot esta dentro de la hot-zone central
    hot_zone = set()
    for r in range(6, 14):
        for c in range(6, 14):
            hot_zone.add((r, c))
    top = top_hotspots(lst, n=1)
    assert top[0][:2] in hot_zone


def test_uhi_top_hotspots_orden():
    b10, b4, b5 = make_tile()
    lst = compute_lst(b10, b4, b5)
    top = top_hotspots(lst, n=3)
    deltas = [t[2] for t in top]
    assert deltas == sorted(deltas, reverse=True)
