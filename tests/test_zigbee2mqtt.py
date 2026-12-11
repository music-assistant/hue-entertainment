"""Tests for the Zigbee2MQTT backend's lookups (URL and lamp list)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from hue_entertainment import Zigbee2MqttLight, ZigguratError
from hue_entertainment.zigbee.zigbee2mqtt import list_lights, normalize_url

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

    ServerFactory = Callable[[web.Application], Awaitable[TestServer]]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("192.168.1.10", "ws://192.168.1.10:9999"),
        (" z2m.local ", "ws://z2m.local:9999"),
        ("z2m.local:8000", "ws://z2m.local:8000"),
        ("ws://z2m.local", "ws://z2m.local:9999"),
        ("wss://z2m.local:443/path?x=1#y", "wss://z2m.local:443"),
        ("fd00::1", "ws://[fd00::1]:9999"),
        ("ws://[fd00::1]:1234", "ws://[fd00::1]:1234"),
    ],
)
def test_normalize_url(value: str, expected: str) -> None:
    """A bare host or host:port becomes a ws:// URL with the default port."""
    assert normalize_url(value) == expected


@pytest.mark.parametrize("value", ["", "   ", "http://z2m.local", "ws://", "z2m.local:port"])
def test_normalize_url_rejects_non_websocket(value: str) -> None:
    """Anything that is not a websocket address is refused."""
    with pytest.raises(ValueError, match="Not a websocket address"):
        normalize_url(value)


async def _serve(aiohttp_server: ServerFactory, payload: Any, status: int = 200) -> str:
    """Serve ``payload`` at GET /devices and return the matching websocket URL."""

    async def devices(_request: web.Request) -> web.Response:
        return web.json_response(payload, status=status)

    app = web.Application()
    app.router.add_get("/devices", devices)
    server = await aiohttp_server(app)
    return f"ws://{server.host}:{server.port}"


async def test_list_lights_parses_and_sorts(aiohttp_server: ServerFactory) -> None:
    """The listed lamps come back sorted by name, with their IEEE in colon form."""
    url = await _serve(
        aiohttp_server,
        [
            {
                "ieee": "0x0017880108d2375c",
                "nwk": 0x1234,
                "name": "strip",
                "model": "LST002",
                "entertainment": True,
            },
            {"ieee": "0x0017880100AABBCC", "nwk": 0x2345, "name": "Bulb", "entertainment": False},
            {"ieee": "0x0017880100aabbdd", "nwk": 0x3456},
        ],
    )
    assert await list_lights(url) == [
        Zigbee2MqttLight("00:17:88:01:00:aa:bb:dd", 0x3456, "00:17:88:01:00:aa:bb:dd"),
        Zigbee2MqttLight("00:17:88:01:00:aa:bb:cc", 0x2345, "Bulb"),
        Zigbee2MqttLight("00:17:88:01:08:d2:37:5c", 0x1234, "strip", "LST002", entertainment=True),
    ]


async def test_list_lights_skips_malformed_entries(aiohttp_server: ServerFactory) -> None:
    """Entries without a valid IEEE or network address are left out."""
    url = await _serve(
        aiohttp_server,
        [
            "junk",
            {"ieee": "0x0017", "nwk": 1},
            {"ieee": "0x00178801zzzzzzzz", "nwk": 1},
            {"ieee": 17, "nwk": 1},
            {"ieee": "0x0017880108d2375c", "nwk": "1"},
            {"ieee": "0x0017880108d2375c", "nwk": True},
            {"ieee": "0x0017880108d2375c", "nwk": 7, "name": "Kept"},
        ],
    )
    assert [light.name for light in await list_lights(url)] == ["Kept"]


async def test_list_lights_uses_the_given_session(aiohttp_server: ServerFactory) -> None:
    """A caller's session is used and left open."""
    url = await _serve(aiohttp_server, [{"ieee": "0x0017880108d2375c", "nwk": 7}])
    async with aiohttp.ClientSession() as session:
        assert len(await list_lights(url, session=session)) == 1
        assert not session.closed


@pytest.mark.parametrize(
    ("payload", "status", "match"),
    [
        ({"lights": []}, 200, "Unexpected answer"),
        ([], 403, "Cannot read the lights"),
    ],
)
async def test_list_lights_bad_answer_raises(
    aiohttp_server: ServerFactory, payload: Any, status: int, match: str
) -> None:
    """An error status or a body that is not a list surfaces as ZigguratError."""
    url = await _serve(aiohttp_server, payload, status)
    with pytest.raises(ZigguratError, match=match):
        await list_lights(url)


async def test_list_lights_unreachable_raises(aiohttp_server: ServerFactory) -> None:
    """An extension that is gone surfaces as ZigguratError."""
    app = web.Application()
    server = await aiohttp_server(app)
    url = f"ws://{server.host}:{server.port}"
    await server.close()
    with pytest.raises(ZigguratError, match="Cannot read the lights"):
        await list_lights(url, timeout=2)
