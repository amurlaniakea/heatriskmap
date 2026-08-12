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

"""UHI relativa: delta térmico vs media del área + hotspots (RF-3, AC-2)."""
from __future__ import annotations

import numpy as np


def uhi_delta(lst_c: np.ndarray) -> np.ndarray:
    """Diferencial térmico (°C) de cada píxel respecto a la media del área."""
    return lst_c - np.nanmean(lst_c)


def hotspots_mask(lst_c: np.ndarray, sigma: float = 2.0) -> np.ndarray:
    """Máscara bool: píxeles con delta > media(delta) + sigma·std(delta).

    La media del delta es 0 por definición; el umbral es sigma desviaciones
    sobre la dispersión del área (RF-3: zonas > media + 2σ).
    """
    delta = uhi_delta(lst_c)
    std = np.nanstd(delta)
    if not np.isfinite(std) or std == 0:
        return np.zeros_like(lst_c, dtype=bool)
    return delta > (np.nanmean(delta) + sigma * std)


def top_hotspots(lst_c: np.ndarray, n: int = 5) -> list[tuple[int, int, float]]:
    """Top-N píxeles más calientes: lista de (fila, col, delta_°C) desc."""
    delta = uhi_delta(lst_c)
    flat_idx = np.argsort(delta.ravel())[::-1][:n]
    out: list[tuple[int, int, float]] = []
    for fi in flat_idx:
        row, col = np.unravel_index(fi, delta.shape)
        out.append((int(row), int(col), float(delta[row, col])))
    return out
