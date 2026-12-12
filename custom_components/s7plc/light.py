from __future__ import annotations

import logging
import math
from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo

from .const import (
    CONF_AREA,
    CONF_BRIGHTNESS_COMMAND_ADDRESS,
    CONF_BRIGHTNESS_STATE_ADDRESS,
    CONF_COLOR_SCALE,
    CONF_COMMAND_ADDRESS,
    CONF_LIGHTS,
    CONF_OFF_COMMAND_ADDRESS,
    CONF_PULSE_COMMAND,
    CONF_PULSE_DURATION,
    CONF_SCAN_INTERVAL,
    CONF_SINGLE_FIRE_COMMAND,
    CONF_STATE_ADDRESS,
    CONF_SYNC_STATE,
    CONF_UID,
    DEFAULT_PULSE_DURATION,
    LIGHT_COLOR_CHANNELS,
)
from .entity import S7BoolSyncEntity, async_configure_entity_availability
from .helpers import default_entity_name, get_coordinator_and_device_info
from .plc.address import get_numeric_limits
from .value_conversion import (
    ConversionContext,
    ValueConversionError,
    convert_from_plc,
    convert_to_plc,
    normalize_value_conversion,
)

PARALLEL_UPDATES = 1

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
):
    coord, device_info, _ = get_coordinator_and_device_info(entry)

    entities = []
    for item in entry.options.get(CONF_LIGHTS, []):
        state_address = item.get(CONF_STATE_ADDRESS)
        off_command_address = item.get(CONF_OFF_COMMAND_ADDRESS)
        if not state_address and not (
            off_command_address and item.get(CONF_COMMAND_ADDRESS)
        ):
            continue

        command_address = item.get(CONF_COMMAND_ADDRESS, state_address)
        sync_state = bool(item.get(CONF_SYNC_STATE, False))
        pulse_command = bool(item.get(CONF_PULSE_COMMAND, False))
        single_fire_command = bool(item.get(CONF_SINGLE_FIRE_COMMAND, False))
        pulse_duration = item.get(CONF_PULSE_DURATION, DEFAULT_PULSE_DURATION)

        brightness_conversion = normalize_value_conversion(item, "brightness")
        brightness_state_address = item.get(CONF_BRIGHTNESS_STATE_ADDRESS)
        brightness_command_address = item.get(
            CONF_BRIGHTNESS_COMMAND_ADDRESS, brightness_state_address
        )

        name = item.get(CONF_NAME) or default_entity_name(
            state_address or command_address
        )
        area = item.get(CONF_AREA)
        scan_interval = item.get(CONF_SCAN_INTERVAL)

        topic = f"light:{state_address or item[CONF_UID]}"
        unique_id = item[CONF_UID]

        # Command-only entities have no boolean PLC read topic.
        if state_address:
            await coord.add_item(topic, state_address, scan_interval)

        # If dimmer, also register the brightness topic
        is_dimmer = brightness_state_address is not None
        if is_dimmer:
            await coord.add_item(
                f"{topic}:brightness", brightness_state_address, scan_interval
            )

        color_commands = {}
        for channel in LIGHT_COLOR_CHANNELS:
            if command := item.get(f"{channel}_command_address"):
                color_commands[channel] = command
                feedback = item.get(f"{channel}_state_address") or command
                await coord.add_item(f"{topic}:{channel}", feedback, scan_interval)

        entities.append(
            S7Light(
                coord,
                name,
                unique_id,
                device_info,
                topic,
                state_address,
                command_address,
                sync_state,
                pulse_command,
                pulse_duration,
                brightness_state_address,
                brightness_command_address,
                area,
                brightness_conversion,
                single_fire_command=single_fire_command,
                off_command_address=off_command_address,
                color_commands=color_commands,
                color_scale=item.get(CONF_COLOR_SCALE, 255),
            )
        )

    if entities:
        await async_configure_entity_availability(
            entities, entry.options.get(CONF_LIGHTS, [])
        )
        async_add_entities(entities)
        await coord.async_request_refresh()


class S7Light(S7BoolSyncEntity, LightEntity):
    """PLC light with boolean power, optional master brightness and RGB(W) channels."""

    def __init__(
        self,
        coordinator,
        name: str,
        unique_id: str,
        device_info: DeviceInfo,
        topic: str,
        state_address: str | None,
        command_address: str,
        sync_state: bool = False,
        pulse_command: bool = False,
        pulse_duration: float = DEFAULT_PULSE_DURATION,
        brightness_state_address: str | None = None,
        brightness_command_address: str | None = None,
        suggested_area_id: str | None = None,
        brightness_conversion: dict | None = None,
        single_fire_command: bool = False,
        off_command_address: str | None = None,
        color_commands: dict[str, str] | None = None,
        color_scale: int = 255,
    ):
        super().__init__(
            coordinator,
            name=name,
            unique_id=unique_id,
            device_info=device_info,
            topic=topic,
            state_address=state_address,
            command_address=command_address,
            sync_state=sync_state,
            pulse_command=pulse_command,
            single_fire_command=single_fire_command,
            off_command_address=off_command_address,
            pulse_duration=pulse_duration,
            suggested_area_id=suggested_area_id,
        )
        self._brightness_conversion = brightness_conversion
        self._brightness_read_context = (
            ConversionContext.from_address(
                "brightness", brightness_state_address, "read"
            )
            if brightness_state_address
            else None
        )
        self._brightness_write_context = (
            ConversionContext.from_address(
                "brightness",
                brightness_command_address or brightness_state_address,
                "write",
            )
            if (brightness_command_address or brightness_state_address)
            else None
        )
        self._brightness_state_address = brightness_state_address
        self._brightness_command_address = (
            brightness_command_address or brightness_state_address
        )

        self._color_commands = color_commands or {}
        self._color_scale = color_scale
        self._restore_topic_suffixes = ("brightness", *self._color_commands)
        if self._color_commands:
            mode = ColorMode.RGBW if "white" in self._color_commands else ColorMode.RGB
        else:
            mode = ColorMode.BRIGHTNESS if self._is_dimmer else ColorMode.ONOFF
        self._attr_color_mode = mode
        self._attr_supported_color_modes = {mode}

    # ------------------------------------------------------------------
    # Mode helpers
    # ------------------------------------------------------------------

    @property
    def _is_dimmer(self) -> bool:
        return self._brightness_state_address is not None

    @property
    def color_mode(self) -> ColorMode | None:
        return self._attr_color_mode

    # ------------------------------------------------------------------
    # Availability (extends parent with brightness topic check)
    # ------------------------------------------------------------------

    def _entity_data_available(self) -> bool:
        if not super()._entity_data_available():
            return False
        if self._is_dimmer:
            data = self.coordinator.data or {}
            bri_key = f"{self._topic}:brightness"
            if bri_key not in data or data[bri_key] is None:
                return False
        return (
            not self._color_commands
            or self._read_color(self.coordinator.data or {}) is not None
        )

    def _read_color(self, data: dict) -> tuple[int, ...] | None:
        components = []
        for channel in self._color_commands:
            value = data.get(f"{self._topic}:{channel}")
            if type(value) not in (int, float) or not math.isfinite(value):
                return None
            value = max(0, min(self._color_scale, value))
            components.append(round(value * 255 / self._color_scale))
        return tuple(components)

    @property
    def rgb_color(self):
        if self.color_mode == ColorMode.RGB:
            return self._read_color(self._state_data)
        return None

    @property
    def rgbw_color(self):
        if self.color_mode == ColorMode.RGBW:
            return self._read_color(self._state_data)
        return None

    # ------------------------------------------------------------------
    # Brightness helpers (dimmer mode)
    # ------------------------------------------------------------------

    def _plc_to_ha_brightness(self, plc_value: int | float) -> int:
        """Convert PLC brightness value to HA 0-255 range."""
        if self._brightness_conversion and self._brightness_read_context:
            value = convert_from_plc(
                plc_value, self._brightness_conversion, self._brightness_read_context
            )
            return max(0, min(255, round(value)))
        if not isinstance(plc_value, (int, float)) or not math.isfinite(plc_value):
            raise ValueConversionError("brightness must be a finite numeric value")
        return max(0, min(255, round(plc_value)))

    def _ha_to_plc_brightness(self, ha_brightness: int) -> int | float:
        """Convert HA 0-255 brightness to PLC value range."""
        # HA normally supplies this range, but this boundary is deliberately
        # defensive so no converter ever receives a different logical domain.
        ha_brightness = max(0, min(255, ha_brightness))
        if self._brightness_conversion and self._brightness_write_context:
            return convert_to_plc(
                ha_brightness,
                self._brightness_conversion,
                self._brightness_write_context,
            )
        if not isinstance(ha_brightness, (int, float)) or not math.isfinite(
            ha_brightness
        ):
            raise ValueConversionError("brightness must be a finite numeric value")
        level = round(ha_brightness)
        # Older configurations can have an unscaled signed byte. Reject an
        # overflow before sending any of the associated color or power writes.
        if self._brightness_write_context:
            limits = get_numeric_limits(self._brightness_write_context.data_type)
            if limits and not limits[0] <= level <= limits[1]:
                raise ValueConversionError(f"{level} is outside PLC limits {limits}")
        return level

    @property
    def brightness(self) -> int | None:
        """Return the current brightness (0-255) or None if not a dimmer."""
        if not self._is_dimmer:
            return None
        data = self._state_data
        value = data.get(f"{self._topic}:brightness")
        if value is None:
            return None
        try:
            return self._plc_to_ha_brightness(value)
        except (ValueConversionError, TypeError, ValueError):
            _LOGGER.warning("Ignoring invalid PLC brightness value %r", value)
            return None

    # ------------------------------------------------------------------
    # State attributes (extends parent with brightness info)
    # ------------------------------------------------------------------

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs = super().extra_state_attributes
        if self._is_dimmer:
            attrs["s7_brightness_state_address"] = (
                self._brightness_state_address.upper()
            )
            attrs["s7_brightness_command_address"] = (
                self._brightness_command_address.upper()
            )
        return attrs

    # ------------------------------------------------------------------
    # Turn on (extends parent with optional brightness write)
    # ------------------------------------------------------------------

    async def async_turn_on(self, **kwargs: Any) -> None:
        components = (
            kwargs.get(f"{self.color_mode}_color") if self._color_commands else None
        )
        has_brightness = self._is_dimmer and "brightness" in kwargs
        if components is not None or has_brightness:
            await self._ensure_connected()
        writes = []
        if components is not None:
            for address, component in zip(
                self._color_commands.values(), components, strict=True
            ):
                writes.append((address, component * self._color_scale / 255))
        if has_brightness:
            try:
                plc_value = self._ha_to_plc_brightness(kwargs["brightness"])
            except (ValueConversionError, TypeError, ValueError) as err:
                raise HomeAssistantError(
                    f"Cannot write brightness for light {self.name}: {err}"
                ) from err
            writes.append((self._brightness_command_address, plc_value))

        if writes:
            if len(writes) == 1:
                await self.coordinator.write_batched(*writes[0])
            else:
                results = await self.coordinator.write_multi(writes)
                if failed := [
                    address for address, _ in writes if not results.get(address)
                ]:
                    raise HomeAssistantError(
                        f"PLC light write failed for {', '.join(failed)}"
                    )
            # A guarded toggle already ON skips the parent's write and refresh.
            if (
                self._color_commands
                and not self._off_command_address
                and (self._pulse_command or self._single_fire_command)
                and self.is_on
            ):
                await self.coordinator.async_request_refresh()
                return
        # Delegate boolean on/off + sync/pulse + refresh to parent
        await super().async_turn_on(**kwargs)

    # async_turn_off — inherited from S7BoolSyncEntity
    # is_on — inherited from S7BoolSyncEntity
    # async_write_ha_state — inherited from S7BoolSyncEntity
