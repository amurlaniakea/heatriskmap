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

"""Tests Bloque 4 — CLI: AC-6 (subcomandos + flujo end-to-end sobre fixture)."""
from __future__ import annotations

import json
import pathlib

import numpy as np
from typer.testing import CliRunner

from heatrisk.cli import app
from heatrisk.fixtures import make_census, make_tile, make_zones
from heatrisk.raster import write_geotiff

runner = CliRunner()


def _preparar_workdir(tmp_path: pathlib.Path) -> tuple[pathlib.Path, np.ndarray]:
    """Escribe bandas GeoTIFF, raster de zonas (1-4) y censo con ids ALINEADOS."""
    b10, b4, b5 = make_tile()
    zones = make_zones()
    for tag, arr in (("b10", b10), ("b4", b4), ("b5", b5)):
        write_geotiff(arr, str(tmp_path / f"{tag}.tif"))
    # raster de zonificacion: 1=A 2=B 3=C 4=D (disjuntas); fondo 0 sin zona
    zarr = np.zeros((20, 20), dtype=np.int16)
    for i, name in enumerate(("A", "B", "C", "D"), start=1):
        zarr[zones.mask(name)] = i
    write_geotiff(zarr.astype(np.float32), str(tmp_path / "zonas.tif"))
    # censo con los MISMOS ids que el raster (1..4) — alineación CLI (KI-5)
    base = make_census()
    por_letra = {r.zona_id: r for r in base}
    lineas = ["zona_id,poblacion,mayores65_pct,zona_vulnerable"]
    for i, letra in enumerate(("A", "B", "C", "D"), start=1):
        r = por_letra[letra]
        lineas.append(f"{i},{r.poblacion},{r.mayores65_pct},{int(r.zona_vulnerable)}")
    (tmp_path / "censo.csv").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return tmp_path, zarr


def test_ac6_cli_ingest_lst_uhi(tmp_path):
    """AC-6: ingest -> lst -> uhi responden con exit 0 y producen salidas."""
    tmp_path, _ = _preparar_workdir(tmp_path)
    workdir = tmp_path / "trabajo"

    r = runner.invoke(app, ["ingest", "--workdir", str(workdir), "--b10", str(tmp_path / "b10.tif"),
                            "--b4", str(tmp_path / "b4.tif"), "--b5", str(tmp_path / "b5.tif"),
                            "--census", str(tmp_path / "censo.csv")])
    assert r.exit_code == 0, r.output
    assert "censo" in r.output

    r = runner.invoke(app, ["lst", "--workdir", str(workdir)])
    assert r.exit_code == 0, r.output
    assert "°C" in r.output
    assert (workdir / "lst_c.tif").exists()

    r = runner.invoke(app, ["uhi", "--workdir", str(workdir), "--top", "3"])
    assert r.exit_code == 0, r.output
    assert "hotspot" in r.output
    assert (workdir / "uhi_delta.tif").exists()


def test_ac6_cli_hvi_y_map(tmp_path):
    """AC-6: hvi + map end-to-end con zonas y censo; GeoJSON con población."""
    tmp_path, _ = _preparar_workdir(tmp_path)
    workdir = tmp_path / "trabajo"
    runner.invoke(app, ["ingest", "--workdir", str(workdir), "--b10", str(tmp_path / "b10.tif"),
                        "--b4", str(tmp_path / "b4.tif"), "--b5", str(tmp_path / "b5.tif")])
    runner.invoke(app, ["lst", "--workdir", str(workdir)])

    r = runner.invoke(app, ["hvi", "--workdir", str(workdir), "--census", str(tmp_path / "censo.csv"),
                            "--zones", str(tmp_path / "zonas.tif")])
    assert r.exit_code == 0, r.output
    assert "HVI" in r.output
    lineas = [ln for ln in r.output.splitlines() if "zona " in ln]
    # ranking del fixture (AC-3 por CLI): D (hot, id 4) primero, A (id 1) último
    assert lineas[0].startswith("  zona 4:")
    assert lineas[-1].startswith("  zona 1:")
    out = json.loads((workdir / "hvi.json").read_text(encoding="utf-8"))
    assert set(out) == {"1", "2", "3", "4"}  # sin zona 0 (fondo)
    assert out["4"]["hvi"] > out["1"]["hvi"]
    assert out["4"]["V"] > out["1"]["V"]  # %mayores alineado con el raster

    r = runner.invoke(app, ["map", "--workdir", str(workdir), "--census", str(tmp_path / "censo.csv"),
                            "--zones", str(tmp_path / "zonas.tif")])
    assert r.exit_code == 0, r.output
    fc = json.loads((workdir / "zonas.geojson").read_text(encoding="utf-8"))
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 4
    total_exp = sum(f["properties"]["expuesta_ge42"] for f in fc["features"])
    assert total_exp > 0  # la zona D (hot) aporta poblacion a la banda >=42


def test_ac6_cli_errores(tmp_path):
    """Errores limpios: falta de previo, pesos inválidos, bbox inválido."""
    tmp_path, _ = _preparar_workdir(tmp_path)
    workdir = tmp_path / "trabajo"
    r = runner.invoke(app, ["lst", "--workdir", str(workdir)])
    assert r.exit_code != 0
    assert "falta" in r.output
    # pesos inválidos
    runner.invoke(app, ["ingest", "--workdir", str(workdir), "--b10", str(tmp_path / "b10.tif"),
                        "--b4", str(tmp_path / "b4.tif"), "--b5", str(tmp_path / "b5.tif")])
    runner.invoke(app, ["lst", "--workdir", str(workdir)])
    r = runner.invoke(app, ["hvi", "--workdir", str(workdir), "--census", str(tmp_path / "censo.csv"),
                            "--zones", str(tmp_path / "zonas.tif"), "--weights", "1,1"])
    assert r.exit_code != 0
    assert "weights" in r.output
    r = runner.invoke(app, ["hvi", "--workdir", str(workdir), "--census", str(tmp_path / "censo.csv"),
                            "--zones", str(tmp_path / "zonas.tif"), "--bbox", "abc"])
    assert r.exit_code != 0
    assert "bbox" in r.output
