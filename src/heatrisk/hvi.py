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

"""Índice de vulnerabilidad térmica (HVI) por zona (RF-4, AC-3/AC-8).

Fórmula FIJA y documentada (plan.md D2 — sin ajuste de pesos ad hoc):

    HVI_zona = 100 × ( w_e·E + w_a·(1−A) + w_v·V )   con default (0.50, 0.25, 0.25)
    E = (LST_media_zona − LST_min_area) / (LST_max_area − LST_min_area)   exposición térmica
    A = densidad de arbolado normalizada (árboles/km², cap al percentil 95)
    V = % mayores de 65 normalizado (censo)

Si el arbolado no está disponible (Overpass caído), el HVI usa E y V
renormalizados a sus pesos relativos y marca `arbolado: no disponible`
(AC-8) — nunca inventa datos.
"""
from __future__ import annotations

import numpy as np

DEFAULT_WEIGHTS = (0.50, 0.25, 0.25)  # (exposición, arbolado, vulnerabilidad)


def _normalize(values: dict[str, float]) -> dict[str, float]:
    """Min-max por zona sobre los valores disponibles (0-1)."""
    vals = [v for v in values.values() if v is not None]
    if not vals:
        return {k: 0.0 for k in values}
    vmin, vmax = min(vals), max(vals)
    if vmax == vmin:
        return {k: 0.5 for k in values}
    return {k: (v - vmin) / (vmax - vmin) if v is not None else 0.0 for k, v in values.items()}


def hvi_by_zone(
    lst_c: np.ndarray,
    zones: dict[str, np.ndarray],
    rows: list,  # list[Census]
    tree_density_by_zone: dict[str, float | None] | None = None,
    weights: tuple[float, float, float] = DEFAULT_WEIGHTS,
) -> dict[str, dict]:
    """HVI 0-100 por zona + componentes + flag arbolado.

    Devuelve {zona_id: {"hvi": float, "E": float, "A": float|None, "V": float,
    "lst_mean": float, "arbolado_disponible": bool}}.
    """
    tree_density_by_zone = tree_density_by_zone or {}
    w_e, w_a, w_v = weights
    if w_e < 0 or w_a < 0 or w_v < 0 or abs(w_e + w_a + w_v - 1.0) > 1e-9:
        raise ValueError(f"pesos HVI deben sumar 1 y ser no negativos: {weights}")
    lst_flat = lst_c[np.isfinite(lst_c)]
    lst_min = float(np.min(lst_flat)) if lst_flat.size else 0.0
    lst_max = float(np.max(lst_flat)) if lst_flat.size else 1.0

    lst_means: dict[str, float] = {}
    for zid, mask in zones.items():
        pix = lst_c[mask]
        lst_means[zid] = float(np.nanmean(pix)) if pix.size else np.nan
    E_norm = {
        zid: (lst_means[zid] - lst_min) / (lst_max - lst_min)
        if np.isfinite(lst_means[zid]) and lst_max > lst_min
        else 0.0
        for zid in lst_means
    }
    V_norm = _normalize({r.zona_id: r.mayores65_pct for r in rows if r.zona_id in zones})
    dens = {zid: tree_density_by_zone.get(zid) for zid in zones}
    valid_dens = {zid: d for zid, d in dens.items() if d is not None}
    if valid_dens:
        cap = float(np.percentile(list(valid_dens.values()), 95))
        A_norm = _normalize({zid: min(d, cap) for zid, d in valid_dens.items()})
    else:
        A_norm = {zid: None for zid in zones}

    out: dict[str, dict] = {}
    for zid in zones:
        E, V = E_norm[zid], V_norm.get(zid, 0.0)
        A = A_norm.get(zid)
        if A is None:
            # renormalizar a componentes disponibles (0.50+0.25 -> /0.75)
            hvi = 100.0 * (w_e * E + w_v * V) / (w_e + w_v)
            flag = False
        else:
            hvi = 100.0 * (w_e * E + w_a * (1.0 - A) + w_v * V)
            flag = True
        out[zid] = {
            "hvi": float(hvi),
            "E": float(E),
            "A": A,
            "V": float(V),
            "lst_mean": float(lst_means[zid]),
            "arbolado_disponible": flag,
        }
    return out


def ranking(out: dict[str, dict]) -> list[tuple[str, float]]:
    """Zonas ordenadas por HVI desc: [(zona_id, hvi), ...]."""
    return [(zid, d["hvi"]) for zid, d in sorted(out.items(), key=lambda kv: kv[1]["hvi"], reverse=True)]
