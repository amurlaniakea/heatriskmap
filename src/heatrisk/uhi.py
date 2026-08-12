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
