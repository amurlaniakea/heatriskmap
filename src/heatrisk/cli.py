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

"""CLI heatrisk (RF-1..RF-5, AC-6) — Typer con @app.callback() vacío.

Subcomandos:
  ingest  : lee bandas Landsat (GeoTIFF) y censo CSV al workdir
  lst     : LST en °C -> lst_c.tif
  uhi     : delta UHI + hotspots -> uhi_delta.tif
  hvi     : HVI por zona (requiere raster de zonas + censo)
  map     : consolidado GeoTIFFs + GeoJSON con población expuesta

Workdir: directorio de trabajo con archivos .npy internos (b10/b4/b5/lst_c).
"""
from __future__ import annotations

import json
import pathlib
from typing import Annotated, Optional

import numpy as np
import typer

from heatrisk.census import exposure_by_bands, load_census
from heatrisk.hvi import hvi_by_zone, ranking
from heatrisk.lst import compute_lst
from heatrisk.osm import tree_density
from heatrisk.raster import (
    default_transform,
    read_band,
    read_geotiff,
    write_geotiff,
)
from heatrisk.uhi import hotspots_mask, top_hotspots, uhi_delta

app = typer.Typer(help="Mapa de isla de calor urbana (UHI) e índice de vulnerabilidad térmica (HVI) para municipios.")

Workdir = Annotated[pathlib.Path, typer.Option("--workdir", "-w", help="Directorio de trabajo")]
CensusOpt = Annotated[Optional[pathlib.Path], typer.Option("--census", help="CSV de censo (zona_id,poblacion,mayores65_pct,zona_vulnerable)")]
ZonesOpt = Annotated[Optional[pathlib.Path], typer.Option("--zones", help="GeoTIFF de zonificación (valores enteros = zona_id)")]


@app.callback()
def _main() -> None:
    """Callback vacío: evita el colapso de subcomandos de Typer (pitfall skill)."""


def _load_npy(workdir: pathlib.Path, name: str) -> np.ndarray:
    p = workdir / f"{name}.npy"
    if not p.exists():
        raise typer.BadParameter(f"falta {p} — ejecuta el subcomando previo")
    return np.load(p)


@app.command()
def ingest(
    workdir: Workdir,
    b10: Annotated[Optional[pathlib.Path], typer.Option("--b10", help="GeoTIFF banda 10 (térmica DN)")] = None,
    b4: Annotated[Optional[pathlib.Path], typer.Option("--b4", help="GeoTIFF banda 4 (red)")] = None,
    b5: Annotated[Optional[pathlib.Path], typer.Option("--b5", help="GeoTIFF banda 5 (NIR)")] = None,
    lst_tif: Annotated[Optional[pathlib.Path], typer.Option("--lst", help="GeoTIFF de LST ya calculado (°C) — alternativa a bandas")] = None,
    census: CensusOpt = None,
) -> None:
    """Ingesta de bandas/censo al workdir (RF-1)."""
    workdir.mkdir(parents=True, exist_ok=True)
    if lst_tif is not None:
        arr, _, _ = read_geotiff(str(lst_tif))
        np.save(workdir / "lst_c.npy", arr)
        typer.echo(f"ingest: LST desde {lst_tif} -> {workdir}/lst_c.npy (shape {arr.shape})")
    else:
        if b10 is None or b4 is None or b5 is None:
            raise typer.BadParameter("ingest requiere --b10 --b4 --b5 (o --lst)")
        for tag, opt in (("b10", b10), ("b4", b4), ("b5", b5)):
            arr = read_band(str(opt))
            np.save(workdir / f"{tag}.npy", arr)
            typer.echo(f"ingest: {tag} <- {opt} (shape {arr.shape})")
    if census is not None:
        rows = load_census(str(census))
        (workdir / "census.csv").write_text(pathlib.Path(census).read_text(encoding="utf-8"), encoding="utf-8")
        typer.echo(f"ingest: censo <- {census} ({len(rows)} filas válidas)")


@app.command()
def lst(
    workdir: Workdir,
) -> None:
    """Calcula LST en °C y escribe lst_c.tif (RF-2, AC-1)."""
    b10 = _load_npy(workdir, "b10")
    b4 = _load_npy(workdir, "b4")
    b5 = _load_npy(workdir, "b5")
    out = compute_lst(b10, b4, b5)
    np.save(workdir / "lst_c.npy", out)
    tif = workdir / "lst_c.tif"
    write_geotiff(out, str(tif))
    typer.echo(f"LST: min={np.nanmin(out):.2f} max={np.nanmax(out):.2f} mean={np.nanmean(out):.2f} °C -> {tif}")


@app.command()
def uhi(
    workdir: Workdir,
    top: Annotated[int, typer.Option("--top", help="Nº de hotspots a listar")] = 5,
) -> None:
    """Delta UHI + hotspots (RF-3, AC-2)."""
    lst_c = _load_npy(workdir, "lst_c")
    delta = uhi_delta(lst_c)
    np.save(workdir / "uhi_delta.npy", delta)
    write_geotiff(delta, str(workdir / "uhi_delta.tif"))
    mask = hotspots_mask(lst_c)
    typer.echo(f"UHI: delta max={delta.max():.2f} °C, hotspots (media+2σ)={int(mask.sum())} px -> uhi_delta.tif")
    for i, (r, c, d) in enumerate(top_hotspots(lst_c, n=top), start=1):
        typer.echo(f"  hotspot {i}: fila={r} col={c} delta={d:+.2f} °C")


@app.command()
def hvi(
    workdir: Workdir,
    census: Annotated[pathlib.Path, typer.Option("--census", help="CSV de censo")],
    zones_tif: Annotated[pathlib.Path, typer.Option("--zones", help="GeoTIFF de zonificación (valores enteros = zona_id)")],
    weights: Annotated[str, typer.Option("--weights", help="pesos E,A,V (suman 1)")] = "0.5,0.25,0.25",
    bbox: Annotated[Optional[str], typer.Option("--bbox", help="lat_min,lon_min,lat_max,lon_max para arbolado OSM")] = None,
) -> None:
    """HVI por zona (RF-4, AC-3/AC-8)."""
    lst_c = _load_npy(workdir, "lst_c")
    rows = load_census(str(census))
    zarr, _, _ = read_geotiff(str(zones_tif))
    zids = [int(v) for v in np.unique(zarr) if np.isfinite(v) and v != 0]
    zones = {str(z): zarr == z for z in zids}
    try:
        partes = [float(x) for x in weights.split(",")]
        if len(partes) != 3:
            raise ValueError("se requieren 3 pesos")
        w: tuple[float, float, float] = (partes[0], partes[1], partes[2])
    except ValueError as e:
        raise typer.BadParameter(f"--weights inválido (3 números separados por coma): {weights}") from e
    dens: dict[str, float | None] | None = None
    if bbox is not None:
        try:
            lat_min, lon_min, lat_max, lon_max = (float(x) for x in bbox.split(","))
        except ValueError as e:
            raise typer.BadParameter(f"--bbox inválido: {bbox}") from e
        dens = {z: tree_density((lat_min, lon_min, lat_max, lon_max)) for z in zones}
    out = hvi_by_zone(lst_c, zones, rows, tree_density_by_zone=dens, weights=w)
    for zid, h in ranking(out):
        d = out[zid]
        arbol = f"{d['A']:.3f}" if d["A"] is not None else "no disponible"
        typer.echo(f"  zona {zid}: HVI={h:5.1f}  E={d['E']:.3f} A={arbol} V={d['V']:.3f} lst_mean={d['lst_mean']:.1f} °C")
    (workdir / "hvi.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    typer.echo(f"hvi: {len(out)} zonas -> hvi.json")


@app.command()
def map(
    workdir: Workdir,
    census: CensusOpt = None,
    zones_tif: ZonesOpt = None,
) -> None:
    """Consolidado: GeoTIFFs + GeoJSON de zonas con población expuesta (RF-5, AC-4)."""
    lst_c = _load_npy(workdir, "lst_c")
    delta = uhi_delta(lst_c)
    write_geotiff(lst_c, str(workdir / "lst_c.tif"))
    write_geotiff(delta, str(workdir / "uhi_delta.tif"))
    features = []
    if census is not None and zones_tif is not None:
        rows = load_census(str(census))
        zarr, _, _ = read_geotiff(str(zones_tif))
        zids = [int(v) for v in np.unique(zarr) if np.isfinite(v) and v != 0]
        zones = {str(z): zarr == z for z in zids}
        exp_global, exp_zona = exposure_by_bands(lst_c, zones, rows)
        for zid, mask in zones.items():
            rows_z = [r for r in rows if r.zona_id == zid]
            pix = lst_c[mask]
            ez = exp_zona.get(zid, {"ge42": 0.0, "ge38": 0.0, "ge32": 0.0})
            features.append({
                "type": "Feature",
                "properties": {
                    "zona_id": zid,
                    "lst_mean": float(np.nanmean(pix)) if pix.size else None,
                    "delta_uhi": float(np.nanmean(delta[mask])) if pix.size else None,
                    "poblacion": sum(r.poblacion for r in rows_z),
                    "expuesta_ge42": ez["ge42"],
                    "expuesta_ge38": ez["ge38"],
                    "expuesta_ge32": ez["ge32"],
                },
                "geometry": {"type": "Polygon", "coordinates": [_bbox_polygon(mask)]},
            })
    fc = {"type": "FeatureCollection", "features": features}
    (workdir / "zonas.geojson").write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
    typer.echo(f"map: lst_c.tif, uhi_delta.tif, zonas.geojson ({len(features)} zonas) en {workdir}")


def _bbox_polygon(mask: np.ndarray) -> list[list[list[float]]]:
    """Polígono del bounding box de la máscara (geometría placeholder honesta)."""
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    if rows.size == 0 or cols.size == 0:
        return [[[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]]
    t = default_transform(mask.shape)
    x0, y0 = t * (int(cols.min()), int(rows.min()))
    x1, y1 = t * (int(cols.max()) + 1, int(rows.max()) + 1)
    return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]


if __name__ == "__main__":
    app()
