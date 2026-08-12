"""Tests Bloque 3 — HVI: AC-3 (ranking), AC-8 (Overpass caído), slow real."""
from __future__ import annotations

import pytest

from heatrisk.fixtures import make_census, make_tile, make_zones
from heatrisk.hvi import hvi_by_zone, ranking
from heatrisk.lst import compute_lst
from heatrisk.osm import tree_density


@pytest.fixture()
def zonas_work():
    b10, b4, b5 = make_tile()
    lst = compute_lst(b10, b4, b5)
    zones = {z: make_zones().mask(z) for z in ("A", "B", "C", "D")}
    return lst, zones, make_census()


def test_ac3_ranking_conocido_fixture(zonas_work):
    """AC-3: D (centro urbano + mayores) top; A (vegetación + pocos mayores) bottom."""
    lst, zones, rows = zonas_work
    out = hvi_by_zone(lst, zones, rows)
    rank = ranking(out)
    assert rank[0][0] == "D"
    assert rank[-1][0] == "A"
    assert out["D"]["hvi"] > out["A"]["hvi"]
    # rango 0-100
    assert all(0.0 <= v["hvi"] <= 100.0 for v in out.values())


def test_ac3_con_arbolado(zonas_work):
    """Con arbolado disponible, el HVI de A (vegetación) mejora (1-A baja)."""
    lst, zones, rows = zonas_work
    dens: dict[str, float | None] = {"A": 500.0, "B": 50.0, "C": 50.0, "D": 10.0}  # A muy arbolada
    out = hvi_by_zone(lst, zones, rows, tree_density_by_zone=dens)
    assert out["A"]["arbolado_disponible"] is True
    assert out["A"]["A"] == pytest.approx(1.0)  # normalizada al max (cap p95)
    assert out["D"]["A"] == pytest.approx(0.0)
    # A con arbolado alto -> (1-A) ~ 0 -> HVI menor que sin arbolado
    out_sin = hvi_by_zone(lst, zones, rows)
    assert out["A"]["hvi"] < out_sin["A"]["hvi"]


def test_ac8_overpass_caido(zonas_work):
    """AC-8: arbolado no disponible -> HVI con E+V renorm + flag, no crash."""
    lst, zones, rows = zonas_work
    # tree_density() devuelve None ante 503/timeout (KI-4); aqui se simula
    # el resultado, no la red
    dens: dict[str, float | None] = {z: None for z in zones}
    out = hvi_by_zone(lst, zones, rows, tree_density_by_zone=dens)
    assert all(not v["arbolado_disponible"] for v in out.values())
    assert all(v["A"] is None for v in out.values())
    assert all(0.0 <= v["hvi"] <= 100.0 for v in out.values())
    rank = ranking(out)
    assert rank[0][0] == "D" and rank[-1][0] == "A"


def test_hvi_pesos_invalidos(zonas_work):
    lst, zones, rows = zonas_work
    with pytest.raises(ValueError):
        hvi_by_zone(lst, zones, rows, weights=(1.0, 1.0, 1.0))


@pytest.mark.slow
def test_osm_overpass_real():
    """KI-4: Overpass real responde (HTTP 200 verificado en spike)."""
    d = tree_density((36.72, -4.47, 36.73, -4.46))  # caja pequeña Málaga
    if d is None:
        pytest.skip("Overpass no disponible en este entorno (red/rate-limit)")
    assert d >= 0.0
