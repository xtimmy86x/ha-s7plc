"""Tests for sensor.py module."""

from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorStateClass,
)

from custom_components.s7plc.sensor import (
    S7MetricsSensor,
    S7Sensor,
    async_setup_entry,
)
from custom_components.s7plc.entity_metadata import (
    TOTAL_INCREASING_CLASSES, NO_MEASUREMENT_CLASSES,
)
from custom_components.s7plc.plc.address import DataType


# Note: mock_coordinator fixture is now imported from conftest.py (DummyCoordinator)
#       with _plans_str and _plans_batch attributes already initialized


@pytest.fixture
def device_info():
    """Create device info."""
    return {
        "identifiers": {("s7plc", "test-device")},
        "name": "Test Device",
        "manufacturer": "Siemens",
    }


@pytest.fixture
def sensor_factory(mock_coordinator, device_info):
    """Factory to create S7Sensor instances with canonical conversions."""

    def _create_sensor(
        name="Test Sensor",
        unique_id="test-sensor",
        topic="sensor:DB1,REAL0",
        address="DB1,REAL0",
        device_class=None,
        value_conversion: dict | None = None,
    ):
        return S7Sensor(
            mock_coordinator,
            name,
            unique_id,
            device_info,
            topic,
            address,
            device_class,
            value_conversion=value_conversion,
        )

    return _create_sensor


# ============================================================================
# S7Sensor Tests
# ============================================================================
def test_sensor_basic_initialization(sensor_factory):
    """Test basic sensor initialization."""
    sensor = sensor_factory()
    # Name is stored internally but exposed via property
    assert sensor._attr_unique_id == "test-sensor"
    assert sensor._topic == "sensor:DB1,REAL0"
    assert sensor._address == "DB1,REAL0"
    assert sensor._value_conversion is None


def test_sensor_with_multiplier_conversion(sensor_factory):
    """Test sensor with a canonical multiplier conversion."""
    sensor = sensor_factory(value_conversion={"type": "multiplier", "factor": 10.5})
    assert sensor._value_conversion == {"type": "multiplier", "factor": 10.5}



def test_sensor_with_device_class_temperature(sensor_factory):
    """Test sensor with temperature device class."""
    sensor = sensor_factory(device_class="temperature")
    assert sensor._attr_device_class == SensorDeviceClass.TEMPERATURE
    assert sensor._attr_state_class == SensorStateClass.MEASUREMENT
    # Check the class default unit
    assert sensor._attr_native_unit_of_measurement == "°C"


@pytest.mark.parametrize(
    ("seconds", "display"),
    [(0, "00:00"), (59, "00:59"), (60, "01:00"), (125, "02:05"),
     (3605, "60:05"), (65535, "1092:15"), (None, None)],
)
def test_word_duration_preserves_seconds(sensor_factory, mock_coordinator, seconds, display):
    topic = "sensor:DB1,WORD4"
    sensor = sensor_factory(address="DB1,WORD4", topic=topic, device_class="duration")
    mock_coordinator.data = {topic: seconds}
    assert sensor.native_value == seconds
    assert sensor._attr_native_unit_of_measurement == "s"
    assert sensor.extra_state_attributes.get("duration_mmss") == display


def test_sensor_with_device_class_energy(sensor_factory):
    """Test sensor with energy device class (TOTAL_INCREASING)."""
    sensor = sensor_factory(device_class="energy")
    assert sensor._attr_device_class == SensorDeviceClass.ENERGY
    assert sensor._attr_state_class == SensorStateClass.TOTAL_INCREASING


def test_sensor_with_device_class_gas(sensor_factory):
    """Test sensor with gas device class (NO_MEASUREMENT)."""
    sensor = sensor_factory(device_class="gas")
    assert sensor._attr_device_class == SensorDeviceClass.GAS
    # Gas should have no state_class
    assert sensor._attr_state_class is None


def test_sensor_with_device_class_water(sensor_factory):
    """Test sensor with water device class (NO_MEASUREMENT)."""
    sensor = sensor_factory(device_class="water")
    assert sensor._attr_device_class == SensorDeviceClass.WATER
    assert sensor._attr_state_class is None


def test_sensor_with_invalid_device_class(sensor_factory):
    """Test sensor with invalid device class."""
    sensor = sensor_factory(device_class="invalid_class")
    # Should not set device_class
    assert sensor._attr_device_class is None
    assert sensor._attr_native_unit_of_measurement is None


def test_sensor_string_type_no_device_class(sensor_factory, mock_coordinator):
    """Test that string sensors don't get device_class or state_class."""
    # Make this sensor a string type
    mock_coordinator._plans_str = {"sensor:DB1,REAL0": MagicMock()}
    
    sensor = sensor_factory(device_class="temperature")
    # String sensors should not have device_class even if specified
    assert sensor._attr_device_class is None
    assert sensor._attr_state_class is None


def test_sensor_char_type_no_device_class(sensor_factory, mock_coordinator):
    """Test that char sensors don't get device_class or state_class."""
    # Make this sensor a char type
    mock_plan = MagicMock()
    mock_plan.tag.data_type = DataType.CHAR
    mock_coordinator._plans_batch = {"sensor:DB1,REAL0": mock_plan}
    
    sensor = sensor_factory(device_class="temperature")
    # Char sensors should not have device_class even if specified
    assert sensor._attr_device_class is None
    assert sensor._attr_state_class is None


def test_sensor_native_value_no_data(sensor_factory, mock_coordinator):
    """Test native_value when no data available."""
    mock_coordinator.data = {}
    sensor = sensor_factory()
    assert sensor.native_value is None


def test_sensor_native_value_simple(sensor_factory, mock_coordinator):
    """Test native_value without a conversion."""
    mock_coordinator.data = {"sensor:DB1,REAL0": 25.5}
    sensor = sensor_factory()
    assert sensor.native_value == 25.5


def test_sensor_native_value_with_multiplier_conversion(sensor_factory, mock_coordinator):
    """Test native_value with a canonical multiplier conversion."""
    mock_coordinator.data = {"sensor:DB1,REAL0": 10.0}
    sensor = sensor_factory(value_conversion={"type": "multiplier", "factor": 2.5})
    assert sensor.native_value == 25.0


def test_sensor_native_value_boolean_unchanged(sensor_factory, mock_coordinator):
    """Test boolean native_value is unchanged by a numeric conversion."""
    mock_coordinator.data = {"sensor:DB1,REAL0": True}
    sensor = sensor_factory(value_conversion={"type": "multiplier", "factor": 2.5})
    assert sensor.native_value is True


def test_sensor_native_value_string_with_multiplier_conversion(sensor_factory, mock_coordinator):
    """Test native_value with string that can be converted to float."""
    mock_coordinator.data = {"sensor:DB1,REAL0": "15.5"}
    sensor = sensor_factory(value_conversion={"type": "multiplier", "factor": 2.0})
    assert sensor.native_value == 31.0


def test_sensor_native_value_invalid_string_with_multiplier_conversion(
    sensor_factory, mock_coordinator
):
    """Test native_value with string that cannot be converted."""
    mock_coordinator.data = {"sensor:DB1,REAL0": "not_a_number"}
    sensor = sensor_factory(value_conversion={"type": "multiplier", "factor": 2.0})
    # Should return original value without multiplying
    assert sensor.native_value == "not_a_number"


def test_sensor_extra_attributes_without_conversion(sensor_factory):
    """Test extra_state_attributes without a conversion."""
    sensor = sensor_factory()
    attrs = sensor.extra_state_attributes
    assert "s7_state_address" in attrs
    assert attrs["s7_state_address"] == "DB1,REAL0"
    assert "value_multiplier" not in attrs


def test_sensor_extra_attributes_with_conversion(sensor_factory):
    """Test extra_state_attributes with a canonical conversion."""
    sensor = sensor_factory(value_conversion={"type": "multiplier", "factor": 3.5})
    attrs = sensor.extra_state_attributes
    assert "value_multiplier" not in attrs


# ============================================================================
# Sensor linear-scale tests
# ============================================================================


def test_sensor_linear_scale_uses_only_conversion_endpoints(
    sensor_factory, mock_coordinator
):
    """Sensor conversion is defined exclusively by the canonical endpoint map."""
    mock_coordinator.data = {"sensor:DB1,REAL0": 12000.0}
    sensor = sensor_factory(
        value_conversion={
            "type": "linear_scale",
            "plc_min": 4000,
            "plc_max": 20000,
            "ha_min": 0,
            "ha_max": 100,
        }
    )
    assert sensor.native_value == pytest.approx(50.0)
    assert "min_value" not in sensor.extra_state_attributes
    assert "max_value" not in sensor.extra_state_attributes


def test_sensor_total_increasing_classes():
    """Test TOTAL_INCREASING_CLASSES set."""
    assert SensorDeviceClass.ENERGY in TOTAL_INCREASING_CLASSES
    assert SensorDeviceClass.ENERGY_STORAGE not in TOTAL_INCREASING_CLASSES


def test_sensor_no_measurement_classes():
    """Test NO_MEASUREMENT_CLASSES set."""
    assert SensorDeviceClass.GAS in NO_MEASUREMENT_CLASSES
    assert SensorDeviceClass.WATER in NO_MEASUREMENT_CLASSES
    assert SensorDeviceClass.VOLUME in NO_MEASUREMENT_CLASSES


# ============================================================================
# async_setup_entry Tests
# ============================================================================

@pytest.mark.asyncio
async def test_async_setup_entry_no_sensors():
    """Test setup with no sensors configured."""
    hass = MagicMock()
    entry = MagicMock()
    entry.options = {}
    async_add_entities = MagicMock()
    
    with patch(
        "custom_components.s7plc.sensor.get_coordinator_and_device_info"
    ) as mock_get_coord:
        mock_coord = MagicMock()
        mock_coord.async_request_refresh = AsyncMock(return_value=None)
        mock_coord.pys7_metrics = None
        mock_get_coord.return_value = (
            mock_coord,
            {"name": "Test Device"},
            "test-device",
        )
        
        await async_setup_entry(hass, entry, async_add_entities)
        
        # Should add only metrics sensors (14)
        assert async_add_entities.called
        entities = async_add_entities.call_args[0][0]
        assert len(entities) == 14
        assert all(isinstance(e, S7MetricsSensor) for e in entities)


@pytest.mark.asyncio
async def test_async_setup_entry_with_sensors():
    """Test setup with sensors configured."""
    hass = MagicMock()
    hass.async_add_executor_job = AsyncMock(return_value=None)
    entry = MagicMock()
    entry.options = {
        "sensors": [
            {
                "address": "DB1,REAL0",
                "name": "Temperature",
                "device_class": "temperature",
                "real_precision": None,
                "scan_interval": None,
                "uid": "test-uid",
            }
        ]
    }
    async_add_entities = MagicMock()
    
    with patch(
        "custom_components.s7plc.sensor.get_coordinator_and_device_info"
    ) as mock_get_coord:
        mock_coord = MagicMock()
        mock_coord.add_item = AsyncMock()
        mock_coord.async_request_refresh = AsyncMock(return_value=None)
        mock_coord.pys7_metrics = None
        mock_get_coord.return_value = (
            mock_coord,
            {"name": "Test Device"},
            "test-device",
        )
        
        await async_setup_entry(hass, entry, async_add_entities)
        
        # Should add 1 user sensor + 14 metrics sensors
        assert async_add_entities.called
        entities = async_add_entities.call_args[0][0]
        assert len(entities) == 1 + 14
        assert isinstance(entities[0], S7Sensor)
        
        # Should request refresh
        mock_coord.async_request_refresh.assert_called_once()


@pytest.mark.asyncio
async def test_async_setup_entry_skip_empty_address():
    """Test setup skips sensors without address."""
    hass = MagicMock()
    entry = MagicMock()
    entry.options = {
        "sensors": [
            {
                "address": "",  # Empty address
                "name": "Invalid",
            }
        ]
    }
    async_add_entities = MagicMock()
    
    with patch(
        "custom_components.s7plc.sensor.get_coordinator_and_device_info"
    ) as mock_get_coord:
        mock_coord = MagicMock()
        mock_coord.async_request_refresh = AsyncMock(return_value=None)
        mock_coord.pys7_metrics = None
        mock_get_coord.return_value = (
            mock_coord,
            {"name": "Test Device"},
            "test-device",
        )
        
        await async_setup_entry(hass, entry, async_add_entities)
        
        # Should add only metrics sensors (14), no user sensor
        assert async_add_entities.called
        entities = async_add_entities.call_args[0][0]
        assert len(entities) == 14
        assert all(isinstance(e, S7MetricsSensor) for e in entities)


@pytest.mark.asyncio
async def test_async_setup_entry_with_entity_syncs():
    """Test setup with entity syncs configured."""
    hass = MagicMock()
    entry = MagicMock()
    entry.options = {
        "sensors": [],
        "entity_sync": [
            {
                "address": "DB1,REAL0",
                "source_entity": "sensor.test",
                "name": "Test Sync",
                "uid": "test-uid",
                "invert_state": True,
            }
        ]
    }
    async_add_entities = MagicMock()

    with patch(
        "custom_components.s7plc.sensor.get_coordinator_and_device_info"
    ) as mock_get_coord:
        mock_coord = MagicMock()
        mock_coord.async_request_refresh = AsyncMock(return_value=None)
        mock_coord.pys7_metrics = None
        mock_get_coord.return_value = (
            mock_coord,
            {"name": "Test Device"},
            "test-device",
        )

        await async_setup_entry(hass, entry, async_add_entities)

        # async_add_entities called twice: first for sensors+metrics, then for syncs
        assert async_add_entities.call_count == 2
        # First call: 14 metrics sensors
        metrics_entities = async_add_entities.call_args_list[0][0][0]
        assert len(metrics_entities) == 14
        # Second call: 1 entity sync
        sync_entities = async_add_entities.call_args_list[1][0][0]
        assert len(sync_entities) == 1
        assert sync_entities[0]._invert_state is True


@pytest.mark.asyncio
async def test_async_setup_entry_skip_invalid_entity_syncs():
    """Test setup skips entity syncs with missing data."""
    hass = MagicMock()
    entry = MagicMock()
    entry.options = {
        "sensors": [],
        "entity_sync": [
            {
                "address": "",  # Missing address
                "source_entity": "sensor.test",
            },
            {
                "address": "DB1,REAL0",
                "source_entity": "",  # Missing source
            }
        ]
    }
    async_add_entities = MagicMock()
    
    with patch(
        "custom_components.s7plc.sensor.get_coordinator_and_device_info"
    ) as mock_get_coord:
        mock_coord = MagicMock()
        mock_coord.async_request_refresh = AsyncMock(return_value=None)
        mock_coord.pys7_metrics = None
        mock_get_coord.return_value = (
            mock_coord,
            {"name": "Test Device"},
            "test-device",
        )
        
        await async_setup_entry(hass, entry, async_add_entities)
        
        # Should add only metrics sensors (14), no sync entities
        assert async_add_entities.call_count == 1
        entities = async_add_entities.call_args[0][0]
        assert len(entities) == 14
        assert all(isinstance(e, S7MetricsSensor) for e in entities)


@pytest.mark.asyncio
async def test_async_setup_entry_default_names():
    """Test setup generates default names when not provided."""
    hass = MagicMock()
    hass.async_add_executor_job = AsyncMock(return_value=None)
    entry = MagicMock()
    entry.options = {
        "sensors": [
            {
                "address": "DB1,REAL0",
                "uid": "test-uid",
                # No name provided
            }
        ]
    }
    async_add_entities = MagicMock()

    with patch(
        "custom_components.s7plc.sensor.get_coordinator_and_device_info"
    ) as mock_get_coord:
        mock_coord = MagicMock()
        mock_coord.add_item = AsyncMock()
        mock_coord.async_request_refresh = AsyncMock(return_value=None)
        mock_coord.pys7_metrics = None
        mock_get_coord.return_value = (
            mock_coord,
            {"name": "Test Device"},
            "test-device",
        )

        await async_setup_entry(hass, entry, async_add_entities)

        # Should create 1 user sensor + 14 metrics sensors
        assert async_add_entities.called
        entities = async_add_entities.call_args[0][0]
        assert len(entities) == 1 + 14
        # Name should be generated - just check unique_id exists
        assert entities[0]._attr_unique_id is not None


# ============================================================================
# S7EntitySync Tests (previously in test_writer.py)
# ============================================================================


@pytest.fixture
def entity_sync_factory(fake_hass):
    """Factory fixture to create S7EntitySync instances easily."""
    from custom_components.s7plc.sensor import S7EntitySync
    from conftest import DummyCoordinator
    
    def _create_entity_sync(
        address: str,
        data_type,
        source_entity: str = "sensor.test",
        name: str = "Test Entity Sync",
        coordinator = None,
        invert_state: bool = False,
    ):
        coord = coordinator if coordinator is not None else DummyCoordinator()
        
        with patch("custom_components.s7plc.sensor.parse_tag") as mock_parse:
            mock_tag = MagicMock()
            mock_tag.data_type = data_type
            mock_parse.return_value = mock_tag

            entity_sync = S7EntitySync(
                coord,
                name=name,
                unique_id="uid",
                device_info={"identifiers": {"domain"}},
                address=address,
                source_entity=source_entity,
                invert_state=invert_state,
            )
            entity_sync.hass = fake_hass
            entity_sync.name = name
            return entity_sync
    
    return _create_entity_sync


def test_entity_sync_numeric_initialization(entity_sync_factory):
    """Test numeric entity sync initialization."""
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL)

    assert entity_sync._address == "db1,r0"
    assert entity_sync._source_entity == "sensor.test"
    assert entity_sync._data_type == DataType.REAL
    assert entity_sync._is_binary is False
    assert entity_sync._invert_state is False
    assert entity_sync._last_written_value is None
    assert entity_sync._initial_write_pending is False
    assert entity_sync._write_count == 0
    assert entity_sync._error_count == 0
    assert entity_sync._attr_state_class == SensorStateClass.MEASUREMENT


def test_entity_sync_binary_initialization(entity_sync_factory):
    """Test binary entity sync initialization."""
    entity_sync = entity_sync_factory("db1,x0.0", DataType.BIT, "binary_sensor.test")

    assert entity_sync._address == "db1,x0.0"
    assert entity_sync._source_entity == "binary_sensor.test"
    assert entity_sync._data_type == DataType.BIT
    assert entity_sync._is_binary is True
    assert not hasattr(entity_sync, "_attr_state_class")


def test_entity_sync_numeric_native_value(entity_sync_factory):
    """Test numeric entity sync native_value property."""
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL)

    # Initially None
    assert entity_sync.native_value is None

    # Set numeric value
    entity_sync._last_written_value = 42.5
    assert entity_sync.native_value == 42.5


def test_entity_sync_binary_native_value(entity_sync_factory):
    """Test binary entity sync native_value property displays on/off."""
    entity_sync = entity_sync_factory("db1,x0.0", DataType.BIT, "binary_sensor.test")

    # Initially None
    assert entity_sync.native_value is None

    # Set to True (on)
    entity_sync._last_written_value = 1.0
    assert entity_sync.native_value == "on"

    # Set to False (off)
    entity_sync._last_written_value = 0.0
    assert entity_sync.native_value == "off"


def test_entity_sync_icon_numeric(entity_sync_factory):
    """Test numeric entity sync uses upload icon."""
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL)
    assert entity_sync.icon == "mdi:upload"


def test_entity_sync_icon_binary(entity_sync_factory):
    """Test binary entity sync uses toggle icons."""
    entity_sync = entity_sync_factory("db1,x0.0", DataType.BIT, "binary_sensor.test")

    # Initially off icon
    assert entity_sync.icon == "mdi:toggle-switch-off-outline"

    # Set to True (on)
    entity_sync._last_written_value = 1.0
    assert entity_sync.icon == "mdi:toggle-switch"

    # Set to False (off)
    entity_sync._last_written_value = 0.0
    assert entity_sync.icon == "mdi:toggle-switch-off-outline"


def test_entity_sync_extra_attributes(entity_sync_factory):
    """Test entity sync extra attributes."""
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL)
    
    # Mock source entity state
    mock_state = MagicMock()
    mock_state.state = "25.5"
    mock_state.last_updated.isoformat.return_value = "2026-01-10T10:00:00"
    entity_sync.hass.states.get.return_value = mock_state

    entity_sync._write_count = 5
    entity_sync._error_count = 2

    attrs = entity_sync.extra_state_attributes

    assert attrs["s7_write_address"] == "DB1,R0"
    assert attrs["source_entity"] == "sensor.test"
    assert attrs["write_count"] == 5
    assert attrs["error_count"] == 2
    assert attrs["entity_sync_type"] == "numeric"
    assert attrs["source_state"] == "25.5"
    assert attrs["source_last_updated"] == "2026-01-10T10:00:00"


def test_entity_sync_extra_attributes_binary(entity_sync_factory):
    """Test binary entity sync has correct entity_sync_type."""
    entity_sync = entity_sync_factory("db1,x0.0", DataType.BIT, "binary_sensor.test")
    entity_sync.hass.states.get.return_value = None

    attrs = entity_sync.extra_state_attributes
    assert attrs["entity_sync_type"] == "binary"


@pytest.mark.asyncio
async def test_entity_sync_numeric_write(entity_sync_factory):
    """Test numeric entity sync writes to PLC correctly."""
    from conftest import DummyCoordinator
    
    coord = DummyCoordinator()
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    # Create a mock state
    from homeassistant.core import State
    mock_state = State("sensor.test", "42.5")
    await entity_sync._async_write_to_plc(mock_state)

    # Verify write_number was called
    assert len(coord.write_calls) == 1
    assert coord.write_calls[0] == ("write_batched", "db1,r0", 42.5)
    assert entity_sync._last_written_value == 42.5
    assert entity_sync._write_count == 1
    assert entity_sync._error_count == 0


@pytest.mark.asyncio
async def test_entity_sync_numeric_invalid_state(entity_sync_factory):
    """Test numeric entity sync handles invalid state."""
    from conftest import DummyCoordinator
    
    coord = DummyCoordinator()
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    # Test invalid state
    from homeassistant.core import State
    mock_state = State("sensor.test", "unavailable")
    await entity_sync._async_write_to_plc(mock_state)

    # Should not write
    assert len(coord.write_calls) == 0
    assert entity_sync._error_count == 1
    assert entity_sync._write_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("state_str,expected_bool,expected_value", [
    # Basic boolean
    ("on", True, 1.0),
    ("off", False, 0.0),
    ("true", True, 1.0),
    ("false", False, 0.0),
    ("1", True, 1.0),
    ("0", False, 0.0),
    ("yes", True, 1.0),
    ("no", False, 0.0),
    # Cover states
    ("open", True, 1.0),
    ("opening", True, 1.0),
    ("closed", False, 0.0),
    ("closing", False, 0.0),
    # Lock states
    ("unlocked", True, 1.0),
    ("unlocking", True, 1.0),
    ("locked", False, 0.0),
    ("locking", False, 0.0),
    ("jammed", False, 0.0),
    # Alarm control panel states
    ("armed_home", True, 1.0),
    ("armed_away", True, 1.0),
    ("armed_night", True, 1.0),
    ("armed_vacation", True, 1.0),
    ("armed_custom_bypass", True, 1.0),
    ("arming", True, 1.0),
    ("triggered", True, 1.0),
    ("pending", True, 1.0),
    ("disarmed", False, 0.0),
    # Person / device_tracker states
    ("home", True, 1.0),
    ("not_home", False, 0.0),
    # Vacuum states
    ("cleaning", True, 1.0),
    ("returning", True, 1.0),
    ("docked", False, 0.0),
    ("idle", False, 0.0),
    ("paused", False, 0.0),
    ("error", False, 0.0),
    # Media player states
    ("playing", True, 1.0),
    ("buffering", True, 1.0),
    ("standby", False, 0.0),
    # Sun states
    ("above_horizon", True, 1.0),
    ("below_horizon", False, 0.0),
    # Generic states
    ("active", True, 1.0),
    ("inactive", False, 0.0),
])
async def test_entity_sync_binary_write_states(
    entity_sync_factory, state_str, expected_bool, expected_value
):
    """Test binary entity sync handles various boolean state formats."""
    from conftest import DummyCoordinator
    
    coord = DummyCoordinator()
    entity_sync = entity_sync_factory("db1,x0.0", DataType.BIT, "binary_sensor.test", coordinator=coord)

    from homeassistant.core import State
    mock_state = State("binary_sensor.test", state_str)
    await entity_sync._async_write_to_plc(mock_state)

    assert len(coord.write_calls) == 1
    assert coord.write_calls[0] == ("write_batched", "db1,x0.0", expected_bool)
    assert entity_sync._last_written_value == expected_value
    assert entity_sync._write_count == 1
    assert entity_sync._error_count == 0


@pytest.mark.asyncio
async def test_entity_sync_binary_invalid_state(entity_sync_factory):
    """Test binary entity sync handles invalid state."""
    from conftest import DummyCoordinator
    
    coord = DummyCoordinator()
    entity_sync = entity_sync_factory("db1,x0.0", DataType.BIT, "binary_sensor.test", coordinator=coord)

    # Test invalid state
    from homeassistant.core import State
    mock_state = State("binary_sensor.test", "unknown")
    await entity_sync._async_write_to_plc(mock_state)

    # Should not write
    assert len(coord.write_calls) == 0
    assert entity_sync._error_count == 1
    assert entity_sync._write_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("source_state", "expected_value"),
    [("on", False), ("off", True), ("1", False), ("0", True)],
)
async def test_entity_sync_binary_invert_state(
    entity_sync_factory, source_state, expected_value
):
    """Test entity sync inverts binary states before writing to the PLC."""
    from conftest import DummyCoordinator
    from homeassistant.core import State

    coord = DummyCoordinator()
    entity_sync = entity_sync_factory(
        "db1,x0.0",
        DataType.BIT,
        "binary_sensor.test",
        coordinator=coord,
        invert_state=True,
    )

    await entity_sync._async_write_to_plc(
        State("binary_sensor.test", source_state)
    )

    assert coord.write_calls == [("write_batched", "db1,x0.0", expected_value)]
    assert entity_sync._last_written_value == (1.0 if expected_value else 0.0)


@pytest.mark.asyncio
async def test_entity_sync_disconnected(entity_sync_factory):
    """Test entity sync handles disconnected coordinator."""
    from conftest import DummyCoordinator
    
    coord = DummyCoordinator(connected=False)
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    # Try to write while disconnected
    from homeassistant.core import State
    mock_state = State("sensor.test", "42.5")
    await entity_sync._async_write_to_plc(mock_state)

    # Should not write
    assert len(coord.write_calls) == 0
    assert entity_sync._error_count == 1
    assert entity_sync._write_count == 0


@pytest.mark.asyncio
async def test_entity_sync_write_failure(entity_sync_factory):
    """Test entity sync handles write failures."""
    from conftest import DummyCoordinator
    
    coord = DummyCoordinator()
    coord.set_default_write_result(False)
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    # Try to write
    from homeassistant.core import State
    mock_state = State("sensor.test", "42.5")
    await entity_sync._async_write_to_plc(mock_state)

    # Batched write was attempted
    assert len(coord.write_calls) >= 1
    assert coord.write_calls[0][0] == "write_batched"
    assert entity_sync._write_count == 0
    assert entity_sync._error_count == 1
    assert entity_sync._last_written_value is None


def test_entity_sync_available(entity_sync_factory):
    """Test entity sync availability based on coordinator connection."""
    from conftest import DummyCoordinator
    
    coord = DummyCoordinator()
    entity_sync = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    assert entity_sync.available is True

    coord.set_connected(False)
    assert entity_sync.available is False


# ============================================================================
# S7EntitySync – initial sync & coordinator-update retry
# ============================================================================


@pytest.mark.asyncio
async def test_entity_sync_coordinator_update_writes_initial_value(entity_sync_factory):
    """Coordinator update writes initial value when PLC becomes connected."""
    from conftest import DummyCoordinator
    from homeassistant.core import State

    coord = DummyCoordinator(connected=True)
    es = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    mock_state = State("sensor.test", "10.0")
    es.hass.states.get = MagicMock(return_value=mock_state)

    # Collect tasks created by _handle_coordinator_update
    created_tasks = []
    es.hass.async_create_task = lambda coro: created_tasks.append(coro)

    es._handle_coordinator_update()

    # Should have scheduled exactly one write task and marked the flag
    assert len(created_tasks) == 1
    assert es._initial_write_pending is True

    # Execute the scheduled coroutine
    await created_tasks[0]

    assert len(coord.write_calls) == 1
    assert coord.write_calls[0] == ("write_batched", "db1,r0", 10.0)
    assert es._last_written_value == 10.0
    # Flag must be cleared after the write
    assert es._initial_write_pending is False


@pytest.mark.asyncio
async def test_entity_sync_coordinator_update_no_retry_when_already_written(
    entity_sync_factory,
):
    """Coordinator update does not retry after a successful write."""
    from conftest import DummyCoordinator
    from homeassistant.core import State

    coord = DummyCoordinator(connected=True)
    es = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    source_state = State("sensor.test", "10.0")
    es.hass.states.get = MagicMock(return_value=source_state)

    # Perform a real successful synchronization.
    await es._async_write_to_plc(source_state)

    assert es._last_written_value == 10.0
    assert es._resync_required is False

    # Ignore the write used to prepare the scenario.
    coord.write_calls.clear()

    created_tasks = []
    es.hass.async_create_task = lambda coro: created_tasks.append(coro)

    es._handle_coordinator_update()

    assert created_tasks == []
    assert coord.write_calls == []


@pytest.mark.asyncio
async def test_entity_sync_coordinator_update_no_retry_when_disconnected(entity_sync_factory):
    """Coordinator update does NOT retry when still disconnected."""
    from conftest import DummyCoordinator
    from homeassistant.core import State

    coord = DummyCoordinator(connected=False)
    es = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    mock_state = State("sensor.test", "10.0")
    es.hass.states.get = MagicMock(return_value=mock_state)

    created_tasks = []
    es.hass.async_create_task = lambda coro: created_tasks.append(coro)

    es._handle_coordinator_update()

    assert len(created_tasks) == 0


@pytest.mark.asyncio
async def test_entity_sync_coordinator_update_skips_unavailable(entity_sync_factory):
    """Coordinator update skips retry when source entity is unavailable."""
    from conftest import DummyCoordinator
    from homeassistant.core import State

    coord = DummyCoordinator(connected=True)
    es = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    mock_state = State("sensor.test", "unavailable")
    es.hass.states.get = MagicMock(return_value=mock_state)

    created_tasks = []
    es.hass.async_create_task = lambda coro: created_tasks.append(coro)

    es._handle_coordinator_update()

    assert len(created_tasks) == 0
    assert es._error_count == 0
    # Pending flag must NOT be set when no task was created
    assert es._initial_write_pending is False


@pytest.mark.asyncio
async def test_entity_sync_coordinator_update_no_duplicate_tasks(entity_sync_factory):
    """Multiple coordinator updates while a write is in-flight create only one task."""
    from conftest import DummyCoordinator
    from homeassistant.core import State

    coord = DummyCoordinator(connected=True)
    es = entity_sync_factory("db1,r0", DataType.REAL, coordinator=coord)

    mock_state = State("sensor.test", "10.0")
    es.hass.states.get = MagicMock(return_value=mock_state)

    created_tasks = []
    es.hass.async_create_task = lambda coro: created_tasks.append(coro)

    # Simulate three rapid coordinator polls before the first task completes
    es._handle_coordinator_update()
    es._handle_coordinator_update()
    es._handle_coordinator_update()

    # Only one task should have been created despite three polls
    assert len(created_tasks) == 1
    assert es._initial_write_pending is True

    # After the task completes the flag is cleared; a new poll may retry
    await created_tasks[0]
    assert es._initial_write_pending is False


@pytest.mark.asyncio
async def test_entity_sync_retries_if_disconnected_before_resync_starts(
    entity_sync_factory, mock_coordinator
):
    """A queued retry must not block the next reconnect for an unchanged source."""
    from homeassistant.core import State

    entity = entity_sync_factory("db1,r0", DataType.REAL, coordinator=mock_coordinator)
    source = State("sensor.test", "0.0")
    entity.hass.states.get.return_value = source
    pending = []
    entity.hass.async_create_task = pending.append

    await entity._async_write_to_plc(source)
    mock_coordinator.set_connected(False)
    entity._handle_coordinator_update()
    mock_coordinator.set_connected(True)
    entity._handle_coordinator_update()
    mock_coordinator.set_connected(False)
    await pending.pop()

    assert not entity._initial_write_pending
    assert entity._resync_required
    assert entity._error_count == 1
    assert len(mock_coordinator.write_calls) == 1

    mock_coordinator.set_connected(True)
    entity._handle_coordinator_update()
    entity._handle_coordinator_update()
    assert len(pending) == 1
    await pending.pop()
    assert mock_coordinator.write_calls == [("write_batched", "db1,r0", 0.0)] * 2
    assert not entity._resync_required
    assert not entity._initial_write_pending


@pytest.mark.asyncio
async def test_entity_sync_source_event_does_not_release_pending_resync(
    entity_sync_factory, mock_coordinator
):
    """A separate source update must not allow a duplicate coordinator retry."""
    from homeassistant.core import Event, State

    entity = entity_sync_factory("db1,r0", DataType.REAL, coordinator=mock_coordinator)
    with patch("custom_components.s7plc.sensor.async_track_state_change_event") as track:
        await entity.async_added_to_hass()
    state_changed = track.call_args.args[2]
    source = State("sensor.test", "10.0")
    entity.hass.states.get.return_value = source
    pending = []
    entity.hass.async_create_task = pending.append

    # The source write fails while the coordinator's own write is still queued.
    mock_coordinator.set_write_queue(False, True)
    state_changed(Event("state_changed", {"new_state": source}))
    entity._handle_coordinator_update()
    await pending.pop(0)
    entity._handle_coordinator_update()
    for task in pending:
        await task

    assert len(mock_coordinator.write_calls) == 2
    assert not entity._initial_write_pending
    assert not entity._resync_required
    assert entity._write_count == entity._error_count == 1


@pytest.mark.asyncio
async def test_entity_sync_rewrites_boolean_source_after_plc_reconnect(
    entity_sync_factory,
):
    """A PLC restart resynchronizes an unchanged true source entity."""
    from conftest import DummyCoordinator
    from homeassistant.core import State

    coord = DummyCoordinator(connected=True)
    coord.plc_value = False

    original_write_batched = coord.write_batched

    async def write_batched(address, value):
        await original_write_batched(address, value)
        coord.plc_value = value

    coord.write_batched = write_batched

    es = entity_sync_factory(
        "db1,x0.0",
        DataType.BIT,
        "binary_sensor.test",
        coordinator=coord,
    )
    source_state = State("binary_sensor.test", "on")
    es.hass.states.get = MagicMock(return_value=source_state)

    # The source entity is true and has been synchronized to the running PLC.
    await es._async_write_to_plc(source_state)
    assert coord.plc_value is True

    # The PLC restarts and loses the value while the HA source remains true.
    coord.set_connected(False)
    coord.plc_value = False
    es._handle_coordinator_update()
    assert coord.plc_value is False

    # The first coordinator update after reconnect must restore the HA value.
    created_tasks = []
    es.hass.async_create_task = lambda coro: created_tasks.append(coro)
    coord.set_connected(True)
    es._handle_coordinator_update()

    assert len(created_tasks) == 1
    await created_tasks[0]

    assert coord.write_calls == [
        ("write_batched", "db1,x0.0", True),
        ("write_batched", "db1,x0.0", True),
    ]
    assert coord.plc_value is True
    assert es.native_value == "on"


def test_sensor_enum_map_runtime_and_warning_dedup(
    sensor_factory, mock_coordinator, caplog
):
    conversion = {
        "type": "enum_map",
        "mappings": [{"value": 0, "label": "Closed"}, {"value": 1, "label": "Open"}],
    }
    sensor = sensor_factory(
        topic="sensor:DB1,INT0", address="DB1,INT0", value_conversion=conversion
    )
    assert sensor._attr_device_class == getattr(SensorDeviceClass, "ENUM", "enum")
    assert sensor._attr_options == ["Closed", "Open"]
    mock_coordinator.data = {"sensor:DB1,INT0": 0}
    assert sensor.native_value == "Closed"
    mock_coordinator.data["sensor:DB1,INT0"] = 9
    assert sensor.native_value is None
    assert sensor.native_value is None
    assert caplog.text.count("Unmapped enum value") == 1
    mock_coordinator.data["sensor:DB1,INT0"] = 1
    assert sensor.native_value == "Open"


def test_sensor_enum_lookup_warns_again_after_valid_value(
    sensor_factory, mock_coordinator, caplog
):
    conversion = {"type": "enum_map", "mappings": [{"value": 1, "label": "Open"}]}
    sensor = sensor_factory(
        topic="sensor:DB1,INT0", address="DB1,INT0", value_conversion=conversion
    )
    assert sensor._enum_lookup == {1: "Open"}
    mock_coordinator.data = {"sensor:DB1,INT0": 5}
    assert sensor.native_value is None
    assert sensor.native_value is None
    mock_coordinator.data["sensor:DB1,INT0"] = 1
    assert sensor.native_value == "Open"
    mock_coordinator.data["sensor:DB1,INT0"] = 5
    assert sensor.native_value is None
    assert caplog.text.count("Unmapped enum value") == 2


@pytest.mark.parametrize(
    ("value", "expected", "invalid"),
    [
        (0, "Zero", False),
        (1, "One", False),
        (1.0, "One", False),
        (-1, "Negative", False),
        (9, None, False),
        ("1", "One", False),
        (1.5, None, True),
        (float("nan"), None, True),
        (float("inf"), None, True),
        (float("-inf"), None, True),
        ("bad", None, True),
        (True, None, True),
        (False, None, True),
    ],
)
def test_sensor_enum_path_matches_shared_converter(
    sensor_factory, mock_coordinator, value, expected, invalid
):
    from custom_components.s7plc.value_conversion import (
        ConversionContext,
        ValueConversionError,
        convert_enum_from_plc,
        convert_from_plc,
    )

    mappings = [
        {"value": -1, "label": "Negative"},
        {"value": 0, "label": "Zero"},
        {"value": 1, "label": "One"},
    ]
    sensor = sensor_factory(
        topic="sensor:DB1,INT0",
        address="DB1,INT0",
        value_conversion={"type": "enum_map", "mappings": mappings},
    )
    mock_coordinator.data = {"sensor:DB1,INT0": value}
    assert sensor.native_value == expected
    lookup = {mapping["value"]: mapping["label"] for mapping in mappings}
    context = ConversionContext("value", DataType.INT, "read", "sensors")
    if invalid:
        with pytest.raises(ValueConversionError):
            convert_enum_from_plc(value, lookup)
        with pytest.raises(ValueConversionError):
            convert_from_plc(value, sensor._value_conversion, context)
    else:
        assert convert_enum_from_plc(value, lookup) == expected
        assert convert_from_plc(value, sensor._value_conversion, context) == expected


def test_sensor_enum_canonicalizes_direct_string_mapping_values(
    sensor_factory, mock_coordinator
):
    sensor = sensor_factory(
        topic="sensor:DB1,INT0",
        address="DB1,INT0",
        value_conversion={
            "type": "enum_map",
            "mappings": [{"value": "1", "label": "Open"}],
        },
    )
    assert sensor._enum_lookup == {1: "Open"}
    mock_coordinator.data = {"sensor:DB1,INT0": 1}
    assert sensor.native_value == "Open"


@pytest.mark.parametrize("value", [True, False])
def test_sensor_enum_rejects_boolean_with_conversion_warning(
    sensor_factory, mock_coordinator, caplog, value
):
    sensor = sensor_factory(
        topic="sensor:DB1,INT0",
        address="DB1,INT0",
        value_conversion={
            "type": "enum_map",
            "mappings": [{"value": 1, "label": "Open"}],
        },
    )
    mock_coordinator.data = {"sensor:DB1,INT0": value}
    assert sensor.native_value is None
    assert "enum PLC value must not be boolean" in caplog.text


def test_sensor_enum_warns_when_unmapped_value_changes(
    sensor_factory, mock_coordinator, caplog
):
    sensor = sensor_factory(
        topic="sensor:DB1,INT0",
        address="DB1,INT0",
        value_conversion={
            "type": "enum_map",
            "mappings": [{"value": 1, "label": "Open"}],
        },
    )
    for value in (5, 6, 6):
        mock_coordinator.data = {"sensor:DB1,INT0": value}
        assert sensor.native_value is None
    warnings = [
        record.message
        for record in caplog.records
        if "Unmapped enum value" in record.message
    ]
    assert len(warnings) == 2
    assert all(
        "Test Sensor" in warning and "DB1,INT0" in warning for warning in warnings
    )
    assert warnings[0].endswith(": 5")
    assert warnings[1].endswith(": 6")
