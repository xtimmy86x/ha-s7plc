"""PLC clock values for the Home Assistant time platform."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.const import CONF_NAME
from homeassistant.exceptions import HomeAssistantError

from .const import (
    CONF_ADDRESS,
    CONF_AREA,
    CONF_COMMAND_ADDRESS,
    CONF_SCAN_INTERVAL,
    CONF_TIMES,
    CONF_UID,
)
from .entity import S7BaseEntity, async_configure_entity_availability
from .helpers import default_entity_name, get_coordinator_and_device_info
from .plc.address import DataType, parse_tag
from .value_conversion import ValueConversionError, decode_logo_time, encode_logo_time


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    """Register time entities with the existing PLC polling coordinator."""
    coordinator, device_info, _ = get_coordinator_and_device_info(entry)
    items = entry.options.get(CONF_TIMES, [])
    entities = []
    for item in items:
        address = item[CONF_ADDRESS]
        topic = f"time:{address}"
        await coordinator.add_item(topic, address, item.get(CONF_SCAN_INTERVAL), None)
        entities.append(S7Time(coordinator, device_info, topic, item))
    await async_configure_entity_availability(entities, items)
    if entities:
        async_add_entities(entities)
        await coordinator.async_request_refresh()


class S7Time(S7BaseEntity, TimeEntity):
    """Expose a Siemens TOD or a LOGO! BCD WORD as a local clock time."""

    _address_attr_name = "s7_state_address"

    def __init__(self, coordinator, device_info, topic, item):
        address = item[CONF_ADDRESS]
        super().__init__(
            coordinator,
            name=item.get(CONF_NAME) or default_entity_name(address),
            unique_id=item[CONF_UID],
            device_info=device_info,
            topic=topic,
            address=address,
            suggested_area_id=item.get(CONF_AREA),
        )
        self._command_address = item.get(CONF_COMMAND_ADDRESS) or address
        self._bcd = parse_tag(address).data_type == DataType.WORD

    @property
    def native_value(self) -> time | None:
        """Show only valid PLC feedback, including midnight."""
        value = self._state_data.get(self._topic)
        if not self._bcd:
            return value if isinstance(value, time) else None
        if value is None:
            return None
        try:
            return time(*divmod(decode_logo_time(value), 100))
        except ValueConversionError:
            return None

    @property
    def extra_state_attributes(self):
        attrs = super().extra_state_attributes
        attrs["s7_command_address"] = self._command_address.upper()
        attrs["s7_time_format"] = "logo_bcd" if self._bcd else "tod"
        return attrs

    async def async_set_value(self, value: time) -> None:
        """Write through the shared queue and wait for PLC feedback."""
        await self._ensure_connected()
        if value.tzinfo is not None or value.microsecond % 1000:
            raise HomeAssistantError("Expected a local time with millisecond precision")
        if self._bcd and (value.second or value.microsecond):
            raise HomeAssistantError("LOGO! BCD times require whole minutes")
        payload = encode_logo_time(value.isoformat()) if self._bcd else value
        await self.coordinator.write_batched(self._command_address, payload)
        await self.coordinator.async_request_refresh()
