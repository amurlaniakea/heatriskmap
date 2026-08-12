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

"""Wrappers rasterio — ingesta de bandas y escritura de GeoTIFF (AC-5)."""
from __future__ import annotations

import numpy as np
import rasterio
from rasterio.transform import from_origin

DEFAULT_CRS = "EPSG:4326"
# Transform por defecto para fixtures/CLI (resolución 0.001° ~ 111 m)
DEFAULT_LON_MIN = -4.5
DEFAULT_LAT_MAX = 36.8
DEFAULT_RES = 0.001


def default_transform(shape: tuple[int, int]) -> "rasterio.Affine":
    """Transform Affine por defecto para un array (n_rows, n_cols)."""
    n_rows, n_cols = shape
    return from_origin(DEFAULT_LON_MIN, DEFAULT_LAT_MAX, DEFAULT_RES, DEFAULT_RES)


def read_band(path: str) -> np.ndarray:
    """Lee la primera banda de un GeoTIFF como array float32 2D."""
    with rasterio.open(path) as src:
        return src.read(1).astype(np.float32)


def write_geotiff(
    arr: np.ndarray,
    path: str,
    transform: "rasterio.Affine | None" = None,
    crs: str = DEFAULT_CRS,
) -> None:
    """Escribe un array 2D como GeoTIFF float32 (AC-5: read-back consistente)."""
    n_rows, n_cols = arr.shape
    transform = transform or default_transform(arr.shape)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=n_rows,
        width=n_cols,
        count=1,
        dtype="float32",
        crs=crs,
        transform=transform,
    ) as dst:
        dst.write(np.asarray(arr, dtype=np.float32), 1)


def read_geotiff(path: str) -> tuple[np.ndarray, "rasterio.Affine", str]:
    """Lee GeoTIFF -> (array 2D, transform, crs)."""
    with rasterio.open(path) as src:
        return src.read(1).astype(np.float32), src.transform, str(src.crs)
