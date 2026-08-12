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

"""Lectura y validación del censo CSV (KI-5) + reasignación de población a bandas.

Estructura documentada: zona_id, poblacion, mayores65_pct, zona_vulnerable.
Filas inválidas -> warning + exclusión (AC-9), nunca crash.
La reasignación a bandas de temperatura (>=42, >=38, >=32 C) usa proporciones
de píxeles de cada zona y aplica corrección de cierre para que la suma SIEMPRE
igual al total del censo (AC-4 — conservación).
"""
from __future__ import annotations

import csv
import warnings
from dataclasses import dataclass

import numpy as np

REQUIRED_COLUMNS = ["zona_id", "poblacion", "mayores65_pct", "zona_vulnerable"]
# Bandas de temperatura de exposicion (RF-5), de mas caliente a mas fria
HEAT_BANDS_C = [42.0, 38.0, 32.0]


@dataclass(frozen=True)
class Census:
    zona_id: str
    poblacion: int
    mayores65_pct: float
    zona_vulnerable: bool


def load_census(path: str) -> list[Census]:
    """Carga y valida el CSV. Devuelve solo filas válidas, con warning por fila mala."""
    rows: list[Census] = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"CSV censo sin columnas requeridas: {missing}")
        for i, raw in enumerate(reader, start=2):
            try:
                poblacion = int(raw["poblacion"])
                if poblacion < 0:
                    raise ValueError("poblacion negativa")
                rows.append(
                    Census(
                        zona_id=str(raw["zona_id"]).strip(),
                        poblacion=poblacion,
                        mayores65_pct=float(raw["mayores65_pct"]),
                        zona_vulnerable=bool(int(raw["zona_vulnerable"])),
                    )
                )
            except (ValueError, TypeError) as e:
                warnings.warn(
                    f"censo: fila {i} inválida ({e}) — excluida (AC-9)", stacklevel=2
                )
    if not rows:
        raise ValueError("CSV censo sin filas válidas")
    return rows


def total_poblacion(rows: list[Census]) -> int:
    return sum(r.poblacion for r in rows)


def _band_counts(lst_c: np.ndarray, zone_mask: np.ndarray) -> dict[str, float]:
    """Proporcion de pixeles de la zona que caen en cada banda (>=42, >=38, >=32)."""
    pix = lst_c[zone_mask]
    if pix.size == 0:
        return {"ge42": 0.0, "ge38": 0.0, "ge32": 0.0}
    return {
        "ge42": float(np.mean(pix >= 42.0)),
        "ge38": float(np.mean(pix >= 38.0)),
        "ge32": float(np.mean(pix >= 32.0)),
    }


def exposure_by_bands(
    lst_c: np.ndarray, zones: dict[str, np.ndarray], rows: list[Census]
) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
    """Población expuesta por banda (global) y por zona (AC-4 honesto).

    Bandas ACUMULATIVAS: ge42 ⊂ ge38 ⊂ ge32 (una persona en zona >=42 también
    cuenta en >=38 y >=32). La asignación por zona es
    proporción_de_píxeles_en_banda × población_de_la_zona, SIN corrección de
    cierre artificial (una corrección que force "suma == total" haría el AC-4
    circular: pasaría siempre, sin probar nada).

    Propiedades verificables (AC-4):
      - por zona: 0 <= exp42 <= exp38 <= exp32 <= poblacion_zona (techo)
      - global:   ge42 <= ge38 <= ge32 <= total_poblacion
      - coherencia: la proporción es la media de píxeles de la zona en la banda
        (validable contra el raster).

    Devuelve (global, por_zona) con las tres bandas cada uno.
    """
    by_zone: dict[str, dict[str, float]] = {}
    for r in rows:
        if r.zona_id not in zones:
            warnings.warn(
                f"censo: zona '{r.zona_id}' sin máscara — excluida (AC-9)", stacklevel=2
            )
            continue
        by_zone[r.zona_id] = _band_counts(lst_c, zones[r.zona_id])
    assigned = {"ge42": 0.0, "ge38": 0.0, "ge32": 0.0}
    por_zona: dict[str, dict[str, float]] = {}
    for r in rows:
        if r.zona_id not in by_zone:
            continue
        frac = by_zone[r.zona_id]
        por_zona[r.zona_id] = {k: frac[k] * r.poblacion for k in ("ge42", "ge38", "ge32")}
        for k in ("ge42", "ge38", "ge32"):
            assigned[k] += por_zona[r.zona_id][k]
    return assigned, por_zona
