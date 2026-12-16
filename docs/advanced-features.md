# Advanced Features

This document covers the features that go beyond reading and writing a single
address.

## Contents

- [State Synchronization](#state-synchronization): keep a command address aligned with the real PLC state
- [Pulse Command Mode](#pulse-command-mode): send a pulse instead of a steady state
- [Single-fire Command Mode](#single-fire-command-mode): write a command bit that the PLC resets
- [Entity Sync](#entity-sync): push any Home Assistant entity to a PLC address
- [Services](#services): write several values at once, check the connection
- [Manual Connection Control](#manual-connection-control): suspend the PLC connection
- [Write Batching](#write-batching): how simultaneous writes are grouped
- [Performance Metrics](#performance-metrics): diagnostic sensors

## State Synchronization

The **Sync State** feature is available for `switch`, `light` (on/off), and mapped `select` entities and provides intelligent bidirectional synchronization between Home Assistant and the PLC.

> **Note**: Sync State and Pulse Command Mode apply to both **on/off** lights and **dimmer lights**. For dimmers, these features control the boolean state (on/off) while brightness is controlled separately through the brightness addresses.

### How it Works

When `sync_state` is enabled:

1. **Home Assistant commands are tracked**: When you turn on/off a switch or light from Home Assistant, the integration writes to the `command_address` and marks the change as "pending".

2. **PLC feedback is monitored**: The integration continuously reads the `state_address` to detect the actual PLC state.

3. **Echo prevention**: If the PLC state matches the pending command, the integration knows the command was successful and clears the pending flag. This prevents sending duplicate commands back to the PLC.

4. **External changes are synchronized**: If the PLC state changes externally (e.g., from a physical button, PLC program logic, or another system), the integration detects the mismatch and automatically writes the new state to the `command_address`. This keeps both addresses in sync.

### When to Use Sync State

Enable `sync_state` when:

- **Physical controls exist**: Your system has physical buttons, switches, or HMI panels that can change the state independently of Home Assistant
- **PLC program logic**: The PLC itself can change states based on timers, sensors, or automation logic
- **Multiple control systems**: You have multiple systems (SCADA, other automation platforms) that can command the same outputs
- **Separate state/command architecture**: Your PLC uses different addresses for reading the actual state and writing commands

**Example scenario**: A conveyor belt with:
- `DB1,X0.0` (state_address) = actual motor running status from a contactor feedback
- `DB1,X0.1` (command_address) = motor start command from automation system
- Physical start/stop buttons on the control panel
- Emergency stop system that can halt the motor

With `sync_state` enabled, if someone presses the physical stop button (changing `DB1,X0.0` to `false`), Home Assistant will automatically write `false` to `DB1,X0.1` to keep the command address synchronized.

### When NOT to Use Sync State

Disable `sync_state` (default) when:

- **Single control point**: Only Home Assistant controls the output
- **Same address for state and command**: The PLC uses a single address for both reading and writing
- **PLC handles synchronization**: Your PLC program already manages any necessary feedback logic
- **Performance concerns**: High-frequency state monitoring or write operations might impact PLC performance

### Configuration

To enable sync state for a switch, light, or select:

1. Open the **S7 PLC Side Panel** from the sidebar.
2. Select the PLC and add a new entity or edit an existing entity card.
3. Select `switch`, `light`, or `select` as the entity type
4. Enter the state address (`state_address`, or `address` for a select)
5. Enter the `command_address` (the PLC address to write commands) — **must be a different address from `state_address`**. If the two addresses are the same (or `command_address` is omitted), the configuration form will reject `sync_state` with a `sync_same_address` error.
6. **Enable the `Sync State` checkbox**
7. Save the configuration

> **Important**: `sync_state` requires two *distinct* addresses. The whole point of the feature is to detect when the PLC state (`state_address`) has been changed by an external source and then write that new state back to a separate command register (`command_address`). Using the same address for both would create a pointless read-and-write loop.

### Technical Details

- The synchronization logic runs during the normal polling cycle based on your configured scan interval
- State changes are written asynchronously to avoid blocking the coordinator
- The integration maintains internal state tracking to distinguish between Home Assistant commands and external PLC changes
- Initial state on entity creation is read-only (no synchronization) to avoid unintended writes during startup
- Select synchronization writes the canonical mapped PLC value (after read conversion and before write conversion), not the option label or its list index

### Performance Considerations

- Each synchronized entity adds one write operation when external changes are detected
- For systems with many synchronized entities and frequent state changes, consider:
  - Increasing the scan interval for less critical entities
  - Using PLC-side logic to handle rapid state changes
  - Monitoring PLC CPU load if you notice performance issues

---

## Pulse Command Mode

The **Pulse Command Mode** feature is available for `switch` and `light` entities and provides momentary pulse control instead of continuous ON/OFF states.

### How it Works

When `pulse_command` is enabled without an OFF address:

1. **Momentary activation**: Instead of writing a continuous state (True or False), the integration sends a brief pulse
2. **Automatic reset**: The command address is written to `True`, held for the configured duration, then automatically reset to `False`
3. **Both commands pulse**: Both turn_on and turn_off operations send the same pulse sequence

### When to Use Pulse Command Mode

Enable `pulse_command` when:

- **Bistable relays**: Your system uses bistable (latching) relays that toggle state on each pulse
- **Flip-flop circuits**: PLC logic implements toggle functionality where each pulse changes the state
- **Momentary buttons**: Simulating physical momentary push buttons that trigger actions on each press
- **Staircase timers**: Control systems that activate on pulse and automatically turn off after a delay
- **Garage door openers**: Single-button control where each pulse triggers open/close/stop

**Example scenario**: A bistable relay controlling a pump:
- First pulse: Pump turns ON and latches
- Second pulse: Pump turns OFF and latches
- The relay maintains its state without continuous power to the control coil

With `pulse_command` enabled, both "turn on" and "turn off" commands from Home Assistant send a pulse to toggle the relay state.

### When NOT to Use Pulse Command Mode

Disable `pulse_command` (default) when:

- **Standard relays**: Your outputs use normal relays that require continuous ON signals
- **Direct state control**: The PLC expects explicit True/False commands for ON/OFF
- **State synchronization needed**: You need to read back the actual state to verify commands

### Configuration

To enable pulse command mode for a switch or light:

1. Open the **S7 PLC Side Panel** from the sidebar.
2. Select the PLC and add a new entity or edit an existing entity card.
3. Select `switch` or `light` as the entity type
4. Enter the `state_address` (the PLC address to read the actual state)
5. Enter the `command_address` (the PLC address to write commands)
6. **Enable the `Pulse Command Mode` checkbox**
7. Set the **`Pulse Duration`** (range: 0.1-60 seconds, rounded to 0.1 s), or leave it empty to use the 0.5 second default. Values outside the range are rejected when saving.
8. Save the configuration

### Pulse Duration Guidelines

| Application | Recommended Duration | Notes |
|-------------|---------------------|-------|
| **Electronic circuits** | 0.1 - 0.3s | Fast solid-state relays, PLC inputs |
| **Bistable relays** | 0.3 - 0.5s | Standard electromechanical bistable relays |
| **Slow mechanical systems** | 0.5 - 2.0s | Large contactors, old relay systems |
| **Special applications** | 2.0 - 60s | Custom timing requirements |

### Technical Details

- The pulse is generated by the integration, not the PLC
- During the pulse, the entity state in Home Assistant reflects the read state_address
- Pulse operations are non-blocking and use asyncio.sleep
- Multiple pulses can overlap if triggered in quick succession
- After the pulse completes, a refresh is automatically requested to update the state

### Pulse Command vs Button Entity

**Use Pulse Command Mode (switch/light)** when:
- You need to read the current state from the PLC
- The entity should appear as a switch or light in Home Assistant
- You want the entity to show ON/OFF state based on PLC feedback

**Use Button entity** when:
- No state feedback is needed (write-only)
- The control is inherently momentary (like pressing a button)
- You want the entity to appear as a button in Home Assistant

Both features use the same underlying pulse mechanism, but differ in how they present themselves in the UI and whether they read state feedback.

---

### Optional OFF pulse address

Pulse control can also operate relays with independent SET and RESET inputs.
Select the existing **Pulse control** option, enter the ON output in **Command
address**, and fill in **OFF address (optional)**. Leave the OFF field empty to
keep the existing single-address behavior. No additional mode is required.
The same settings work in the entity YAML editor:

```yaml
name: Hall light
pulse_command: true
command_address: Q1.0
off_command_address: Q1.1
state_address: I1.3
pulse_duration: 0.5
```

`turn_on` pulses `Q1.0`; `turn_off` pulses `Q1.1`. The two command addresses must
be distinct writable BITs in Q, M or DB memory. Feedback, when supplied, must be
a BIT different from both outputs. `pulse_command: true` is used for both one-
and two-address pulse control; an OFF address also enables that flag when older
configurations are saved. `sync_state` and `single_fire_command` remain incompatible
with pulse control.

Every explicit ON or OFF request sends its own pulse, even when the last feedback
sample already matches. Commands for the same entity run in order: the next
output cannot activate until the previous output is released. Pulse edges bypass
write batching. The duration starts after the activation write is acknowledged;
network latency and PLC retry time can extend the actual high time.

With feedback, HA displays only the PLC state. Omit `state_address` to use assumed
state: it starts unknown after setup/reload, changes only after a complete
successful pulse, and becomes unknown after a failed pulse. It cannot detect
physical buttons or other external state changes. No output bit is treated as
feedback, and no previous assumed state is restored. A PLC with only these
command-only entities still establishes a connection without reading a fake
feedback address. Dimmable lights retain their independent brightness channel.

Cancellation waits for the pulse and its reset to finish; unloading the entity
also waits before disconnecting. A failed activation acknowledgement still causes
a reset attempt. If reset fails, the next command must successfully release that
output before activating another one. Failure is reported rather than publishing
a successful assumed state. These pending resets are kept only in memory.

**PLC-side protection is required:** Home Assistant cannot guarantee a reset after
a network outage, process termination, power loss or forced shutdown. Limit pulse
length in the PLC and interlock the outputs there. Use each output pair for one
entity; serialization does not coordinate other entities, direct write services,
external clients or PLC logic. For PLC-owned pulse timing, use command bits handled
and reset by the PLC instead of relying on network-timed physical outputs.

---

## Single-fire Command Mode

Switches and lights offer a fourth **Single-fire control** option beside **Pulse control**
in the panel's control behavior selector. Choose it when the PLC handles resetting
its command bit after accepting a toggle command.

Like single-address pulse mode, `turn_on` sends a command only when the read state is off, and
`turn_off` only when it is on. Both commands write `True` exactly once through the
normal write batching path, then request a state refresh. There is no pulse delay,
no `False` write and no command/state synchronization. The displayed state still
comes from the state address. Brightness writes for dimmable lights are unchanged.

Configure `single_fire_command: true` for the selected switch or light in YAML,
or select **Single-fire control** in the panel. Use a feedback address representing
the actual device state and a command bit that your PLC resets. This option cannot
be combined with `pulse_command` or `sync_state`; `pulse_duration` is unused.

This is opt-in. Existing direct, synchronized and timed-pulse configurations keep
their behavior and do not require a migration. It removes the integration's pulse
wait and reset write; total scene time still depends on HA dispatch and PLC writes.

---

## Entity Sync

Entity Sync provides a powerful way to send data from Home Assistant to your PLC by monitoring any entity and automatically writing its state to a configured PLC address whenever it changes.

### What is Entity Sync?

An **Entity Sync** is a special sensor entity that:

1. **Monitors a source entity**: Tracks state changes of any Home Assistant entity (sensor, input_number, calculated template, etc.)
2. **Converts to appropriate value**: Extracts numeric or boolean values from the source entity
3. **Writes to PLC**: Automatically writes the value to the specified PLC address whenever the source entity changes
4. **Adapts representation**: Binary syncs (BIT addresses) display `on`/`off` states with toggle icons, while numeric syncs show numerical values with upload icons
5. **Reports statistics**: Tracks successful writes and errors as entity attributes

Entity Syncs appear as sensor entities in Home Assistant showing the last successfully written value, making it easy to verify what data was sent to the PLC.

### Common Use Cases

#### Data Integration
- Send weather data from Home Assistant weather integrations to PLC for HVAC control
- Forward energy consumption from smart meters to PLC monitoring systems
- Push setpoints from Home Assistant `input_number` helpers to PLC controllers
- Transmit calculated values from template sensors to PLC

#### Multi-System Coordination
- Synchronize data between different automation platforms through the PLC
- Feed external sensor readings into PLC-based control algorithms
- Send occupancy or presence detection to PLC for lighting/HVAC automation
- Forward alarm states or security system status to PLC logic

#### Process Control
- Update PLC recipe values from Home Assistant dashboards
- Send production targets or parameters to PLC from business systems
- Forward quality control measurements to PLC data logging

### Configuration

To create an entity sync:

1. Open the **S7 PLC Side Panel** from the sidebar.
2. Select the PLC, then **Entity Syncs** in the category list.
3. Choose **Add entity sync**.
4. Configure the following fields:
   - **Address**: The PLC address where values will be written (e.g., `DB1,R0` for a REAL, `DB1,I0` for an INT)
   - **Source Entity**: The Home Assistant entity to monitor (use the entity picker to select any entity)
   - **Name** (optional): A friendly name for the entity sync (defaults to "Entity Sync [address]")
5. Save the configuration

The entity sync will immediately read the current state of the source entity and write it to the PLC, then continue monitoring for any future changes.

### Configuration Examples

**Weather temperature to PLC**
```
Address: DB10,R0
Source Entity: sensor.openweathermap_temperature
Name: Outside Temperature Sync
```
Writes the current outside temperature to `DB10,R0` (REAL) whenever the weather sensor updates.

**Input number setpoint**
```
Address: DB20,W10
Source Entity: input_number.hvac_setpoint
Name: HVAC Setpoint Sync
```
Writes the value from an `input_number` helper to `DB20,W10` (INT/WORD) whenever you adjust the setpoint slider.

**Power consumption monitoring**
```
Address: DB5,R100
Source Entity: sensor.home_power_consumption
Name: Power Consumption Sync
```
Continuously sends your home's real-time power consumption to the PLC for monitoring or demand response logic.

**Binary sensor to PLC bit**
```
Address: DB1,X0.5
Source Entity: binary_sensor.front_door
Name: Front Door Status Sync
```
Writes the front door binary sensor state (`on`/`off`) to a PLC bit `DB1,X0.5`. When the door opens (state = `on`), the bit is set to `true`; when closed (state = `off`), it's set to `false`.

**Switch state to PLC bit**
```
Address: DB10,X5.2
Source Entity: switch.irrigation_zone_1
Name: Irrigation Zone 1 Sync
```
Mirrors a Home Assistant switch state to a PLC bit. Useful for monitoring HA automation states from the PLC or coordinating with PLC-based interlocks.

### Entity Attributes

Entity Sync items expose useful diagnostic attributes:

| Attribute | Description |
|-----------|-------------|
| `s7_address` | The PLC address being written to |
| `source_entity` | The entity ID being monitored |
| `source_state` | Current state of the source entity |
| `source_last_updated` | Timestamp when source entity last changed |
| `write_count` | Total number of successful writes since entity creation |
| `error_count` | Total number of failed write attempts |
| `entity_sync_type` | Type: `binary` (for BIT addresses), `time` (for TOD addresses) or `numeric` (for other types) |

Access these attributes in automations, scripts, or display them on dashboards to monitor Entity Sync performance.

### Sending time-of-day values

To send a local clock time to a Siemens DB, choose a `time.*` entity or a
time-only `input_datetime` as the source and use `DB2,TOD0` or
`DB2,TIME_OF_DAY0` as the destination. No value conversion is needed.
Valid states include `06:30`, `06:30:15` and `06:30:15.250000`. Dates,
timezone offsets and fractions finer than one millisecond are skipped.

For a LOGO! BCD WORD use the existing [LOGO! time conversion](value-conversions.md).
Entity Sync sends the source value on connection and after reconnection,
including when the entry has no polled tags. The diagnostic sensor shows the
last successful write. For direct PLC feedback and control use a
[Time entity](configuration.md#time).

### Data Type Handling

Entity Sync items automatically detect the PLC data type from the address and handle conversions:

- **BIT** (`DB#,X#.#`): Writes boolean values. The state string is mapped to `true`/`false` using an extended table that covers many Home Assistant entity domains:

  | True (→ PLC bit = 1) | False (→ PLC bit = 0) |
  |---|---|
  | `on`, `true`, `1`, `yes` | `off`, `false`, `0`, `no` |
  | `open`, `opening` (cover) | `closed`, `closing` (cover) |
  | `unlocked`, `unlocking` (lock) | `locked`, `locking`, `jammed` (lock) |
  | `armed_home`, `armed_away`, `armed_night`, `armed_vacation`, `armed_custom_bypass`, `arming`, `triggered`, `pending` (alarm) | `disarmed` (alarm) |
  | `home` (person / device_tracker) | `not_home` (person / device_tracker) |
  | `cleaning`, `returning` (vacuum) | `docked`, `idle`, `paused`, `error` (vacuum) |
  | `playing`, `buffering` (media_player) | `standby` (media_player) |
  | `above_horizon` (sun) | `below_horizon` (sun) |
  | `active` | `inactive` |

  Any state not in this table is converted numerically (non-zero = true, zero = false). Unrecognised non-numeric states skip the write and increment `error_count`.

- **REAL** (`DB#,R#`): Writes 32-bit floating-point values with full precision (IEEE 754 single precision)
- **LREAL** (`DB#,LR#`): Writes 64-bit floating-point values with double precision (IEEE 754 double precision)
- **INT/WORD** (`DB#,W#`): Converts to 16-bit integer (signed INT: -32768 to 32767, unsigned WORD: 0 to 65535)
- **DINT/DWORD** (`DB#,DW#`): Converts to 32-bit integer (signed DINT, unsigned DWORD)
- **BYTE** (`DB#,B#`): Converts to unsigned byte (0 to 255)

If the source state is invalid for the selected PLC type, Entity Sync skips the write and increments `error_count`.

### Behavior Notes

**Automatic type detection**
- Entity Sync items automatically detect if the PLC address is a BIT type and adapt their behavior and representation
- Binary Entity Syncs (BIT addresses) display `on`/`off` states with dynamic toggle switch icons
- Numeric Entity Syncs display numerical values with an upload icon

**Initial write**
- Entity Sync items perform an immediate write when first added to Home Assistant
- If the source entity is unavailable at startup, the write is skipped until the entity becomes available

**Change detection**
- Writes occur only when the source entity state actually changes
- No unnecessary PLC traffic when values remain stable

**Error handling**
- If a write fails (PLC disconnected, invalid data), the `error_count` increments
- The Entity Sync continues monitoring and will retry on the next state change
- Check entity attributes and Home Assistant logs for diagnostic information

**Performance**
- Entity Sync items use event-driven updates (no polling overhead)
- Write operations run asynchronously to avoid blocking other entities
- Multiple Entity Sync items operate independently

### When to Use Entity Sync vs. Number Entities

**Use Entity Sync when:**
- Source data comes from external integrations (weather, energy meters, etc.)
- You need one-way data flow from HA to PLC
- The value is calculated or derived from other entities
- You want to log write statistics and errors

**Use Number entity when:**
- You need bidirectional control (read and write)
- The PLC is the source of truth for the value
- You want direct user control with min/max/step validation
- The data originates from the PLC

**You can use both together:**
Combine a `number` entity (for PLC → HA data flow) with an `entity_sync` (for external data → PLC flow) to create complex data exchange patterns.

### Troubleshooting

**Writer shows unavailable**
- Check that the source entity exists and is available
- Verify PLC connection is active

**Error count increasing**
- Check Home Assistant logs for specific error messages
- Verify the source entity provides numeric values
- Confirm the PLC address is correct and accessible
- Ensure the PLC data type matches the values being written

**Values not updating in PLC**
- Verify the source entity is actually changing (check its history)
- Ensure the PLC data block is not write-protected
- Check that `write_count` is incrementing (confirms writes are succeeding)
- Monitor PLC program to ensure it's reading the address

---

## Services

The integration registers two services (actions) that can be used in
automations and scripts, or tested in **Developer tools → Actions**.

### `s7plc.write_multi`

Writes several values to the PLC in one batch. Use it to set a group of
addresses together, for example a recipe, without creating an entity for each
address.

| Field | Description |
|---|---|
| `entry_id` | The PLC entry to write to. In the UI, pick the PLC from the list. |
| `writes` | A list of `address` / `value` pairs. |

```yaml
action: s7plc.write_multi
data:
  entry_id: 0123456789abcdef0123456789abcdef
  writes:
    - address: "DB1,X0.0"
      value: true
    - address: "DB1,W10"
      value: 42
    - address: "DB1,REAL20"
      value: 3.14
```

Each value must fit the data type of its address. Values are written as given:
entity settings such as value conversions do not apply. Failed writes are
reported in the Home Assistant log.

> [!CAUTION]
> This service writes to any address you give it. Double-check addresses and
> data types, because a wrong offset overwrites other PLC data.

### `s7plc.health_check`

Performs a lightweight connectivity check against the PLC and writes the result
(success, latency and error, if any) to the Home Assistant log. It opens the
connection if needed, so it can be used to verify a PLC that has no entities.

```yaml
action: s7plc.health_check
data:
  entry_id: 0123456789abcdef0123456789abcdef
```

To find the `entry_id` for YAML, select the PLC in the UI mode of the action
editor and then switch to YAML mode.

---

## Manual Connection Control

With **Manual connection control** enabled in the
[connection settings](configuration.md#connection-settings-reference), the PLC
device gets an **Enable connection** switch.

- **Off**: the integration closes the PLC connection and stops every
  reconnection attempt. Entities follow their
  [availability policy](configuration.md#per-entity-availability).
- **On**: normal operation resumes.

Use it to free the PLC connection during maintenance or a program download, or
to silence a PLC that is switched off for a long time. The switch position is
kept across restarts. The connection binary sensor reports the current setting
in its `connection_enabled` attribute.

---

## Write Batching

With **Enable write batching** (on by default), writes issued within a 50 ms
window are combined into a single PLC request. This makes scenes and groups
that switch many entities at once noticeably faster and reduces the load on the
PLC. Disable it in the connection settings only if your PLC has problems with
multi-item write requests.

---

## Performance Metrics

The integration can optionally expose **14 diagnostic sensors** that report real-time connection health and communication statistics from the underlying `pyS7` library. These sensors appear under the **Diagnostic** section of the device page and require no manual entity configuration.

### Enabling Metrics

Metrics are **disabled by default**. To enable them:

1. During initial setup, check **"Enable performance metrics"** on the connection configuration step.
2. For an existing PLC, go to **Settings → Devices & Services → Siemens S7 → Configure** and enable the option.
3. The integration reloads and creates the 14 diagnostic sensors automatically.

### Available Sensors

#### Connection

| Sensor | Unit | Description |
|--------|------|-------------|
| **Connection Uptime** | s | Time since the current connection was established |
| **Connection Count** | — | Total number of successful connections |
| **Disconnection Count** | — | Total number of disconnections |

#### Operations

| Sensor | Unit | Description |
|--------|------|-------------|
| **Total Operations** | — | Total read + write operations performed |
| **Read Count** | — | Total read operations |
| **Write Count** | — | Total write operations |
| **Total Errors** | — | Total failed operations (reads + writes + timeouts) |

#### Quality

| Sensor | Unit | Description |
|--------|------|-------------|
| **Success Rate** | % | Percentage of operations that succeeded |
| **Error Rate** | % | Percentage of operations that failed |

#### Performance

| Sensor | Unit | Description |
|--------|------|-------------|
| **Avg Read Duration** | ms | Average time for a read operation |
| **Avg Write Duration** | ms | Average time for a write operation |
| **Operations Per Minute** | ops/min | Current throughput |

#### Data Transfer

| Sensor | Unit | Description |
|--------|------|-------------|
| **Total Bytes Read** | B | Cumulative bytes read from the PLC |
| **Total Bytes Written** | B | Cumulative bytes written to the PLC |

### Diagnostics Download

When metrics are enabled, the full metrics dictionary is also included in the Home Assistant diagnostics download (**Settings → Devices & Services → Siemens S7 → ⋮ → Download diagnostics**). This exposes additional internal counters (e.g., `last_read_duration`, `read_errors`, `write_errors`, `timeout_errors`) that are not surfaced as individual sensors but can be useful for advanced troubleshooting.

### Notes

- Metrics sensors become **available** only when the PLC connection is active. They show as unavailable during disconnections.
- Counter sensors (`Connection Count`, `Read Count`, `Total Errors`, etc.) use the `total_increasing` state class, so Home Assistant tracks long-term statistics correctly even after restarts.
- Duration sensors are converted from seconds to milliseconds for readability.
- Enabling metrics has negligible impact on performance — the data is already collected internally by `pyS7`.

---

## Next Steps

- Return to [Configuration Guide](configuration.md)
- Check [Examples](examples.md) for practical implementations
- See [Troubleshooting](troubleshooting.md) if you encounter issues
