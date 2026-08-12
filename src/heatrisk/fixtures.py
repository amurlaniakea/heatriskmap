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

"""Fixture sintético controlado (KI-3) — ancla de los ACs de autoconsistencia.

Semilla fija 7; DN térmico Landsat-8 L1 de verano diurno realista (30000-42000);
hot-zone urbana central (40000-42000) que garantiza un hotspot UHI detectable;
4 zonas de censo con ranking de vulnerabilidad CONOCIDO por construcción:
  D = centro urbano (hot-zone + anillo, %mayores alto)   -> HVI top esperado
  C = oeste  (sin hot-zone, %mayores alto)               -> medio
  B = este   (sin hot-zone, %mayores medio)              -> medio
  A = periferia norte (vegetación, %mayores bajo)        -> HVI bottom esperado
Documentado en plan.md D3: es un fixture de AUTOCONSISTENCIA (plumbing), NO de
validación externa (esa es Hito 2, contra UHEAT/mapas oficiales).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from heatrisk.census import Census

SEED = 7
TILE = 20
# Rango de DN termicos Landsat-8 L1 de verano (KI-3: con DN 10000-14000 el LST
# no cae en rango fisico y el test fallaria por el fixture, no por el codigo).
DN_LO, DN_HI = 30_000, 42_000
HOT_LO, HOT_HI = 40_000, 42_000
# Coordenadas de la hot-zone: 8x8 central (filas 6-13, cols 6-13)
HOT_SLICE = (slice(6, 14), slice(6, 14))


@dataclass(frozen=True)
class Zones:
    """Mascaras booleanas 20x20 por zona de censo."""

    A: np.ndarray
    B: np.ndarray
    C: np.ndarray
    D: np.ndarray

    def mask(self, name: str) -> np.ndarray:
        return getattr(self, name)


def make_tile(seed: int = SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Genera (b10, b4, b5) 20x20 float32 con hot-zone y vegetación."""
    rng = np.random.default_rng(seed)
    # resto del area: verano calido pero homogeneo (DN 30000-35000); la hot-zone
    # 40000-42000 debe superar claramente media+2sigma (ancla AC-2)
    b10 = rng.integers(30_000, 35_000, size=(TILE, TILE)).astype(np.float32)
    # hot-zone: bloque central mas calido
    b10[HOT_SLICE] = rng.integers(HOT_LO, HOT_HI, size=(8, 8)).astype(np.float32)
    # red/NIR: parches de vegetacion (NDVI alto) al norte, suelo urbano al sur
    b4 = rng.integers(4_000, 10_000, size=(TILE, TILE)).astype(np.float32)
    b5 = rng.integers(8_000, 15_000, size=(TILE, TILE)).astype(np.float32)
    veg = rng.random((TILE, TILE)) > 0.7  # parches dispersos de vegetacion
    b5[veg] = 14_000  # NIR alto en vegetacion
    b4[veg] = 4_000   # red baja en vegetacion
    return b10, b4, b5


def make_zones() -> Zones:
    """Mascaras por zona (definidas en el docstring del módulo)."""
    z = np.zeros((TILE, TILE), dtype=bool)
    A = z.copy()
    A[:6, 6:14] = True
    B = z.copy()
    B[:, 14:20] = True
    C = z.copy()
    C[:, :6] = True
    D = z.copy()
    D[4:16, 4:16] = True
    # D excluye lo que ya es A/B/C para que las zonas sean disjuntas
    D &= ~(A | B | C)
    return Zones(A=A, B=B, C=C, D=D)


def make_census() -> list[Census]:
    """Censo sintetico 4 zonas (ranking de vulnerabilidad conocido)."""
    return [
        Census("A", 1000, 0.08, False),
        Census("B", 1500, 0.15, False),
        Census("C", 800, 0.30, True),
        Census("D", 1200, 0.35, True),
    ]


def census_csv_text(rows: list[Census] | None = None) -> str:
    """Texto CSV del censo en el formato documentado (RF-4/KI-5)."""
    rows = rows or make_census()
    lines = ["zona_id,poblacion,mayores65_pct,zona_vulnerable"]
    for r in rows:
        lines.append(f"{r.zona_id},{r.poblacion},{r.mayores65_pct},{int(r.zona_vulnerable)}")
    return "\n".join(lines) + "\n"
