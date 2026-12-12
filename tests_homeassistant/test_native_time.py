"""Exercise the actual time platform, entity registry and service schema."""

from datetime import time

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.s7plc.config_validation import build_entity_item
from custom_components.s7plc.const import CONF_ENABLE_WRITE_BATCHING, DOMAIN
from custom_components.s7plc.plc.address import parse_tag


@pytest.mark.parametrize(
    ("address", "command", "raw", "initial", "clock_value", "payload", "fmt"),
    [
        (
            "DB1,TOD0",
            "DB1,TIME_OF_DAY4",
            time(6, 12, 3, 250000),
            "06:12:03.250000",
            "23:59:58",
            time(23, 59, 58),
            "tod",
        ),
        ("DB1,WORD4", None, 0x0630, "06:30:00", "00:00:00", 0, "logo_bcd"),
    ],
)
async def test_time_service(
    hass,
    config_entry,
    plc_client,
    freezer,
    address,
    command,
    raw,
    initial,
    clock_value,
    payload,
    fmt,
):
    config = {"name": "Start", "address": address}
    if command:
        config["command_address"] = command
    item, errors = build_entity_item("times", config, options={})
    assert not errors
    item["uid"] = "clock-start"
    hass.config_entries.async_update_entry(
        config_entry,
        data={**config_entry.data, CONF_ENABLE_WRITE_BATCHING: False},
        options={"times": [item]},
    )
    plc_client.read.side_effect = lambda tags, **kwargs: [raw] * len(tags)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data.coordinator
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id("time", DOMAIN, "clock-start")
    state = hass.states.get(entity_id)
    assert state.state == initial
    assert state.attributes["s7_time_format"] == fmt
    assert state.attributes["s7_command_address"] == (command or address)
    plc_client.write.assert_not_awaited()

    await hass.services.async_call(
        "time",
        "set_value",
        {"entity_id": entity_id, "time": clock_value},
        blocking=True,
    )
    await hass.async_block_till_done()
    plc_client.write.assert_awaited_once_with(
        [parse_tag(command or address)], [payload]
    )
    # No optimistic update before the PLC acknowledges the command.
    assert hass.states.get(entity_id).state == initial
    raw = payload
    freezer.tick(3601)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == clock_value
    if fmt == "logo_bcd":
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                "time",
                "set_value",
                {"entity_id": entity_id, "time": "11:15:01"},
                blocking=True,
            )
        assert plc_client.write.await_count == 1
    assert await hass.config_entries.async_unload(config_entry.entry_id)


async def test_tod_sync_uses_time_state(hass, config_entry, plc_client):
    source = "input_datetime.alarm"
    hass.states.async_set(source, "05:10:30")
    hass.config_entries.async_update_entry(
        config_entry,
        data={**config_entry.data, CONF_ENABLE_WRITE_BATCHING: False},
        options={
            "entity_sync": [
                {"uid": "sync-tod", "address": "DB2,TOD0", "source_entity": source}
            ]
        },
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data.coordinator
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    plc_client.write.assert_awaited_with([parse_tag("DB2,TOD0")], [time(5, 10, 30)])
    sensor_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "sync-tod")
    assert hass.states.get(sensor_id).state == "05:10:30"
    plc_client.write.reset_mock()
    hass.states.async_set(source, "unavailable")
    await hass.async_block_till_done()
    plc_client.write.assert_not_awaited()
    hass.states.async_set(source, "23:59:59.999000")
    await hass.async_block_till_done()
    plc_client.write.assert_awaited_once_with(
        [parse_tag("DB2,TOD0")], [time(23, 59, 59, 999000)]
    )
    assert hass.states.get(sensor_id).state == "23:59:59.999000"

    control_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, f"{config_entry.runtime_data.device_id}:connection_enable"
    )
    plc_client.write.reset_mock()
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": control_id}, blocking=True
    )
    hass.states.async_set(source, "12:45:00")
    await hass.async_block_till_done()
    plc_client.write.assert_not_awaited()
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": control_id}, blocking=True
    )
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    plc_client.write.assert_awaited_once_with([parse_tag("DB2,TOD0")], [time(12, 45)])
