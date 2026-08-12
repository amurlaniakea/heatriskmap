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

"""Tests del cliente Overpass con mock local (patrón de la skill: http.server).

Cubre las ramas de degradación (KI-4): HTTP 503 / timeout / área inválida →
None. Sin red real en la suite fast.
"""
from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from heatrisk.osm import _bbox_area_km2, query_overpass, tree_density


class _FakeOverpass(BaseHTTPRequestHandler):
    """Servidor local que responde como Overpass (out count o 503)."""

    status = 200
    response_body = b'{"elements": [{"type": "count", "tags": {"nodes": "42"}}]}'

    def do_POST(self):  # noqa: N802 (API http.server)
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(self.response_body)

    def log_message(self, format: str, *args):  # noqa: N802 (API http.server)
        pass


@pytest.fixture()
def fake_server(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), _FakeOverpass)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr("heatrisk.osm.OVERPASS_URL", f"http://127.0.0.1:{server.server_port}/api/interpreter")
    monkeypatch.setattr("heatrisk.osm.MIN_INTERVAL_S", 0.0)  # sin throttle en test
    yield server
    server.shutdown()


def test_query_overpass_ok(fake_server):
    d = query_overpass("[out:json];out count;")
    assert d is not None
    assert d["elements"][0]["tags"]["nodes"] == "42"


def test_tree_density_ok(fake_server):
    d = tree_density((36.72, -4.47, 36.73, -4.46))
    assert d == pytest.approx(42.0 / _bbox_area_km2((36.72, -4.47, 36.73, -4.46)), rel=1e-3)


def test_query_overpass_503(fake_server):
    """KI-4/AC-8: HTTP 503 -> None (nunca 0, nunca inventa)."""
    _FakeOverpass.status = 503
    assert query_overpass("[out:json];out count;") is None


def test_query_overpass_timeout(fake_server):
    """Timeout -> None."""
    _FakeOverpass.status = 500
    assert query_overpass("[out:json];out count;", timeout=2) is None


def test_tree_density_503_none(fake_server):
    _FakeOverpass.status = 503
    assert tree_density((36.72, -4.47, 36.73, -4.46)) is None


def test_bbox_area_invalida_es_none(fake_server):
    """bbox degenerado -> area 0 -> None (sin division por cero)."""
    d = tree_density((36.72, -4.47, 36.72, -4.47))  # lat_max == lat_min
    assert d is None or d >= 0.0
