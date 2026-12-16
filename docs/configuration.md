# Configuration Guide

Reference for every setting of the S7 PLC integration: the PLC connection, the
entity types and their fields, backups, and the options shared by all entities.

> [!TIP]
> Installing for the first time? Follow the step-by-step
> [Getting Started guide](getting-started.md) first, then come back here for the
> details.

## Contents

- [Where each setting lives](#where-each-setting-lives)
- [Adding a PLC](#adding-a-plc)
- [Connection types](#connection-types)
- [Connection settings reference](#connection-settings-reference)
- [On-demand connections](#on-demand-connections)
- [Changing the connection](#changing-the-connection)
- [Entity configuration](#entity-configuration)
- [Options shared across entity types](#options-shared-across-entity-types)
- [Export and import](#export-and-import)
- [Upgrading from 6.x](#upgrading-from-6x)

## Where each setting lives

Configuration is handled entirely through the Home Assistant UI. There is no
`configuration.yaml` section for this integration.

| Task | Where |
|---|---|
| Add a PLC | **Settings → Devices & Services → + Add integration → Siemens S7** |
| Change connection settings | **Settings → Devices & Services → Siemens S7 → Configure** |
| Add, edit, delete entities | **S7 PLC** in the sidebar ([Side Panel](sidepanel.md)) |
| Back up and restore entities | Side Panel → **Advanced YAML** |
| Connection status and diagnostics | Side Panel → connection badge |

The Side Panel is available to administrators once at least one PLC entry is
loaded. Do not edit Home Assistant's internal config-entry storage manually.

## Adding a PLC

1. Go to **Settings → Devices & Services** and select **+ Add integration**.
2. Search for **Siemens S7** and select it.
3. Choose the **Connection Type** (Rack/Slot or TSAP) and the **PLC family**.
4. Pick one of the discovered hosts or type the PLC address, then fill in the
   connection parameters.
5. Submit. The integration tests the connection and creates the PLC entry only
   if the test succeeds.
6. Open **S7 PLC** from the sidebar to add entities.

The [Getting Started guide](getting-started.md#4-add-your-plc-to-home-assistant)
explains each screen in detail. You can add several PLCs by repeating these
steps; a PLC with the same host and connection parameters cannot be added twice.

### PLC family

| Family | Controllers | Compatible connection types |
|---|---|---|
| **SIMATIC S7** | S7-300, S7-400, S7-1200, S7-1500 | Rack/Slot, TSAP |
| **LOGO! 0BA7** | LOGO! 0BA7 | TSAP only |
| **LOGO! 0BA8** | LOGO! 8 | Rack/Slot, TSAP |
| **LOGO! 9** | LOGO! 9 | Rack/Slot, TSAP |

Selecting a LOGO! family enables LOGO! addresses such as `I1`, `AQ2` or `VW10`
in the entity editor (see [LOGO! addressing](addressing.md#logo-addressing)) and
prefills the usual slot or TSAP values. The family can be changed later in the
connection options.

### Host discovery

When the connection form opens, the integration looks for devices with TCP port
102 open on the local networks of Home Assistant (up to 256 addresses) and
proposes them in the **Host** list. PLCs that are already configured are not
listed. Discovery is only a convenience: you can always type an IP address or
hostname, which is required when the PLC is on another subnet.

## Connection Types

The integration supports two connection methods. The method is chosen when the
PLC is added and **cannot be changed afterwards**; to switch, add the PLC again
as a new entry.

### Rack/Slot Connection (Default)

The standard method, using the rack and slot of the CPU.

| Controller | Rack | Slot |
|---|---|---|
| S7-1200 / S7-1500 | 0 | 1 |
| S7-300 / S7-400 | 0 | 2 (verify in the hardware configuration) |
| LOGO! 8 (0BA8) / LOGO! 9 | 0 | 2 |
| LOGO! 0BA7 | not supported; use TSAP | |

### TSAP Connection

TSAP (Transport Service Access Point) addressing identifies the two ends of the
connection explicitly.

**When to use TSAP:**
- **LOGO! 0BA7** (required)
- Connections through communication processors (CP) or gateways
- Installations where the PLC is configured with explicit TSAP values

**Parameters:**
- **Local TSAP**: identifier of the client (Home Assistant), format `XX.YY`
- **Remote TSAP**: identifier of the PLC, format `XX.YY`

**Common values:**
- LOGO! 0BA7: local `10.00`, remote `10.01`
- S7-300/400: often local `01.00`, remote `01.02` or `01.01`

The values must match the PLC configuration; check the hardware configuration
or the system documentation.

## Connection settings reference

These fields appear when the PLC is added and in the connection options.

| Field | Default | Range | Description |
|-------|---------|-------|-------------|
| **Name** | `S7 PLC` | | Device name, used as the prefix of entity names. |
| **Host** | | | IP address or hostname of the PLC. |
| **Port** | 102 | | ISO-on-TCP port. |
| **Rack** / **Slot** | 0 / 1 | | Rack/Slot connections only. |
| **Local TSAP** / **Remote TSAP** | `01.00` / `01.01` | | TSAP connections only. |
| **PLC family** | SIMATIC S7 | | See [PLC family](#plc-family). |
| **Connection type** | PG | PG, OP, S7 Basic | The S7 connection resource requested from the PLC. Use OP or S7 Basic when the PG connections of the PLC are taken by other tools. |
| **Scan interval (s)** | 1 | 0.05–3600 | Default polling interval. Entities can override it. |
| **Operation timeout (s)** | 5.0 | 0.5–120 | Maximum time allowed for a single read/write cycle before a retry. |
| **Retry attempts** | 3 | 0–10 | Retries before the operation is considered failed. |
| **Retry backoff start (s)** | 0.5 | 0.1–30 | Delay before the first retry. |
| **Retry backoff max (s)** | 2.0 | 0.1–120 | Maximum delay between retries. |
| **Optimize batch reads** | On | | Consolidates read requests. See below. |
| **Enable write batching** | On | | Groups writes issued within a 50 ms window into one PLC request. Useful for scenes and bulk operations. |
| **Enable performance metrics** | Off | | Adds diagnostic sensors with communication statistics. See [Performance Metrics](advanced-features.md#performance-metrics). |
| **Manual connection control** | Off | | Adds an **Enable connection** switch that suspends the PLC connection and the reconnection attempts. See [Manual connection control](advanced-features.md#manual-connection-control). |

### About Optimized Batch Reads

When enabled, the integration uses pyS7's optimized read mode, which
consolidates multiple read requests into fewer operations. This can
significantly improve performance when reading many tags. Some older PLCs or
specific network configurations do not handle it properly. If you experience
intermittent read failures or incorrect values, disable this option.

### Network Profile Guidelines

Use the following guidelines based on the typical round-trip latency between Home Assistant and the PLC:

| Network profile | Typical latency | Suggested timeout | Suggested retries | Suggested backoff (start → max) |
|-----------------|-----------------|-------------------|-------------------|-------------------------------|
| **Local/LAN** | < 20 ms | 3–5 s | 2–3 | 0.3 s → 2 s |
| **VPN / Remote site** | 20–100 ms | 6–8 s | 3–4 | 0.5 s → 4 s |
| **High-latency / Cellular** | > 100 ms | 8–12 s | 4–5 | 1.0 s → 6 s |

Higher values delay error reporting and entity updates. Lower values improve
responsiveness but can cause frequent reconnects on congested networks.

## On-demand Connections

The integration opens the PLC connection when communication is needed, rather
than keeping a connection open solely because a PLC entry exists. This applies
to both S7 PLCs and LOGO! devices.

- During setup, a temporary connection verifies the supplied parameters and is
  then closed.
- The operational connection is opened when a configured entity needs to read
  data, a write operation is requested, or an explicit health check is run.
- A newly added PLC with no configured entities therefore normally shows
  **Disconnected** in the panel and in the connection binary sensor. This is
  expected and does not mean that the setup test failed.
- Adding an entity with a polled PLC address starts reads and establishes the
  connection automatically, provided communication is enabled and the PLC is
  reachable. Command-only entities may wait until their first operation.

The connection indicator reports the current operational connection, not the
result of the setup test. No background probe is added just to keep an otherwise
unused PLC connected. If communication has been manually disabled, enable it
before requesting PLC operations.

This is an on-demand **opening** policy: the connection is not closed after each
read or write, and it is not guaranteed to close when there are no entities. For
example, a service call or health check can open a connection without any
configured entities.

## Changing the Connection

You can edit the connection settings at any time:

1. Open **Settings → Devices & Services → Siemens S7**.
2. Select **Configure** on the PLC entry.
3. Modify any field of the
   [connection settings reference](#connection-settings-reference).
4. Submit. The new connection is tested before it is saved.

The Rack/Slot ↔ TSAP method itself cannot be changed here. **Configure** does
not manage entities.

## Entity Configuration

> [!IMPORTANT]
> Entities are managed only in the **S7 PLC Side Panel**. The entity editor that
> existed in the integration options before version 7.0.0 has been removed.

Open **S7 PLC** in the Home Assistant sidebar. Each entity can be edited with a
visual form or as YAML; the field names below are the labels of the visual form.
The [Side Panel Guide](sidepanel.md) describes the editor itself.

### Adding Entities

1. Open the Side Panel and select the PLC.
2. Select the entity type in the category list, then **Add &lt;type&gt;** (for
   example **Add sensor**).
3. Complete the visual editor, or use its YAML mode.
4. Select **Save changes**.

### Entity Type Details

**Note**: The **Name** field is optional for all entity types. If omitted, the integration automatically generates a name based on the PLC address (e.g., "DB1 X0.0" for address `DB1,X0.0`). This auto-generated name is then combined with the PLC device name by Home Assistant.

#### Switch and Light (On/Off)

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **State Address**: PLC address to read the actual state; optional when an OFF pulse address is configured
- **Command Address**: PLC address to write commands (defaults to state address if omitted)
- **Sync State**: Enable to automatically synchronize external PLC state changes back to the command address (see [Advanced Features](advanced-features.md#state-synchronization))
- **Pulse Command Mode**: When enabled, sends a pulse (ON then OFF) instead of a continuous state. Useful for bistable relays, flip-flop circuits, or momentary button control
- **Single-fire Command Mode**: Writes `True` once when the requested on/off state differs from the read state. The PLC must reset the command bit. No delay or `False` write; mutually exclusive with sync and pulse modes. Disabled by default
- **OFF Address** (optional, shown in Pulse Command Mode): Set it only if switching off requires a different output. Otherwise leave it empty to keep using one command address. See [pulse control with an OFF address](advanced-features.md#optional-off-pulse-address).
- **Pulse Duration**: Duration of the pulse in seconds (0.1-60s, default: 0.5s). Used in Pulse Command Mode

#### Dimmer Light

A brightness-controlled light entity using `ColorMode.BRIGHTNESS`. A dimmer light combines a boolean on/off address with a separate brightness address.

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **State Address**: PLC address to read the boolean on/off state (required)
- **Command Address**: PLC address to write the boolean on/off command (defaults to state address if omitted)
- **Brightness State Address**: PLC address to read the current brightness level (numeric). **Required to enable dimmer mode**
- **Brightness Command Address**: PLC address to write the brightness level (defaults to brightness state address if omitted)
- **Brightness conversion**: Maps the PLC brightness range to Home Assistant's 0–255 range. It is optional for registers that already hold 0–255. Set the PLC minimum and maximum, for example 0–100 when the PLC works in percent or 0–27648 for an analog output. A signed byte (`SINT`) requires a conversion that fits −128 to 127. If you choose expressions, enter both the read and write expressions even when one register handles both directions. See [Brightness value conversions](#brightness-value-conversions)
- **Sync State**: Enable to automatically synchronize external PLC state changes back to the command address (see [Advanced Features](advanced-features.md#state-synchronization)). Applies to the boolean on/off state
- **Pulse Command Mode**: When enabled, sends a pulse (ON then OFF) instead of a continuous state. Useful for bistable relays or flip-flop circuits. Applies to the boolean on/off state
- **Single-fire Command Mode**: Writes `True` once when the requested on/off state differs from the read state. The PLC must reset the command bit. No delay or `False` write; mutually exclusive with sync and pulse modes. Disabled by default
- **OFF Address** (optional, shown in Pulse Command Mode): Set it only if switching off requires a different output. Otherwise leave it empty to keep using one command address. See [pulse control with an OFF address](advanced-features.md#optional-off-pulse-address).
- **Pulse Duration**: Duration of the pulse in seconds (0.1-60s, default: 0.5s). Used in Pulse Command Mode

#### RGB and RGBW lights

In the panel, choose **Lights → Add light → RGB** or **RGBW**. Home Assistant
shows one light with a power button, a master brightness slider and a color
picker. Choose RGBW for fixtures with a separate white channel.

<p align="center">
  <img src="images/entities/light-type.png" alt="Light type section of the light editor with the On/Off, Dimmable, RGB and RGBW cards" width="800">
</p>

The **Color channels** section then asks for the **PLC color range** (0–255
for DMX bytes, 0–100 % for percentages) and one command address per color.

<p align="center">
  <img src="images/entities/light-color-channels.png" alt="Color channels section with the PLC color range and the red command and feedback addresses" width="800">
</p>

Configure power and brightness as for a dimmer. For each color, enter the PLC
command address. The integration reads that same register for feedback unless
you also set a separate state address. Point feedback at the values updated
by wall controls so Home Assistant can follow local changes.

Use separate registers for brightness and each color. The command and feedback
for one channel may use the same typed register or two disjoint registers.
For example, `DB1,WORD8` and `DB1,WORD9` overlap at byte 9. Keep power and
availability bits outside these registers. Turning the light off only sends
the power command and leaves the brightness and color registers unchanged.

For example, this RGBW light uses a percentage master dimmer and four DMX
component bytes. The red channel has a separate feedback register.

```yaml
lights:
  - name: Living room RGBW
    state_address: "DB1,X0.0"
    brightness_state_address: "DB1,B1"
    value_conversions:
      brightness:
        type: linear_scale
        plc_min: 0
        plc_max: 100
        ha_min: 0
        ha_max: 255
        clamp: true
    color_scale: 255
    red_command_address: "DB1,B2"
    green_command_address: "DB1,B3"
    blue_command_address: "DB1,B4"
    white_command_address: "DB1,B5"
    red_state_address: "DB1,B6"
```

Omit both white addresses for RGB. Use `color_scale: 100` if the PLC stores all
color components as percentages. Each component needs its own numeric register
that covers the selected range. A brightness-only command writes the master
dimmer and leaves the color components in the PLC. The PLC applies master
brightness to the fixture.

The entity card in the panel shows the configured light type, and Home
Assistant offers the brightness slider and the color picker:

<p align="center">
  <img src="images/entities/light-rgbw-card.png" alt="Light card in the side panel with the RGBW badge" width="760">
</p>

<p align="center">
  <img src="images/entities/light-rgbw-more-info.png" alt="Home Assistant light dialog with brightness slider and color presets" width="380">
</p>

#### Cover (Traditional Open/Close)

The cover editor starts with the **Control type**: **Open / Close**,
**Position 0–100%** or **Single button**.

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Open Command Address**: Address to command cover open
- **Close Command Address**: Address to command cover close
- **Position Feedback**: Choose timed estimation, only the fully-open limit
  switch, only the fully-closed limit switch, both limit switches, or a mapped
  PLC status word. The selected limit-switch fields are required for the
  corresponding single/both mode.
- **Movement Feedback**: Optionally report opening, closing, and stopped state
  from individual BIT addresses or from the same mapped PLC status word.
- **Status Word Values**: Map distinct integer values to open, closed, opening,
  closing, and stopped states when status-word feedback is selected.
- **Operate Time**: Time in seconds to automatically reset command outputs (default: 60s)

#### Cover (Position-Based)

Position-based covers use a 0–100% numeric range instead of separate open/close commands.

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Position State Address**: PLC address to read the current position (0–100)
- **Position Command Address**: PLC address to write the target position (defaults to state address if omitted)
- **Invert Position**: When enabled, inverts the position scale (PLC 0 = HA 100 and vice versa)
- **Position Feedback**: Choose the reported position value (the default -
  "closed" is the position reading 0, no separate source needed), only the
  fully-open limit switch, only the fully-closed limit switch, both limit
  switches, or a mapped PLC status word. The selected limit-switch fields are
  required for the corresponding single/both mode.
- **Movement Feedback**: Optionally report opening, closing, and stopped state
  from individual BIT addresses or from the same mapped PLC status word,
  independent of the Position Feedback choice.
- **Status Word Values**: Map distinct integer values to open, closed, opening,
  closing, and stopped states when status-word feedback is selected.
- **Device Class**: Optional cover device class (e.g., `shutter`, `blind`, `garage`)

**Stop command**: For position-based covers, the **Stop** action writes the current actual position to the target position register, effectively halting the movement at the current point

**Optional stop and tilt**: A dedicated **Stop command address** can be pulsed
instead (with its own pulse duration), and a **Tilt state/command address**
adds 0–100 tilt control for slatted blinds.

#### Cover (Single Button)

For drives controlled by one push-button input that cycles through
open / stop / close / stop.

- **Open Command Address**: The single PLC address that is pulsed for every command
- **Single-button pulse duration**: Length of the pulse (default: 0.5 s)
- **Movement Feedback**: Required. The integration needs to know whether the
  cover is opening, closing or stopped to send the right pulses for a command;
  with a status word, a *stopped* value must be mapped

#### Button

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Address**: PLC address to pulse
- **Pulse Time**: Duration of the pulse in seconds (supports decimal values, e.g., `0.1` for 100ms, `1` default, up to 60s)

#### Sensor

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Address**: PLC address to read
- **Device Class**: Optional sensor device class for proper display
  - To remove a previously set device class, select **"No device class"** from the dropdown
- **Unit of Measurement** and **State Class**: Optional; by default they follow the device class
- **Value conversion**: Optional multiplier, linear scale, enumeration or custom expression applied to the raw PLC value (e.g., a multiplier of `0.1` to convert tenths to units). See [Value Conversions](value-conversions.md)
- **REAL Precision**: Number of decimal places for REAL values

#### Number

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Address**: PLC address to read
- **Command Address**: PLC address to write (optional, defaults to read address)
- **Display Mode** (`mode`, optional): `auto` (default, Home Assistant chooses), `box` (numeric input), or `slider`. Select it in the side panel or set it in YAML, for example `mode: box`. It only changes the display, keeping limits, step and PLC writes unchanged.
- **Device Class**: Optional number device class
  - To remove a previously set device class, select **"No device class"** from the dropdown
- **Min/Max/Step**: Value constraints for Home Assistant (automatically clamped to PLC data type limits)
- **REAL Precision**: Number of decimal places for REAL values
- **Value conversion**: Optional multiplier, linear scale or custom expression between the raw PLC value and Home Assistant (e.g., a multiplier of `0.1` to convert tenths to units). The conversion is applied in reverse when writing, and Min/Max/Step are always expressed in Home Assistant units. See [Value Conversions](value-conversions.md)

#### Select

Maps numeric PLC values to named options, so operating modes, fan speeds,
duty/standby pump selection and similar single-choice values can be picked
from a dropdown instead of a raw number.

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Address**: PLC address to read the current value (must be a discrete numeric type: BYTE, WORD, DWORD, SINT, USINT, INT, DINT, or TIME)
- **Command Address**: PLC address to write (optional, defaults to read address)
- **Options Map**: `value:label` pairs separated by `;`, for example:

  ```
  0:Off;1:Pump A;2:Pump B
  ```

  Each PLC value maps to the option shown in Home Assistant. Values must be
  unique integers within the range of both the state and command PLC data types, and labels must be
  unique and cannot contain `;` or newlines. TIME option values are expressed in
  seconds, consistently with the sensor and number entities. If the PLC reports a value that is not in the map, the entity state
  becomes unknown until a mapped value is read again.

#### Text

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Address**: PLC address to read (must be STRING or WSTRING type)
- **Command Address**: PLC address to write (optional, defaults to read address)
- **Pattern**: Optional regex pattern for input validation (e.g., `^[A-Z0-9]{1,10}$` for uppercase alphanumeric)
- **Min/Max Length**: Automatically determined from PLC string length declaration

#### Binary Sensor

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Address**: PLC address to read
- **Device Class**: Optional binary sensor device class
  - To remove a previously set device class, select **"No device class"** from the dropdown
- **Invert State**: Inverts the sensor state (PLC True → Off, PLC False → On). Useful for NC (Normally Closed) contacts or when PLC logic is inverted
- **Numeric comparison** (optional): Instead of reading a bit, compare a numeric PLC value with a threshold. See [Numeric comparison binary sensors](sidepanel.md#numeric-comparison-binary-sensors)

#### Climate (Direct Control)

Direct control mode: Home Assistant manages heating/cooling outputs while reading the current temperature from the PLC.

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Current Temperature Address**: PLC address to read the current temperature (REAL)
- **Heating Output Address**: PLC boolean address for the heating relay (optional if cooling is set)
- **Cooling Output Address**: PLC boolean address for the cooling relay (optional if heating is set)
- **Heating Action Address** (optional): PLC address to read actual heating status feedback
- **Cooling Action Address** (optional): PLC address to read actual cooling status feedback
- **Min Temperature**: Minimum allowed target temperature (default: 7.0°C)
- **Max Temperature**: Maximum allowed target temperature (default: 35.0°C)
- **Temperature Step**: Step increment for temperature adjustments (default: 0.5°C)

The entity exposes a `climate_type` attribute set to **"Direct Control"**.

#### Climate (Setpoint Control)

Setpoint control mode: the PLC manages heating/cooling autonomously; Home Assistant only reads temperatures and writes the target setpoint.

- **Name** (optional): Custom friendly name for the entity. If not provided, a name is generated from the address
- **Current Temperature Address**: PLC address to read the current temperature (REAL)
- **Target Temperature Address**: PLC address to read/write the target setpoint (REAL)
- **Preset Mode Address** (optional): PLC address to write HVAC mode commands.
- **On/Off Address** (optional): Separate boolean enable address. The integration
  writes `false` for OFF and `true` for every enabled HVAC mode. This is useful
  when the PLC's mode register has no native OFF value.
- **Bidirectional Preset Mode**: Read the preset mode address back from the PLC,
  so changes made by an HMI or PLC program are reflected in Home Assistant. It
  is disabled by default to preserve write-only command-register behavior.
- **Preset mode values**: Map Home Assistant's OFF, HEAT, COOL, HEAT_COOL, AUTO,
  DRY, and FAN_ONLY modes to the integer codes expected by the PLC. The defaults
  are `0`, `1`, `2`, and `3` for the first four modes; AUTO, DRY, and FAN_ONLY
  are disabled by default. Leave any mapping empty to hide/disable that mode.
- **HVAC Status Address** (optional): PLC address used to report the current HVAC
  action independently from the commanded mode.
- **HVAC status values**: Map one or more comma-separated PLC integers to OFF,
  HEATING, COOLING, IDLE, DRYING, FAN, PREHEATING, or DEFROSTING. Defaults are
  `0`, `1`, and `2` for OFF, HEATING, and COOLING. Unmapped values fall back to
  IDLE. If no status address is provided, the action is estimated by comparing
  current and target temperatures.
- **Min Temperature**: Minimum allowed target temperature (default: 7.0°C)
- **Max Temperature**: Maximum allowed target temperature (default: 35.0°C)
- **Temperature Step**: Step increment for temperature adjustments (default: 0.5°C)

The entity exposes a `climate_type` attribute set to **"Setpoint Control"**.

Preset-mode values must be unique only when a **Preset Mode Address** is configured
and **Bidirectional Preset Mode** is enabled. In write-only configurations, the
same PLC value may be assigned to multiple modes. A status code cannot be assigned
to two different HVAC statuses. The Side Panel rejects ambiguous mappings before
saving.

#### Time

Choose **Time** in the S7 PLC panel to expose a writable local time of day.
Use a Siemens DB address such as `DB1,TOD0` or `DB1,TIME_OF_DAY0` for a
four-byte clock with millisecond precision. For LOGO!, choose a BCD WORD
such as `VW4`. The panel stores it as `DB1,WORD4` and decodes `0x0630` as
06:30. Invalid BCD feedback gives an unknown state.

<p align="center">
  <img src="images/entities/time-editor.png" alt="Time entity editor with a TIME_OF_DAY state address and the current value 06:30:00" width="800">
</p>

The optional command address defaults to the state address. Separate registers
must use the same format and must not overlap. The entity displays PLC feedback
after a write. Reading the PLC never sends a command.

Example from the panel's advanced YAML editor

```yaml
times:
  - name: Morning start
    address: DB1,TOD0
    command_address: DB1,TOD4
  - name: Evening stop
    address: DB1,WORD8
```

Set a clock from a Home Assistant automation

```yaml
action: time.set_value
target:
  entity_id: time.morning_start
data:
  time: "06:30:00"
```

Use whole seconds in service strings. LOGO! BCD requires zero seconds.
For millisecond values, [Entity Sync](advanced-features.md#entity-sync)
can send a time-only state to a TOD address. No timezone conversion or
PLC system clock adjustment takes place.

Existing Number entities using raw BCD or the `logo_time_bcd` conversion
keep their IDs and numeric behavior. No migration is required. The
[Schedule card](schedule-card.md) accepts all three representations.

#### Entity Sync

- **Address**: PLC address where values will be written
- **Source Entity**: Home Assistant entity to monitor
- See [Advanced Features](advanced-features.md#entity-sync) for detailed documentation

#### Alarm Group

Monitors a contiguous range of DB or M bits and creates one sensor with the
number of active alarms plus one `problem` binary sensor.

- **First bit** / **Last bit**: The range to monitor (up to 8192 bits)
- **Active value**: `1` for active-high alarms, `0` for active-low
- **Alarm list**: Optional descriptions and exclusions for individual bits
- See [Alarm groups](sidepanel.md#alarm-groups) for detailed documentation

### Editing Entities

Open the Side Panel, select the PLC and the entity type, and click the entity
card. Modify the pre-filled values and select **Save changes**. To change the
same setting on many entities, use the
[bulk editor](sidepanel.md#bulk-editing).

### Removing Entities

In the Side Panel, use **Delete** in the card's **⋮** menu, or choose **Select**,
pick several cards and use **Delete selected**. Confirm the deletion; the
integration reloads automatically.

## Options shared across entity types

### Per-Entity Scan Interval

Every entity lets you override the **scan interval** just for that entity. Leave the field empty to inherit the PLC default defined during setup. This allows you to poll critical values more frequently while keeping less important tags at a slower rate.

### Per-entity availability

User-configured entities may select one of three availability policies. Omitting
`availability_mode` uses the backwards-compatible `connection` policy, which
requires both a PLC connection and valid entity data. `always` keeps the entity
available with its last known (and potentially stale) state even while the PLC is
disconnected. Commands are still rejected while disconnected. `bit` additionally
requires a BIT value read from `availability_address` to be exactly true; a cached
true bit can never make an entity available without a PLC connection.

With `always`, the last readings are saved using Home Assistant's restore-state
storage and restored after a restart or integration reload, including when the
connection is manually disabled. Sensors, numbers, binary sensors, switches,
text, selects, lights (including brightness), covers (including position/tilt)
and climates retain their displayed values. Timed covers retain their last
assumed open/closed position; pending movements and timers are not resumed.
Buttons have no PLC state to restore.
Entity Sync restores its last successfully written value for display, while
still resynchronizing the current source entity normally on reconnection.

Restored readings are display-only: they do not count as fresh PLC feedback or
trigger state synchronization. The next PLC readings take precedence. Commands
that depend on restored feedback wait for fresh readings. Values remain unknown
when no saved reading exists: connect to the PLC
at least once to populate the saved values. Changing the entity configuration
invalidates its old snapshot so values from a different address or conversion
are not reused. Normal HA shutdown saves the snapshot; abrupt power loss may
restore the last periodic HA snapshot instead.

```yaml
name: Motor ready
address: DB1,X0.0
availability_mode: bit
availability_address: DB1,X10.0
```

Availability addresses use the normal read optimizer and may deliberately be
shared by multiple entities. They may also equal another address on the same
entity: each internal topic retains its own meaning while the coordinator can
coalesce the physical read.

### Siemens `TIME` durations

The Siemens `TIME` datatype is supported for **sensor**, **number**, and **select** entities.
It is a signed 32-bit duration stored by the PLC in milliseconds, while Home
Assistant always displays and configures it in seconds. It must not be confused
with Home Assistant's time-of-day entity.

* Reads divide the PLC value by 1000: `TIME#1500ms` is `1.5 s`, `TIME#1s` is
  `1.0 s`, and `TIME#-250ms` is `-0.25 s`.
* Select mappings also use integer seconds and require an exact match; an
  unmapped fractional duration has no current option.
* Number writes multiply seconds by 1000 and round to the nearest millisecond:
  `2.345 s` is written as `2345 ms`.
* Negative durations are supported. The complete range is
  `-2147483.648 s` through `2147483.647 s`, with native `0.001 s` resolution.
* `min_value`, `max_value`, and `step` on a `TIME` number are expressed in
  seconds. When omitted, the signed TIME range and a `0.001 s` step are used.
* A `value_conversions.value` conversion is applied after conversion to seconds
  on reads and reversed before conversion to milliseconds on writes.

Use an address such as `DB1,TIME0`. `TIME` is not accepted for entity
platforms other than sensor, number, and select. For a local clock value, use [Time](#time) with `TOD`. The `LTIME` duration type remains unsupported.

### Value conversion

Numeric PLC addresses can use centralized, per-channel conversions without
changing address syntax. See [PLC value conversions](value-conversions.md) for
the channel matrix, YAML schema, converter semantics and legacy compatibility.

#### Brightness value conversions

The logical brightness exposed by every light is always 0–255. A linear
brightness conversion lets you edit only the PLC minimum and maximum (for
example 0–1000); its Home Assistant minimum 0, maximum 255, and clamping are
fixed. Multiplier and custom-expression results are likewise clamped before
being exposed to Home Assistant, while writes are clamped before conversion.
Existing legacy brightness settings are automatically migrated to the same
bidirectional linear conversion without applying it twice.

## Export and Import

The whole entity configuration of a PLC can be saved to a YAML file and
restored, for example to keep a backup or to copy entities to another Home
Assistant instance.

### Exporting an Entity Backup

1. Open **Advanced YAML** in the Side Panel header.
2. Select **Download backup** to download the configuration stored in Home
   Assistant. **Export current YAML** downloads the text currently shown in the
   editor instead, including edits you have not saved.

The file contains every configured entity grouped by type (`sensors`,
`binary_sensors`, `switches`, `covers`, `buttons`, `lights`, `numbers`,
`selects`, `texts`, `climates`, `entity_sync`, and `alarm_groups`) together with
addresses, limits, scan intervals, and other entity settings.

### Importing an Entity Backup

1. Open **Advanced YAML** for the target PLC and select **Import YAML**.
2. Choose the `.yaml` or `.yml` backup. This only loads it into the editor.
3. Review it, then select **Save changes** to apply it.

**Important Notes:**
- Saving the complete configuration replaces every entity list atomically. If
  any entity is invalid, nothing is saved.
- Options unrelated to entity lists, including connection settings, are preserved.
- A backup contains entities only; it does not include or restore connection settings.
- Valid UIDs are retained when a backup is restored to the same PLC entry. When
  importing into another entry, or when UIDs are missing or duplicated, safe
  UIDs are generated.

## Upgrading from 6.x

Version 7.0.0 moved entity management from the integration options to the Side
Panel. Existing configurations are retained and require no manual migration:
entities, their settings and their UIDs are unchanged. After upgrading, manage
entities in the Side Panel; **Configure** continues to edit connection settings.
Before a major upgrade, download an entity backup from **Advanced YAML**.

## Next Steps

- Learn about [S7 Addressing](addressing.md)
- Explore [Advanced Features](advanced-features.md) like State Synchronization, Entity Sync, and Performance Metrics
- Check [Examples](examples.md) for common use cases
