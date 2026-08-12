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

"""Tests Bloque 1 — censo: AC-4 (conservación) y AC-9 (datos incompletos)."""
from __future__ import annotations

import warnings

import numpy as np
import pytest

from heatrisk.census import (
    Census,
    exposure_by_bands,
    load_census,
    total_poblacion,
)
from heatrisk.fixtures import (
    census_csv_text,
    make_census,
    make_tile,
    make_zones,
)


def _lst_verano() -> np.ndarray:
    """LST sintético en °C: 32-45 con hot-zone central >=42 (ancla AC-4)."""
    lst = np.full((20, 20), 35.0, dtype=np.float32)
    lst[:6, 6:14] = 33.0  # zona A mas fria (vegetacion)
    lst[4:16, 4:16] = 43.0  # zona D caliente (>=42)
    lst[4:16, 4:16][lst[4:16, 4:16] == 35.0] = 43.0
    return lst


def test_ac4_conservacion_poblacion():
    """AC-4: bandas acumulativas con techo por zona y monotonicidad (no circular)."""
    lst = _lst_verano()
    zones = make_zones()
    rows = make_census()
    zonas = {z: zones.mask(z) for z in ("A", "B", "C", "D")}
    exp, por_zona = exposure_by_bands(lst, zonas, rows)
    # monotonicidad global: ge42 <= ge38 <= ge32
    assert exp["ge42"] <= exp["ge38"] <= exp["ge32"]
    # la zona D (hot) aporta a la banda >=42
    assert exp["ge42"] > 0
    assert por_zona["D"]["ge42"] > 0
    # techo por zona: 0 <= exp42 <= exp38 <= exp32 <= poblacion_zona
    poblacion = {r.zona_id: r.poblacion for r in rows}
    for zid, frac in por_zona.items():
        assert 0.0 <= frac["ge42"] <= frac["ge38"] <= frac["ge32"] <= poblacion[zid]
    # coherencia: proporciones = media de píxeles en la banda
    for zid, mask in zonas.items():
        pix = lst[mask]
        assert por_zona[zid]["ge32"] == pytest.approx(
            float(np.mean(pix >= 32.0)) * poblacion[zid]
        )


def test_ac9_csv_con_fila_invalida(tmp_path):
    """AC-9: fila con población negativa se excluye con warning, no crash."""
    rows = make_census()
    texto = census_csv_text(rows)
    texto = texto.replace("D,1200,0.35,1", "D,-5,0.35,1")  # fila inválida
    p = tmp_path / "censo_malo.csv"
    p.write_text(texto)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        cargadas = load_census(str(p))
    assert len(cargadas) == 3  # D excluida
    assert any("fila 5" in str(x.message) for x in w)
    assert total_poblacion(cargadas) == 1000 + 1500 + 800


def test_ac9_zona_sin_mascara(tmp_path):
    """AC-9: zona del censo sin máscara espacial -> warning, no crash."""
    rows = make_census() + [Census("ZZ", 500, 0.1, False)]
    lst = _lst_verano()
    zonas = {z: make_zones().mask(z) for z in ("A", "B", "C", "D")}
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        exp, por_zona = exposure_by_bands(lst, zonas, rows)
    assert any("sin máscara" in str(x.message) for x in w)
    assert "ZZ" not in por_zona
    # ZZ excluida: el techo global sin ZZ es 4500 (toda la población válida)
    assert exp["ge32"] <= 4500.0
    assert total_poblacion([r for r in rows if r.zona_id != "ZZ"]) == 4500


def test_censo_csv_roundtrip(tmp_path):
    p = tmp_path / "censo.csv"
    p.write_text(census_csv_text())
    rows = load_census(str(p))
    assert [r.zona_id for r in rows] == ["A", "B", "C", "D"]
    assert total_poblacion(rows) == 4500


def test_tile_fixture_realista():
    """KI-3: el fixture usa DN de verano realistas (30000-42000)."""
    b10, b4, b5 = make_tile()
    assert b10.min() >= 30000 and b10.max() <= 42000
    assert b10.shape == (20, 20)
    # hot-zone central mas calida que la media
    hot = b10[6:14, 6:14]
    resto = np.concatenate([b10[:6, :6].ravel(), b10[14:, 14:].ravel()])
    assert hot.mean() > resto.mean()
