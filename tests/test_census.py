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
    """AC-4: suma de población expuesta por bandas == total del censo."""
    lst = _lst_verano()
    zones = make_zones()
    rows = make_census()
    zonas = {z: zones.mask(z) for z in ("A", "B", "C", "D")}
    exp = exposure_by_bands(lst, zonas, rows)
    assert sum(exp.values()) == pytest.approx(float(total_poblacion(rows)))
    assert exp["ge32"] >= 0 and exp["ge38"] >= 0 and exp["ge42"] >= 0
    # la zona D (hot) debe aportar poblacion a la banda >=42
    assert exp["ge42"] > 0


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
        exp = exposure_by_bands(lst, zonas, rows)
    assert any("sin máscara" in str(x.message) for x in w)
    # ZZ excluida -> la suma no incluye sus 500 hab; conservación sobre las válidas
    assert sum(exp.values()) == pytest.approx(4500.0)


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
