from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    AVAILABILITY_MODE_ALWAYS,
    AVAILABILITY_MODE_BIT,
    AVAILABILITY_MODE_CONNECTION,
    CONF_AVAILABILITY_ADDRESS,
    CONF_AVAILABILITY_MODE,
    CONF_UID,
    SYNC_COMMAND_SETTLE_TIME,
)
from .plc.address import normalize_address
from .restore import S7StoredData, decode_values, encode_values

if TYPE_CHECKING:
    from .coordinator import S7Coordinator

_LOGGER = logging.getLogger(__name__)


async def async_configure_entity_availability(
    entities: list[S7BaseEntity], items: list[dict[str, Any]]
) -> None:
    """Apply availability options to constructed user entities by permanent UID."""
    by_uid = {item.get(CONF_UID): item for item in items}
    for entity in entities:
        item = by_uid.get(entity._attr_unique_id)
        if item is not None:
            await entity.async_configure_availability(item, item.get("scan_interval"))


class S7BaseEntity(CoordinatorEntity, RestoreEntity):
    """Base entity for the S7 PLC integration."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _address_attr_name: str = "s7_address"
    _restore_topic_suffixes: tuple[str, ...] = ()
    _live_config_fields = frozenset({"area"})
    _live_device_class_type = None

    def __init__(
        self,
        coordinator: S7Coordinator,
        *,
        name: str | None = None,
        unique_id: str,
        device_info: DeviceInfo,
        topic: str | None = None,
        address: str | None = None,
        suggested_area_id: str | None = None,
    ) -> None:
        """Initialize S7 base entity.

        Args:
            coordinator: S7 coordinator instance
            name: Optional entity name
            unique_id: Unique identifier for the entity
            device_info: Device information for entity grouping
            topic: Optional topic name for data lookup
            address: Optional PLC address string
            suggested_area_id: Optional area ID suggestion for the entity
        """
        super().__init__(coordinator)
        if name is not None:
            self._attr_name = name
        self._attr_unique_id = unique_id
        self._attr_device_info = device_info
        self._topic = topic
        self._address = address
        self._availability_mode = AVAILABILITY_MODE_CONNECTION
        self._availability_topic: str | None = None
        self._restore_config: str | None = None
        self._restored_values: dict[str, Any] = {}
        if suggested_area_id:
            self._attr_suggested_area_id = suggested_area_id

    @property
    def _restorable_topics(self) -> set[str]:
        """Return this entity's read channels, excluding availability bits."""
        if self._topic is None:
            return set()
        return {self._topic} | {
            f"{self._topic}:{suffix}" for suffix in self._restore_topic_suffixes
        }

    @property
    def _restore_topic_aliases(self) -> dict[str, str]:
        """Map legacy saved channel names to their current entity-owned names."""
        return {}

    @property
    def _state_data(self) -> dict[str, Any]:
        """Use restored values only for display until real readings arrive.

        Never seed coordinator data or read revisions: control and sync code
        must be able to distinguish real PLC feedback from saved values.
        """
        live = self.coordinator.data or {}
        if (
            self._availability_mode != AVAILABILITY_MODE_ALWAYS
            or not self._has_restored_feedback
        ):
            return live
        return self._restored_values | live

    @property
    def _has_restored_feedback(self) -> bool:
        """Whether any saved channel is still waiting for its first PLC read."""
        if not self._restored_values:
            return False
        live = self.coordinator.data or {}
        return any(topic not in live for topic in self._restored_values)

    @property
    def _local_restore_state(self) -> dict[str, Any]:
        """Additional entity-owned state, without pending commands or timers."""
        return {}

    def _restore_local_state(self, state: dict[str, Any]) -> None:
        """Restore additional entity-owned state, if supported."""

    @property
    def extra_restore_state_data(self) -> S7StoredData | None:
        if self._availability_mode != AVAILABILITY_MODE_ALWAYS:
            return None
        data = self._state_data
        return S7StoredData(
            {
                "version": 1,
                "unique_id": self._attr_unique_id,
                "config": self._restore_config,
                "values": encode_values(
                    {
                        topic: data[topic]
                        for topic in self._restorable_topics
                        if topic in data
                    }
                ),
                "local_state": self._local_restore_state,
            }
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        entities = self.coordinator.config_entities
        entities[self._attr_unique_id] = self

        def unregister() -> None:
            if entities.get(self._attr_unique_id) is self:
                entities.pop(self._attr_unique_id)

        self.async_on_remove(unregister)
        if self._availability_mode != AVAILABILITY_MODE_ALWAYS:
            return
        stored = await self.async_get_last_extra_data()
        if stored is None:
            return
        data = stored.as_dict()
        if (
            data.get("version") != 1
            or data.get("unique_id") != self._attr_unique_id
            or data.get("config") != self._restore_config
        ):
            return
        aliases = self._restore_topic_aliases
        self._restored_values = {
            aliases.get(topic, topic): value
            for topic, value in decode_values(data.get("values")).items()
            if aliases.get(topic, topic) in self._restorable_topics
        }
        if isinstance(local_state := data.get("local_state"), dict):
            self._restore_local_state(local_state)

    async def _ensure_connected(self) -> None:
        """Ensure PLC connection is active before command execution.

        Raises:
            HomeAssistantError: If PLC is not connected
        """
        if not self.coordinator.is_connected():
            raise HomeAssistantError("PLC not connected: cannot execute command.")
        if self._has_restored_feedback:
            raise HomeAssistantError(
                "Waiting for fresh PLC feedback: cannot execute command."
            )

    @property
    def available(self) -> bool:
        if self._availability_mode == AVAILABILITY_MODE_ALWAYS:
            return True
        if not self.coordinator.is_connected():
            return False
        if not self._entity_data_available():
            return False
        if self._availability_mode == AVAILABILITY_MODE_BIT:
            return self._availability_bit_value() is True
        return True

    def _entity_data_available(self) -> bool:
        """Return whether all normal state data required by this entity is valid."""
        if self._topic is None:
            return True
        data = self.coordinator.data or {}
        return (self._topic in data) and (data[self._topic] is not None)

    def _availability_bit_value(self) -> Any:
        if self._availability_topic is None:
            return None
        return (self.coordinator.data or {}).get(self._availability_topic)

    async def async_configure_availability(
        self, item: dict[str, Any], scan_interval: float | None = None
    ) -> None:
        """Apply an entity policy and register its optional internal BIT topic."""
        self._availability_mode = item.get(
            CONF_AVAILABILITY_MODE, AVAILABILITY_MODE_CONNECTION
        )
        self._restore_config = self._config_signature(item)
        address = item.get(CONF_AVAILABILITY_ADDRESS)
        if self._availability_mode == AVAILABILITY_MODE_BIT and address:
            # UID is permanent, unlike an entity's position in the options list.
            self._availability_topic = f"availability:{item[CONF_UID]}"
            await self.coordinator.add_item(
                self._availability_topic, address, scan_interval
            )

    def _config_signature(self, item: dict[str, Any]) -> str:
        """Do not reuse restored values after incompatible configuration changes."""
        device_info = self._attr_device_info
        # DeviceInfo was a TypedDict before Home Assistant 2026.11.
        identifiers = (
            device_info.get("identifiers", ())
            if isinstance(device_info, dict)
            else device_info.identifiers
        )
        identity = {
            "type": type(self).__name__,
            "device": sorted(identifiers),
            "item": item,
        }
        return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()

    def prepare_live_config(self, item: dict, changed: set[str]) -> dict | None:
        """Prepare attributes without side effects; None requests a full reload."""
        if not changed <= self._live_config_fields:
            return None
        attributes = {"_restore_config": self._config_signature(item)}
        if "device_class" in changed and self._live_device_class_type is not None:
            value = item.get("device_class")
            attributes["_attr_device_class"] = (
                self._live_device_class_type(value) if value else None
            )
        return attributes

    def apply_live_config(self, attributes: dict, *, conversion_changed: bool) -> None:
        """Publish configuration changes without running command-sync hooks."""
        for name, value in attributes.items():
            setattr(self, name, value)
        if "_attr_native_unit_of_measurement" in attributes and self.registry_entry:
            # Re-evaluate HA's display-unit preferences against the new metadata.
            # The public lifecycle callback also updates sensor display precision.
            self.async_registry_entry_updated()
        if conversion_changed:
            self._restored_values.clear()
        super().async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return entity state attributes including S7-specific info."""
        attrs: dict[str, Any] = {}
        if self._address:
            attrs[self._address_attr_name] = self._address.upper()
        if self._topic:
            interval = self.coordinator.get_scan_interval(self._topic)
            attrs["scan_interval"] = f"{interval} s"
            precision = self.coordinator.get_real_precision(self._topic)
            if precision is not None:
                attrs["real_precision"] = precision
            invert_state = getattr(self, "_invert_state", None)
            if invert_state is not None:
                attrs["invert_state"] = invert_state
        return attrs


class S7SyncEntity(S7BaseEntity):
    """Base class for entities that synchronize PLC state to a command address."""

    _address_attr_name = "s7_state_address"

    def _initialize_sync(
        self,
        state_address: str | None,
        command_address: str | None,
        sync_state: bool,
    ) -> None:
        """Initialize synchronization without imposing a value type on subclasses."""
        self._command_address = command_address
        self._sync_state = bool(
            sync_state
            and command_address
            and normalize_address(state_address) != normalize_address(command_address)
        )
        self._last_state: Any = None
        self._pending_command: Any = None
        self._pending_command_time: float | None = None
        self._external_candidate: Any = None
        self._external_candidate_revision: int | None = None
        self._external_candidate_count = 0
        self._pending_command_revision: int | None = None
        self._rejection_candidate: Any = None
        self._rejection_candidate_revision: int | None = None
        self._rejection_candidate_count = 0

    def _clear_external_candidate(self) -> None:
        """Discard unconfirmed external feedback."""
        self._external_candidate = None
        self._external_candidate_revision = None
        self._external_candidate_count = 0

    def _clear_rejection_candidate(self) -> None:
        """Discard unconfirmed feedback rejecting a pending command."""
        self._rejection_candidate = None
        self._rejection_candidate_revision = None
        self._rejection_candidate_count = 0

    def _set_pending_command(self, value: Any) -> None:
        """Track a new HA command and discard mismatch evidence for an older one."""
        self._clear_external_candidate()
        self._clear_rejection_candidate()
        self._pending_command = value
        self._pending_command_time = time.monotonic()
        self._pending_command_revision = self._state_topic_revision()

    def _mark_pending_command_written(self) -> None:
        """Start a full settle window after the command write has completed."""
        if self._pending_command is not None:
            self._pending_command_time = time.monotonic()
            self._pending_command_revision = self._state_topic_revision()
            self._clear_rejection_candidate()

    def _clear_pending_command(self) -> None:
        """Clear a completed command and its mismatch evidence."""
        self._pending_command = None
        self._pending_command_time = None
        self._pending_command_revision = None
        self._clear_rejection_candidate()
        self._clear_external_candidate()

    def _state_topic_revision(self) -> int:
        """Return the revision of the entity's state topic."""
        assert self._topic is not None
        return self.coordinator.get_topic_read_revision(self._topic)

    def _sync_value(self) -> Any:
        """Return the valid, canonical value to track, or None when unavailable."""
        raise NotImplementedError

    def _sync_payload(self, value: Any) -> Any:
        """Convert a canonical state value to its command-address representation."""
        return value

    @callback
    def async_write_ha_state(self) -> None:
        """Write HA state and synchronize external PLC changes safely."""
        new_state = self._sync_value()
        entity_name = getattr(self, "entity_id", self._attr_unique_id)
        force_ha_update = False
        previous_state = self._last_state
        rejected_command = False
        state_revision = self._state_topic_revision()

        if self._last_state is None and new_state is not None:
            self._last_state = new_state
            _LOGGER.debug("%s: Initial state from PLC: %s", entity_name, new_state)
            super().async_write_ha_state()
            return

        if (
            self._sync_state
            and new_state is not None
            and self.coordinator.is_connected()
        ):
            if self._pending_command is not None:
                assert self._pending_command_revision is not None
                revision_is_fresh = state_revision > self._pending_command_revision
                if new_state == self._pending_command:
                    if not revision_is_fresh:
                        return
                    _LOGGER.debug(
                        "%s: PLC confirmed command: %s", entity_name, new_state
                    )
                    self._last_state = new_state
                    self._clear_pending_command()
                    super().async_write_ha_state()
                    return
                command_age = (
                    0.0
                    if self._pending_command_time is None
                    else time.monotonic() - self._pending_command_time
                )
                if command_age < SYNC_COMMAND_SETTLE_TIME:
                    _LOGGER.debug(
                        "%s: HA command not yet confirmed: expected %s, got PLC "
                        "feedback %s after %.3fs; waiting for settle window",
                        entity_name,
                        self._pending_command,
                        new_state,
                        command_age,
                    )
                    # Do not publish a possibly stale sample over HA's command
                    # result until either confirmation or rejection is stable.
                    return
                if not revision_is_fresh:
                    _LOGGER.debug(
                        "%s: HA command settle window expired, but state feedback "
                        "revision %s predates the command; waiting for a fresh read",
                        entity_name,
                        state_revision,
                    )
                    return
                if self._rejection_candidate != new_state:
                    self._rejection_candidate = new_state
                    self._rejection_candidate_revision = state_revision
                    self._rejection_candidate_count = 1
                    return
                if self._rejection_candidate_revision == state_revision:
                    return
                assert self._rejection_candidate_revision is not None
                if state_revision < self._rejection_candidate_revision:
                    return
                self._rejection_candidate_revision = state_revision
                self._rejection_candidate_count += 1
                if self._rejection_candidate_count < 2:
                    return
                _LOGGER.debug(
                    "%s: HA command not confirmed: expected %s, got PLC feedback "
                    "%s; realigning command address",
                    entity_name,
                    self._pending_command,
                    new_state,
                )
                self._clear_pending_command()
                # The feedback is authoritative.  This is deliberately handled
                # independently of _last_state: when a command is rejected the
                # PLC often keeps reporting the state HA had already seen.
                self._last_state = new_state
                force_ha_update = True
                rejected_command = True
                should_sync = True
            else:
                should_sync = False
                if new_state == self._last_state:
                    self._clear_external_candidate()
                elif self._external_candidate != new_state:
                    self._external_candidate = new_state
                    self._external_candidate_revision = state_revision
                    self._external_candidate_count = 1
                    _LOGGER.debug(
                        "%s: External change candidate: %s -> %s",
                        entity_name,
                        self._last_state,
                        new_state,
                    )
                    return
                elif (
                    self._external_candidate_revision is not None
                    and state_revision > self._external_candidate_revision
                ):
                    self._external_candidate_revision = state_revision
                    self._external_candidate_count += 1
                    if self._external_candidate_count >= 2:
                        should_sync = True
                        self._clear_external_candidate()
                if not should_sync and new_state != self._last_state:
                    # Repeated HA state writes for one coordinator sample cannot
                    # turn a candidate into accepted PLC feedback.
                    return

            if should_sync:
                if not rejected_command:
                    _LOGGER.debug(
                        "%s: External change detected: %s -> %s, "
                        "syncing command address",
                        entity_name,
                        previous_state,
                        new_state,
                    )
                self._last_state = new_state
                sync_reason = (
                    "rejected HA command" if rejected_command else "external change"
                )

                async def _async_sync_command_write() -> None:
                    try:
                        await self.coordinator.write_batched(
                            self._command_address, self._sync_payload(new_state)
                        )
                    except (HomeAssistantError, TypeError, ValueError) as err:
                        _LOGGER.warning(
                            "%s: Failed to sync command address after %s: %s",
                            entity_name,
                            sync_reason,
                            err,
                        )

                self.hass.async_create_background_task(
                    _async_sync_command_write(),
                    name=f"s7plc_sync_write_{self._attr_unique_id}",
                )

        if force_ha_update:
            # HA's frontend may optimistically display the requested value. If
            # the real value did not change, Entity would normally suppress the
            # identical state event, so force exactly this corrective update.
            previous_force_update = getattr(self, "_attr_force_update", False)
            self._attr_force_update = True
            try:
                super().async_write_ha_state()
            finally:
                self._attr_force_update = previous_force_update
            return

        super().async_write_ha_state()


class S7BoolSyncEntity(S7SyncEntity):
    """Boolean entity using the shared synchronization state machine."""

    _address_attr_name = "s7_state_address"

    def __init__(
        self,
        coordinator: S7Coordinator,
        *,
        name: str | None = None,
        unique_id: str,
        device_info: DeviceInfo,
        topic: str,
        state_address: str | None,
        command_address: str,
        sync_state: bool,
        pulse_command: bool = False,
        pulse_duration: float = 0.5,
        single_fire_command: bool = False,
        suggested_area_id: str | None = None,
        off_command_address: str | None = None,
    ) -> None:
        """Initialize boolean sync entity.

        Args:
            coordinator: S7 coordinator instance
            name: Optional entity name
            unique_id: Unique identifier for the entity
            device_info: Device information for entity grouping
            topic: Topic name for state data lookup
            state_address: PLC address to read state from
            command_address: PLC address to write commands to
            sync_state: Whether to sync state changes back to PLC
            pulse_command: Whether to send pulse instead of on/off commands
            pulse_duration: Duration of pulse in seconds
            single_fire_command: Write True once; the PLC resets the command bit
            off_command_address: Optional separate OFF output for pulse commands
            suggested_area_id: Optional area ID suggestion for the entity
        """
        super().__init__(
            coordinator,
            name=name,
            unique_id=unique_id,
            device_info=device_info,
            topic=topic,
            address=state_address,
            suggested_area_id=suggested_area_id,
        )
        self._off_command_address = off_command_address
        self._dual_pulse_lock = asyncio.Lock()
        self._dual_pulse_task: asyncio.Task | None = None
        self._dual_pulse_removing = False
        self._dual_pulse_reset_address: str | None = None
        self._optimistic_state: bool | None = None
        self._attr_assumed_state = bool(off_command_address and not state_address)
        self._single_fire_command = single_fire_command
        self._pulse_command = bool(pulse_command or off_command_address)
        self._pulse_duration = pulse_duration
        # Command modes do not synchronize PLC feedback back to the command bit.
        # Sync requires different state/command addresses to be useful.
        self._initialize_sync(
            state_address,
            command_address,
            sync_state
            and not (pulse_command or single_fire_command or off_command_address),
        )

    @property
    def is_on(self) -> bool | None:
        if self._attr_assumed_state:
            return self._optimistic_state
        val = self._state_data.get(self._topic)
        return None if val is None else bool(val)

    def _entity_data_available(self) -> bool:
        return self._attr_assumed_state or super()._entity_data_available()

    @property
    def _restorable_topics(self) -> set[str]:
        topics = super()._restorable_topics
        if self._attr_assumed_state:
            topics.discard(self._topic)
        return topics

    def _sync_value(self) -> bool | None:
        # Restored display state must never become synchronization feedback.
        val = (self.coordinator.data or {}).get(self._topic)
        return None if val is None else bool(val)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return entity state attributes with command/state address info."""
        attrs = super().extra_state_attributes
        if self._command_address:
            attrs["s7_command_address"] = self._command_address.upper()
        if self._off_command_address:
            attrs["s7_off_command_address"] = self._off_command_address.upper()
        if self._pulse_command:
            attrs.update(
                {
                    "pulse_command": self._pulse_command,
                    "pulse_duration": self._pulse_duration,
                }
            )
        if self._single_fire_command:
            attrs["single_fire_command"] = True
        if self._sync_state:
            attrs["sync_state"] = True
        return attrs

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on by writing True to PLC.

        Pulse and single-fire modes send a guarded toggle command instead.

        Raises:
            HomeAssistantError: If write fails or PLC not connected
        """
        if self._off_command_address:
            await self._async_dual_pulse(self._command_address, True)
        elif self._pulse_command or self._single_fire_command:
            if not self.is_on:
                await self._async_pulse()
        else:
            await self._ensure_connected()
            self._set_pending_command(True)
            try:
                await self.coordinator.write_batched(self._command_address, True)
            except HomeAssistantError:
                self._clear_pending_command()
                raise
            self._mark_pending_command_written()
            await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off by writing False to PLC.

        Pulse and single-fire modes send a guarded toggle command instead.

        Raises:
            HomeAssistantError: If write fails or PLC not connected
        """
        if self._off_command_address:
            await self._async_dual_pulse(self._off_command_address, False)
        elif self._pulse_command or self._single_fire_command:
            if self.is_on:
                await self._async_pulse()
        else:
            await self._ensure_connected()
            self._set_pending_command(False)
            try:
                await self.coordinator.write_batched(self._command_address, False)
            except HomeAssistantError:
                self._clear_pending_command()
                raise
            self._mark_pending_command_written()
            await self.coordinator.async_request_refresh()

    async def _async_dual_pulse(self, address: str, state: bool) -> None:
        """Serialize explicit SET/RESET requests, including cancellation cleanup.

        Unlike toggle commands, these must not be suppressed by stale feedback.
        The owned task finishes its pulse/reset before the lock is released,
        even if the service caller is cancelled repeatedly.
        """
        async with self._dual_pulse_lock:
            if self._dual_pulse_removing:
                raise HomeAssistantError(
                    "Entity is being removed: cannot execute command."
                )
            await self._ensure_connected()
            task = asyncio.create_task(self._async_run_dual_pulse(address, state))
            self._dual_pulse_task = task
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                while not task.done():
                    try:
                        await asyncio.shield(task)
                    except asyncio.CancelledError:
                        continue
                    except Exception:
                        break
                if not task.cancelled() and (error := task.exception()) is not None:
                    _LOGGER.error(
                        "Dual-output pulse failed during cancellation: %s", error
                    )
                raise
            finally:
                self._dual_pulse_task = None
            await self.coordinator.async_request_refresh()

    async def async_will_remove_from_hass(self) -> None:
        """Finish an active pulse before unload disconnects the PLC transport."""
        self._dual_pulse_removing = True
        if (task := self._dual_pulse_task) is not None:
            try:
                await asyncio.shield(task)
            except Exception as err:
                _LOGGER.error("Dual-output pulse failed during entity removal: %s", err)
        await super().async_will_remove_from_hass()

    async def _async_write_pulse_output(self, address: str, value: bool) -> None:
        """Bypass batching so pulse edges cannot be coalesced or reordered."""
        if not await self.coordinator.write(address, value):
            raise HomeAssistantError(f"S7 PLC pulse write failed for {address}")

    async def _async_reset_dual_output(self) -> None:
        """Retain failed resets and retry them before admitting another pulse."""
        if self._dual_pulse_reset_address is None:
            return
        address = self._dual_pulse_reset_address
        try:
            await self._async_write_pulse_output(address, False)
        except BaseException:
            _LOGGER.error("Failed to release dual-pulse output %s", address)
            raise
        self._dual_pulse_reset_address = None

    async def _async_run_dual_pulse(self, address: str, state: bool) -> None:
        try:
            await self._async_reset_dual_output()
            # A failed write acknowledgement does not prove the output stayed low.
            self._dual_pulse_reset_address = address
            try:
                await self._async_write_pulse_output(address, True)
                await asyncio.sleep(self._pulse_duration)
            except BaseException:
                try:
                    await self._async_reset_dual_output()
                except Exception:
                    pass  # Logged above; preserve the activation/cancellation error.
                raise
            else:
                await self._async_reset_dual_output()
        except BaseException:
            self._optimistic_state = None
            if self._attr_assumed_state:
                self.async_write_ha_state()
            raise
        if self._attr_assumed_state:
            self._optimistic_state = state
            self.async_write_ha_state()

    async def _async_pulse(self) -> None:
        """Send a command, resetting it only for timed pulse mode.

        Raises:
            HomeAssistantError: If write fails or PLC not connected
        """
        await self._ensure_connected()
        await self.coordinator.write_batched(self._command_address, True)
        if not self._single_fire_command:
            await asyncio.sleep(self._pulse_duration)
            await self.coordinator.write_batched(self._command_address, False)
        await self.coordinator.async_request_refresh()
