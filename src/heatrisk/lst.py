"""Wrapper LST (KI-1) — ÚNICO punto de import de pylandtemp (AC-7).

API real de pylandtemp descubierta por ejecución en spike (2026-08-12):
  - BrightnessTemperatureLandsat()(banda10) -> (TB10, TB11); constantes USGS
    embebidas (k1=774.89, k2=1321.08, mult=0.0003342, add=0.1 — verificadas).
  - pylandtemp.emissivity(ndvi, banda4) -> TUPLA (em10, em11); metodo 'avdan'.
  - MonoWindowLST()(emissivity_10=..., brightness_temperature_10=...,
    mask=...) -> LST en Kelvin (mask es OBLIGATORIO).
Si pylandtemp se rompe en el futuro, este módulo es el único que cambia
(swap a implementación propia de las fórmulas, ~60 líneas).
"""
from __future__ import annotations

import numpy as np
import pylandtemp
from pylandtemp.temperature import BrightnessTemperatureLandsat, MonoWindowLST
from pylandtemp.utils import compute_ndvi

__all__ = ["compute_lst", "compute_ndvi_band"]


def compute_ndvi_band(b5: np.ndarray, b4: np.ndarray) -> np.ndarray:
    """NDVI desde bandas Landsat-8/9 (B5 NIR, B4 red)."""
    return compute_ndvi(b5, b4)


def compute_lst(b10: np.ndarray, b4: np.ndarray, b5: np.ndarray) -> np.ndarray:
    """LST en °C desde bandas Landsat (B10 térmica DN, B4 red, B5 NIR).

    Método: Avdan & Jovanovska (2016) mono-window, emisividad NDVI-threshold.
    Devuelve array float32 en °C (Kelvin - 273.15).
    """
    tb10, _ = BrightnessTemperatureLandsat()(b10.astype(np.float32))
    ndvi = compute_ndvi(b5.astype(np.float32), b4.astype(np.float32))
    em10 = pylandtemp.emissivity(ndvi, b4.astype(np.float32))[0]
    mask = np.zeros_like(tb10, dtype=bool)
    lst_k = MonoWindowLST()(
        emissivity_10=em10, brightness_temperature_10=tb10, mask=mask
    )
    return (lst_k - 273.15).astype(np.float32)
