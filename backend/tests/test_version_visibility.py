# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 jacksen168sub

"""Tests for the nginx version exposure control (NGINX_VERSION_VISIBILITY).

Each level is checked on both sides: how Settings resolves the environment
value, and what GET /api/version hands to the client.
"""

import pytest

from app.config import NGINX_VERSION_VISIBILITY_DEFAULT, Settings
from app.routers import version as version_router

SAMPLE_INFO = {
    "tag": "v0.6.2",
    "commit": "abc1234",
    "version": "v0.6.2",
    "nginx": "1.30.7",
}


def test_default_level_is_api():
    assert NGINX_VERSION_VISIBILITY_DEFAULT == "api"
    assert Settings().nginx_version_visibility == "api"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("footer", "footer"),
        ("api", "api"),
        ("hidden", "hidden"),
        ("  Hidden ", "hidden"),
        ("FOOTER", "footer"),
    ],
)
def test_levels_resolve(raw, expected):
    assert Settings(NGINX_VERSION_VISIBILITY=raw).nginx_version_visibility == expected


@pytest.mark.parametrize("raw", ["", "   ", "bogus", "public"])
def test_empty_or_unknown_falls_back_to_default(raw, caplog):
    assert Settings(NGINX_VERSION_VISIBILITY=raw).nginx_version_visibility == "api"


def test_unknown_value_logs_warning(caplog):
    import logging

    with caplog.at_level(logging.WARNING, logger="app.config"):
        assert Settings(NGINX_VERSION_VISIBILITY="bogus").nginx_version_visibility == "api"
    assert "bogus" in caplog.text


@pytest.mark.parametrize(
    "visibility,nginx,footer",
    [
        ("footer", "1.30.7", True),
        ("api", "1.30.7", False),
        ("hidden", None, False),
    ],
)
def test_payload_matrix(visibility, nginx, footer):
    payload = version_router.build_version_payload(SAMPLE_INFO, visibility)

    assert payload == {
        "tag": "v0.6.2",
        "commit": "abc1234",
        "version": "v0.6.2",
        "nginx": nginx,
        "nginx_footer": footer,
    }


@pytest.mark.parametrize("visibility", ["footer", "api", "hidden"])
def test_endpoint_honours_setting(monkeypatch, visibility):
    monkeypatch.setattr(
        version_router,
        "settings",
        Settings(NGINX_VERSION_VISIBILITY=visibility),
    )
    monkeypatch.setattr(version_router, "get_version_info", lambda: dict(SAMPLE_INFO))

    payload = version_router.get_version()

    assert payload["nginx"] == (None if visibility == "hidden" else "1.30.7")
    assert payload["nginx_footer"] is (visibility == "footer")
    assert payload["version"] == "v0.6.2"
    assert payload["commit"] == "abc1234"
