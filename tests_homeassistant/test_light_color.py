"""RGB and RGBW through HA service dispatch and PLC feedback."""

from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.s7plc.const import CONF_ENABLE_WRITE_BATCHING, DOMAIN
from custom_components.s7plc.plc.address import parse_tag


@pytest.mark.parametrize("mode", ["rgb", "rgbw"])
async def test_color_light(hass, config_entry, plc_client, freezer, mode):
    channels = ["red", "green", "blue", "white"][: len(mode)]
    commands = [f"DB1,B{i + 2}" for i in range(len(channels))]
    item = {
        "uid": "color-light",
        "name": "DMX light",
        "state_address": "DB1,X0.0",
        "brightness_state_address": "DB1,B1",
        "red_state_address": "DB1,B10",
        "color_scale": 100,
        **{f"{ch}_command_address": addr for ch, addr in zip(channels, commands)},
    }
    values = {0: True, 1: 128, 10: 100, 3: 0, 4: 0, 5: 100}
    plc_client.read.side_effect = lambda tags, **kwargs: [
        values[tag.start] for tag in tags
    ]
    hass.config_entries.async_update_entry(
        config_entry,
        data={**config_entry.data, CONF_ENABLE_WRITE_BATCHING: False},
        options={"lights": [item]},
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coord = config_entry.runtime_data.coordinator
    await coord.async_refresh()
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id("light", DOMAIN, "color-light")

    def state():
        return hass.states.get(entity_id)

    async def turn_on(**kwargs):
        await hass.services.async_call(
            "light", "turn_on", {"entity_id": entity_id, **kwargs}, blocking=True
        )

    assert state().attributes["supported_color_modes"] == [mode]
    assert state().attributes["color_mode"] == mode
    assert state().attributes[f"{mode}_color"] == (255, 0, 0, 255)[: len(mode)]
    assert state().attributes["brightness"] == 128
    color = (0, 255, 128, 51)[: len(mode)]
    await turn_on(**{f"{mode}_color": color}, brightness=64)
    group, power = plc_client.write.await_args_list
    assert group.args == (
        [parse_tag(a) for a in commands + ["DB1,B1"]],
        [0, 100, 50, 20][: len(mode)] + [64],
    )
    assert power.args == ([parse_tag("DB1,X0.0")], [True])

    # The master dimmer does not rewrite components or apply its scale to color.
    plc_client.write.reset_mock()
    await turn_on(brightness=127)
    assert [call.args[0] for call in plc_client.write.await_args_list] == [
        [parse_tag("DB1,B1")],
        [parse_tag("DB1,X0.0")],
    ]

    # Simulate wall controls changing the published PLC state.
    values.update({10: 0, 3: 100, 4: 20, 5: 0})
    freezer.tick(3601)
    await coord.async_refresh()
    await hass.async_block_till_done()
    assert state().attributes[f"{mode}_color"] == (0, 255, 51, 0)[: len(mode)]

    plc_client.write.reset_mock()
    with patch.object(coord, "write_multi", return_value={a: False for a in commands}):
        with pytest.raises(HomeAssistantError, match="PLC light write failed"):
            await turn_on(**{f"{mode}_color": color})
    plc_client.write.assert_not_awaited()

    values[3] = None
    freezer.tick(3601)
    await coord.async_refresh()
    await hass.async_block_till_done()
    assert state().state == "unavailable"


async def test_rgbw_white_only_with_guarded_power(hass, config_entry, plc_client):
    """Changing color of a lit bistable fixture must not toggle its power."""
    commands = ["DB1,B2", "DB1,B3", "DB1,B4", "DB1,B5"]
    item = {
        "uid": "white-fixture",
        "name": "White fixture",
        "state_address": "DB1,X0.0",
        "command_address": "DB1,X0.1",
        "single_fire_command": True,
        "brightness_state_address": "DB1,B1",
        **{
            f"{ch}_command_address": addr
            for ch, addr in zip(("red", "green", "blue", "white"), commands)
        },
    }
    hass.config_entries.async_update_entry(config_entry, options={"lights": [item]})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coord = config_entry.runtime_data.coordinator
    await coord.async_refresh()
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id("light", DOMAIN, "white-fixture")
    with patch.object(
        coord, "async_request_refresh", wraps=coord.async_request_refresh
    ) as refresh:
        await hass.services.async_call(
            "light",
            "turn_on",
            {"entity_id": entity_id, "rgbw_color": (0, 0, 0, 255)},
            blocking=True,
        )
        refresh.assert_awaited_once()
    plc_client.write.assert_awaited_once_with(
        [parse_tag(a) for a in commands], [0, 0, 0, 255]
    )


@pytest.mark.parametrize("conversion", ["expression", "missing_write", "raw_sint"])
async def test_rgbw_shared_brightness_register(
    hass, config_entry, plc_client, conversion
):
    """A bad persisted conversion must fail visibly before writing any channel."""
    item = {
        "uid": "shared-light",
        "state_address": "DB1,X0.0",
        "brightness_state_address": "DB1,SINT1",
        "red_command_address": "DB1,B2",
        "green_command_address": "DB1,B3",
        "blue_command_address": "DB1,B4",
        "white_command_address": "DB1,B5",
    }
    if conversion != "raw_sint":
        item["value_conversions"] = {
            "brightness": {
                "type": "expression",
                "read_expression": "value * 2.55",
                "write_expression": (
                    "value / 2.55" if conversion == "expression" else ""
                ),
            }
        }
    hass.config_entries.async_update_entry(
        config_entry,
        data={**config_entry.data, CONF_ENABLE_WRITE_BATCHING: False},
        options={"lights": [item]},
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    await config_entry.runtime_data.coordinator.async_refresh()
    entity_id = er.async_get(hass).async_get_entity_id("light", DOMAIN, "shared-light")
    data = {"entity_id": entity_id, "brightness": 128, "rgbw_color": (1, 25, 30, 40)}
    if conversion != "expression":
        with pytest.raises(HomeAssistantError, match="brightness"):
            await hass.services.async_call("light", "turn_on", data, blocking=True)
        plc_client.write.assert_not_awaited()
        return

    await hass.services.async_call("light", "turn_on", data, blocking=True)
    group, power = plc_client.write.await_args_list
    assert group.args == (
        [parse_tag(f"DB1,B{i}") for i in range(2, 6)] + [parse_tag("DB1,SINT1")],
        [1, 25, 30, 40, 50],
    )
    assert power.args == ([parse_tag("DB1,X0.0")], [True])
    plc_client.write.reset_mock()
    await hass.services.async_call(
        "light", "turn_off", {"entity_id": entity_id}, blocking=True
    )
    plc_client.write.assert_awaited_once_with([parse_tag("DB1,X0.0")], [False])
