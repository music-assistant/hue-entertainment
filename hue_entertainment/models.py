"""Data models for the Hue Entertainment streaming API."""

from __future__ import annotations

from dataclasses import dataclass, field

from .color import Gamut


@dataclass
class LightChannel:
    """A single light channel in a Hue Entertainment area."""

    channel_id: int
    service_id: str
    name: str
    position: tuple[float, float, float] = (0.0, 0.0, 0.0)
    gamut: Gamut | None = None  # colour gamut of the channel's light, if known


@dataclass
class EntertainmentArea:
    """A Hue Entertainment configuration/area."""

    id: str
    name: str
    channels: list[LightChannel] = field(default_factory=list)


@dataclass
class LightColorCommand:
    """A color command for a single light channel (16-bit RGB)."""

    channel_id: int
    red: int = 0  # 0-65535
    green: int = 0  # 0-65535
    blue: int = 0  # 0-65535


@dataclass
class ZigbeeLight:
    """
    A Hue light on a Zigbee network, for the Zigbee entertainment transport.

    :param channel_id: The channel id that :class:`LightColorCommand` addresses this light by.
    :param ieee: IEEE address, e.g. ``"00:17:88:01:0c:bf:17:c8"``.
    :param nwk: Current network (short) address.
    :param name: Display name, used in logs.
    :param zone: Zone of a gradient light, numbered from its first segment (the bottom of a
        Signe lamp). Entries sharing an ``ieee`` are the zones 0 to n-1 of one light; a light
        with a single entry streams one colour.
    """

    channel_id: int
    ieee: str
    nwk: int
    name: str = ""
    zone: int = 0


@dataclass(frozen=True)
class Zigbee2MqttLight:
    """
    A Hue light as the Zigbee2MQTT extension lists it.

    :param ieee: IEEE address in the form the rest of the library uses,
        e.g. ``"00:17:88:01:0c:bf:17:c8"``.
    :param nwk: Current network (short) address.
    :param name: Friendly name in Zigbee2MQTT, or the IEEE address when it has none.
    :param model: Model id, e.g. ``"LST002"``; empty when unknown.
    :param entertainment: True when the light supports Zigbee entertainment streaming.
    """

    ieee: str
    nwk: int
    name: str
    model: str = ""
    entertainment: bool = False
