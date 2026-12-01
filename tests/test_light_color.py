"""Validate the public RGB(W) light configuration used by YAML and the panel."""

import pytest

from custom_components.s7plc.config_validation import build_entity_item


BASE = {
    "state_address": "DB1,X0.0",
    "brightness_state_address": "DB1,B1",
    "red_command_address": "DB1,B2",
    "green_command_address": "DB1,B3",
    "blue_command_address": "DB1,B4",
}


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"white_command_address": "DB1,B5", "white_state_address": "IB2"},
        {"red_command_address": "DB1,REAL8", "red_state_address": "IW10"},
        {"red_command_address": "DB1,SINT2", "color_scale": 100},
    ],
)
def test_color_configuration_roundtrip(extra):
    fields = BASE | extra
    item, errors = build_entity_item("lights", fields, options={})
    assert not errors
    assert {key: item[key] for key in fields} == fields
    assert item["color_scale"] == fields.get("color_scale", 255)
    assert build_entity_item("lights", item, options={}) == (item, {})


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"green_command_address": ""}, "light_color_commands_required"),
        ({"white_state_address": "DB1,B5"}, "light_color_commands_required"),
        ({"brightness_state_address": ""}, "brightness_state_required_error"),
        ({"color_scale": 256}, "invalid_light_color_scale"),
        ({"blue_command_address": "IB4"}, "invalid_light_color_address"),
        ({"blue_state_address": "DB1,X4.0"}, "invalid_light_color_address"),
        ({"blue_command_address": "DB1,SINT4"}, "invalid_light_color_address"),
        ({"red_command_address": "DB1,WORD2"}, "overlapping_light_color_addresses"),
        ({"green_state_address": "DB1,BYTE2"}, "overlapping_light_color_addresses"),
        ({"blue_command_address": "DB1,BYTE0"}, "overlapping_light_color_addresses"),
    ],
)
def test_invalid_color_configuration(changes, error):
    assert build_entity_item("lights", BASE | changes, options={}) == (
        None,
        {"base": error},
    )
