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
        {"red_command_address": "DB1,WORD8", "red_state_address": "DB1,W8"},
        {"red_command_address": "DB1,WORD8", "red_state_address": "DB1,WORD10"},
        {"brightness_command_address": "DB1,BYTE1"},
        {"availability_mode": "bit", "availability_address": "DB2,X2.0"},
        {
            "availability_mode": "bit",
            "availability_address": "DB1,X0.2",
            "command_address": "DB1,X0.1",
        },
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


@pytest.mark.parametrize(
    "changes",
    [
        {"red_command_address": "DB1,WORD8", "red_state_address": "DB1,WORD9"},
        {"red_command_address": "DB1,B8", "red_state_address": "DB1,WORD8"},
        {"red_command_address": "DB1,REAL8", "red_state_address": "DB1,DWORD8"},
        {"brightness_state_address": "DB1,W8", "brightness_command_address": "DB1,W9"},
        {"availability_mode": "bit", "availability_address": "DB1,X2.0"},
        {
            "red_command_address": "DB1,WORD8",
            "availability_mode": "bit",
            "availability_address": "DB1,X9.7",
        },
        {"availability_mode": "bit", "availability_address": "DB1,X1.0"},
    ],
)
def test_light_register_overlap(changes):
    assert build_entity_item("lights", BASE | changes, options={}) == (
        None,
        {"base": "overlapping_light_color_addresses"},
    )


DIMMER = {"state_address": "DB1,X0.0", "brightness_state_address": "DB1,B1"}


@pytest.mark.parametrize("base", [DIMMER, BASE])
def test_shared_brightness_register_requires_both_expressions(base):
    conversion = {"type": "expression", "read_expression": "value * 2.55"}
    fields = base | {"value_conversions": {"brightness": conversion}}
    item, errors = build_entity_item("lights", fields, options={})
    assert item is None
    assert "expression is required" in errors["base"]
    conversion["write_expression"] = "value / 2.55"
    item, errors = build_entity_item("lights", fields, options={})
    assert not errors
    assert item["value_conversions"]["brightness"] == conversion
    assert "brightness_command_address" not in item


def test_sint_feedback_does_not_limit_separate_byte_command():
    fields = BASE | {
        "brightness_state_address": "DB1,SINT8",
        "brightness_command_address": "DB1,B1",
        "value_conversions": {
            "brightness": {
                "type": "expression",
                "read_expression": "value * 2.55",
                "write_expression": "value",
            }
        },
    }
    item, errors = build_entity_item("lights", fields, options={})
    assert not errors
    assert item["value_conversions"] == fields["value_conversions"]


def test_light_ignores_inactive_availability_address():
    fields = BASE | {
        "availability_mode": "connection",
        "availability_address": "DB1,X2.0",
    }
    item, errors = build_entity_item("lights", fields, options={})
    assert not errors
    assert "availability_address" not in item


@pytest.mark.parametrize("base", [DIMMER, BASE])
@pytest.mark.parametrize(
    "field", ["brightness_state_address", "brightness_command_address"]
)
def test_sint_brightness_needs_a_conversion_that_fits(base, field):
    fields = base | {field: "DB1,SINT8"}
    assert build_entity_item("lights", fields, options={}) == (
        None,
        {"base": "invalid_light_brightness_range"},
    )
    scale = {
        "type": "linear_scale",
        "plc_min": 0,
        "plc_max": 128,
        "ha_min": 0,
        "ha_max": 255,
        "clamp": True,
    }
    fields["value_conversions"] = {"brightness": scale}
    assert build_entity_item("lights", fields, options={}) == (
        None,
        {"base": "invalid_light_brightness_range"},
    )
    for maximum in (100, 127):
        scale["plc_max"] = maximum
        item, errors = build_entity_item("lights", fields, options={})
        assert not errors
        assert item["value_conversions"]["brightness"] == scale
