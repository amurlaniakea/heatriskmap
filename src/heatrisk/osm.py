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

"""Cliente Overpass OSM (KI-4) — arbolado público sin credenciales.

- `tree_density(bbox)` -> árboles/km² (float) o None si Overpass falla
  (HTTP 503 / timeout / red caída). NUNCA devuelve 0 ni inventa (AC-8).
- Rate-limit amable: 1 query / 2 s; timeout 30 s por petición.
"""
from __future__ import annotations

import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "heatriskmap/0.1 (research; municipal heat vulnerability)"
MIN_INTERVAL_S = 2.0
_last_call = 0.0


def _throttle() -> None:
    global _last_call
    delta = time.monotonic() - _last_call
    if delta < MIN_INTERVAL_S:
        time.sleep(MIN_INTERVAL_S - delta)
    _last_call = time.monotonic()


def query_overpass(q: str, timeout: int = 30) -> dict | None:
    """Ejecuta una query Overpass. None en 503/timeout/error de red (AC-8)."""
    _throttle()
    req = urllib.request.Request(
        OVERPASS_URL,
        data=urllib.parse.urlencode({"data": q}).encode(),
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
        return None


def _bbox_area_km2(bbox: tuple[float, float, float, float]) -> float:
    """Área aproximada de (lat_min, lon_min, lat_max, lon_max) en km²."""
    lat_min, lon_min, lat_max, lon_max = bbox
    lat_span = (lat_max - lat_min) * 111.32
    lon_span = (lon_max - lon_min) * 111.32 * math.cos(math.radians((lat_min + lat_max) / 2))
    return max(lat_span, 0.0) * max(lon_span, 0.0)


def tree_density(bbox: tuple[float, float, float, float]) -> float | None:
    """Árboles/km² de `natural=tree` en el bbox (None si Overpass no responde)."""
    lat_min, lon_min, lat_max, lon_max = bbox
    q = (
        f"[out:json][timeout:20];"
        f"(node[\"natural\"=\"tree\"]({lat_min},{lon_min},{lat_max},{lon_max});"
        f"way[\"natural\"=\"tree\"]({lat_min},{lon_min},{lat_max},{lon_max}););"
        f"out count;"
    )
    data = query_overpass(q, timeout=25)
    if data is None:
        return None
    try:
        count = int(data["elements"][0]["tags"]["nodes"])  # out count -> tags.nodes
        # formas alternativas segun la version de Overpass
    except (KeyError, IndexError, TypeError, ValueError):
        count = sum(1 for e in data.get("elements", []) if e.get("type") in ("node", "way"))
    area = _bbox_area_km2(bbox)
    if area <= 0:
        return None
    return count / area
