"""Validation, writes and recovery for PLC clocks."""

from datetime import time, timedelta, timezone

import pytest
from homeassistant.core import State
from homeassistant.exceptions import HomeAssistantError

from custom_components.s7plc.config_validation import build_entity_item
from custom_components.s7plc.plc.address import parse_tag
from custom_components.s7plc.plc.payload import prepare_payload
from custom_components.s7plc.restore import decode_values, encode_values
from custom_components.s7plc.sensor import S7EntitySync
from custom_components.s7plc.time import S7Time, async_setup_entry


@pytest.mark.parametrize(
    ("address", "alias"),
    [("DB1,TOD0", "DB1,TIME_OF_DAY0"), ("DB1,WORD4", "DB1,W4")],
)
def test_clock_aliases(address, alias):
    options = {"times": [{"address": address}]}
    config = {"address": alias, "command_address": address}
    assert build_entity_item("times", config, options=options) == (
        None,
        {"base": "duplicate_entry"},
    )
    item, errors = build_entity_item("times", config, options=options, skip_idx=0)
    assert not errors
    assert item == config


@pytest.mark.parametrize(
    ("platform", "config", "reason"),
    [
        ("times", {"address": "DB1,TIME0"}, "time_unsupported_for_entity"),
        ("times", {"address": "DB1,INT4"}, "time_requires_clock"),
        (
            "times",
            {"address": "DB1,TOD0", "command_address": "DB1,W4"},
            "time_command_mismatch",
        ),
        ("times", {"address": "DB1,W4", "command_address": "bad"}, "invalid_address"),
        (
            "times",
            {"address": "DB1,TOD0", "command_address": "DB1,TOD2"},
            "overlapping_time_addresses",
        ),
        (
            "times",
            {"address": "DB1,W0", "command_address": "DB1,W1"},
            "overlapping_time_addresses",
        ),
        ("times", {"address": "MTOD4"}, "invalid_address"),
        ("numbers", {"address": "DB1,TOD0"}, "tod_unsupported_for_entity"),
        ("sensors", {"address": "DB1,TIME_OF_DAY0"}, "tod_unsupported_for_entity"),
    ],
)
def test_reject_incompatible_clock(platform, config, reason):
    assert build_entity_item(platform, config, options={}) == (None, {"base": reason})


def test_tod_sync_conversion_and_alias():
    item = {"address": "DB1,TOD4", "source_entity": "time.alarm"}
    assert build_entity_item("entity_sync", item, options={}) == (item, {})
    alias = {**item, "address": "DB1,TIME_OF_DAY4"}
    assert build_entity_item("entity_sync", alias, options={"entity_sync": [item]})[
        1
    ] == {"base": "duplicate_entry"}
    item["value_conversions"] = {"value": {"type": "multiplier", "factor": 10}}
    assert build_entity_item("entity_sync", item, options={})[1]


def test_tod_payload_and_storage():
    tag = parse_tag("DB1,TOD8")
    for value in (time(), time(23, 59, 59, 999000)):
        assert prepare_payload(tag, value) == value
        assert decode_values(encode_values({"time": value})) == {"time": value}
    for invalid in (
        "06:30",
        timedelta(),
        0,
        time(microsecond=1),
        time(tzinfo=timezone.utc),
    ):
        with pytest.raises(ValueError):
            prepare_payload(tag, invalid)
    for invalid in ("25:00:00", "12:00:00.000001", "23:00:00+02:00", "1000"):
        assert not decode_values({"time": {"time_of_day": invalid}})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("address", "feedback", "expected", "payload"),
    [
        ("DB1,TOD0", time(0), time(0), time(6, 30)),
        ("DB1,W4", 0x2359, time(23, 59), 0x0630),
        ("DB1,W4", 0x1260, None, 0x0630),
        ("DB1,W4", 0x0F40, None, 0x0630),
        ("DB1,W4", None, None, 0x0630),
    ],
)
async def test_time_platform(
    mock_coordinator, monkeypatch, address, feedback, expected, payload
):
    from types import SimpleNamespace

    topic = f"time:{address}"
    mock_coordinator.data[topic] = feedback
    monkeypatch.setattr(
        "custom_components.s7plc.time.get_coordinator_and_device_info",
        lambda entry: (mock_coordinator, {}, "device"),
    )
    item = {"uid": "alarm", "address": address}
    entities = []
    await async_setup_entry(
        None, SimpleNamespace(options={"times": [item]}), entities.extend
    )
    (entity,) = entities
    assert entity.native_value == expected
    await entity.async_set_value(time(6, 30))
    assert mock_coordinator.write_calls == [("write_batched", address, payload)]
    assert entity.native_value == expected


@pytest.mark.asyncio
async def test_no_write_on_invalid_or_disconnected_clock(mock_coordinator):
    for address in ("DB1,W2", "DB1,TOD4"):
        entity = S7Time(
            mock_coordinator, {}, "topic", {"address": address, "uid": "uid"}
        )
        with pytest.raises(HomeAssistantError):
            await entity.async_set_value(time(microsecond=1))
        if address == "DB1,W2":
            with pytest.raises(HomeAssistantError):
                await entity.async_set_value(time(second=1))
    mock_coordinator._connected = False
    with pytest.raises(HomeAssistantError):
        await entity.async_set_value(time())
    assert mock_coordinator.write_calls == []


@pytest.mark.asyncio
async def test_sync_clock_source(mock_coordinator, fake_hass):
    entity = S7EntitySync(mock_coordinator, "Sync", "uid", {}, "DB2,TOD0", "time.alarm")
    entity.hass = fake_hass
    for value in (
        "unknown",
        "2026-01-02 12:00:00",
        "24:00",
        "12:00:00+01:00",
        "12:34:56.000001",
    ):
        entity._initial_write_pending = True
        await entity._async_write_to_plc(State("time.alarm", value))
        assert not entity._initial_write_pending
    assert not mock_coordinator.write_calls
    await entity._async_write_to_plc(State("time.alarm", "00:00"))
    assert mock_coordinator.write_calls == [("write_batched", "DB2,TOD0", time())]
    assert entity.native_value == "00:00:00"
    assert entity.extra_state_attributes["entity_sync_type"] == "time"
