# Examples

Practical examples and use cases for the S7 PLC integration. All entities are
created in the **S7 PLC** side panel: select the entity type in the category
list, choose **Add &lt;type&gt;**, fill in the fields and select **Save
changes**. If you have not added a PLC yet, start with the
[Getting Started guide](getting-started.md).

## Contents

- [Basic entity configuration](#basic-entity-configuration)
- [Practical use cases](#practical-use-cases)
- [Polling interval optimization](#polling-interval-optimization)
- [Export/import example](#exportimport-example)
- [Advanced patterns](#advanced-patterns)
- [Tips and best practices](#tips-and-best-practices)

## Basic Entity Configuration

**Note**: All examples include a **Name** field for clarity, but this field is optional. If you omit the name, the integration automatically generates one based on the address (e.g., `DB1,X0.0` becomes "DB1 X0.0").

### Adding a Light Entity (On/Off)

1. Open the **S7 PLC Side Panel** from the sidebar and select the PLC.
2. Select **Lights**, choose **Add light**, keep the light type **On/Off**, and enter:
   - **State Address**: `DB1,X0.0` (reads actual lamp status)
   - **Command Address**: `DB1,X0.1` (sends on/off commands)
   - **Name**: "Workshop Main Light"
   - **Sync State**: Enable if physical switches exist
3. Select **Save changes** to create the entity.

### Adding a Dimmer Light Entity

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Lights**, choose **Add light**, set the light type to **Dimmable** and enter:
   - **State Address**: `DB5,X0.0` (reads boolean on/off state from PLC)
   - **Command Address**: `DB5,X0.1` (writes boolean on/off command to PLC)
   - **Brightness State Address**: `DB5,W10` (reads current brightness from PLC, e.g. 0–100)
   - **Brightness Command Address**: `DB5,W12` (writes brightness value to PLC)
   - **Brightness conversion**: linear scale with PLC range `0`–`100` (the PLC works in percent; no conversion is needed if the PLC uses 0–255)
   - **Name**: "Office Desk Lamp"
3. Select **Save changes**.

The dimmer light entity provides a brightness slider in Home Assistant. The integration maps between Home Assistant's 0–255 brightness range and the PLC range of the brightness conversion. Without a **Brightness State Address**, the light acts as a simple on/off light.

### Adding an RGBW Light Entity

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Lights**, choose **Add light**, set the light type to **RGBW** (or **RGB** without a white channel) and enter:
   - **State Address**: `DB5,X20.0` (on/off)
   - **Brightness State Address**: `DB5,B21` (master dimmer)
   - **Brightness conversion**: linear scale with PLC range `0`–`100` if the dimmer works in percent
   - **PLC color range**: `0–255` for DMX bytes, or `0–100 %`
   - **Red / Green / Blue / White command**: `DB5,B22`, `DB5,B23`, `DB5,B24`, `DB5,B25`
   - **Name**: "Living room RGBW"
3. Select **Save changes**.

Home Assistant shows one light with a brightness slider and a color picker. Add a **feedback** address to a color only when the PLC reports the value in a different register. Each color and the brightness need their own register. See [RGB and RGBW lights](configuration.md#rgb-and-rgbw-lights).

### Adding a Time Entity

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Times**, choose **Add time** and enter:
   - **State Address**: `DB1,TOD0` on an S7 controller (data type **TIME_OF_DAY**), or `VW4` on a LOGO! (BCD hours and minutes)
   - **Name**: "Morning start"
3. Select **Save changes**.

The entity appears as `time.*` and can be changed from a dashboard, with the `time.set_value` action, or in the [Schedule Card](schedule-card.md). See [Time](configuration.md#time).

### Adding a Number Entity

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Numbers**, choose **Add number** and configure:
   - **Address**: `DB10,I0` (signed INT for temperature setpoint, -32768 to 32767)
   - **Command Address**: Leave blank (uses same address for read/write)
   - **Min**: 15.0
   - **Max**: 30.0
   - **Step**: 0.5
   - **Name**: "HVAC Temperature Setpoint"
3. Submit to create the entity.

Note: Use `DB10,I0` for signed INT or `DB10,W0` for unsigned WORD. Any limits that fall outside the PLC data type range are automatically clamped to the closest valid value.

### Adding a Binary Sensor

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Binary sensors**, choose **Add binary sensor** and configure:
   - **Address**: `DB5,X2.3` (door contact)
   - **Device Class**: door
   - **Name**: "Main Entrance Door"
3. Save the configuration.

### Adding a Sensor

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Sensors**, choose **Add sensor** and configure:
   - **Address**: `DB20,R100` (REAL for temperature)
   - **Device Class**: temperature
   - **REAL Precision**: 1 (one decimal place)
   - **Name**: "Tank Temperature"
3. Save the configuration.

### Adding a Button Entity

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Buttons**, choose **Add button** and configure:
   - **Address**: `DB3,X10.5` (pulse output for reset)
   - **Pulse Time**: 1.0 (1 second pulse)
   - **Name**: "System Reset"
3. Save the configuration.

When pressed in Home Assistant, the button sends a 1-second pulse to the PLC address.

### Adding a Text Entity

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Texts**, choose **Add text** and configure:
   - **Address**: `DB15,S0.20` (STRING with max 20 characters, Latin-1)
   - **Command Address**: Leave blank (uses same address)
   - **Pattern**: `^[A-Z0-9 ]{1,20}$` (optional regex for uppercase alphanumeric with spaces)
   - **Name**: "Operator Name"
3. Save the configuration.

The text entity allows reading and writing STRING/WSTRING values from the PLC. Min/max length is automatically determined from the PLC tag declaration.

### Adding a WString Text Entity (Unicode)

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Texts**, choose **Add text** and configure:
   - **Address**: `DB20,WS0.30` (WSTRING with max 30 characters, Unicode UTF-16)
   - **Command Address**: Leave blank (uses same address)
   - **Name**: "Product Description (Multilingual)"
3. Save the configuration.

**Note**: STRING uses Latin-1 (1 byte per character), which covers Western European accented characters. Use WString (`WS`) for any other text (e.g., Chinese, Arabic, `€`, emoji); it uses UTF-16 encoding. The PLC variable must be declared as WSTRING.

### Adding a Climate Entity (Direct Control)

Direct control mode allows Home Assistant to manage heating and cooling outputs while reading the current temperature from the PLC.

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Climates**, choose **Add climate**, set the control type to **Direct outputs** and configure:
   - **Current Temperature Address**: `DB20,REAL0` (current room temperature)
   - **Heating Output Address**: `Q0.0` (relay for heating)
   - **Cooling Output Address**: `Q0.1` (relay for cooling)
   - **Heating Action Address**: Leave blank (optional feedback from PLC)
   - **Cooling Action Address**: Leave blank (optional feedback from PLC)
   - **Min Temperature**: 15.0
   - **Max Temperature**: 30.0
   - **Temperature Step**: 0.5
   - **Name**: "Living Room Climate"
3. Save the configuration.

In this mode:
- Home Assistant reads the current temperature from the PLC
- Home Assistant calculates when to activate heating or cooling based on the target temperature you set
- Home Assistant writes boolean values to the heating/cooling outputs
- The PLC only needs to provide the temperature sensor reading and control the physical relays

This mode is ideal when you want Home Assistant to handle the thermostat logic.

### Adding a Climate Entity (Setpoint Control)

Setpoint control mode allows the PLC to manage heating and cooling autonomously, while Home Assistant only sets the target temperature.

1. Open the **S7 PLC Side Panel** and select the PLC.
2. Select **Climates**, choose **Add climate**, set the control type to **PLC setpoint** and configure:
   - **Current Temperature Address**: `DB20,REAL0` (current room temperature)
   - **Target Temperature Address**: `DB20,REAL4` (setpoint for PLC)
   - **Preset Mode Address**: Leave blank (optional on/off control)
   - **HVAC Status Address**: `DB20,W8` (optional – reads actual HVAC status: 0=OFF, 1=HEATING, 2=COOLING)
   - **Min Temperature**: 15.0
   - **Max Temperature**: 30.0
   - **Temperature Step**: 0.5
   - **Name**: "Bedroom Climate"
3. Save the configuration.

In this mode:
- Home Assistant reads the current temperature from the PLC
- Home Assistant reads the current setpoint from the PLC
- When you change the temperature in Home Assistant, it writes the new setpoint to the PLC
- The PLC manages all heating/cooling logic autonomously
- Optionally, you can use the Preset Mode Address to enable/disable the climate control on the PLC
- If **HVAC Status Address** is configured, the displayed HVAC action (heating/cooling/idle) reflects the real PLC status. Otherwise, the action is inferred from the temperature comparison

This mode is ideal when the PLC already has climate control logic implemented and you just want to monitor and adjust the setpoint from Home Assistant.

### Removing an Entity

1. Open the **S7 PLC Side Panel** and select the PLC and the entity type.
2. Use **Delete** in the card's **⋮** menu, or choose **Select**, pick several cards and use **Delete selected**.
3. Confirm the deletion; the integration reloads automatically.

## Practical Use Cases

### Conveyor Belt Control

**Scenario**: A conveyor with physical start/stop buttons and Home Assistant control.

**Configuration**:
- **State Address**: `DB1,X0.0` (actual motor status from contactor feedback)
- **Command Address**: `DB1,X0.1` (motor start command)
- **Sync State**: Enabled
- **Entity Type**: Switch
- **Name**: "Conveyor Belt Motor"

**Result**: Physical button presses are automatically synchronized to the command address, keeping Home Assistant and PLC in sync.

### Temperature Control System

**Scenario**: HVAC system with temperature setpoint control.

**Configuration**:
- **Entity Type**: Sensor
- **Address**: `DB10,R50` (REAL for current temperature reading)
- **Device Class**: temperature
- **REAL Precision**: 1
- **Name**: "Room Temperature"

**Setpoint configuration**:
- **Address**: `DB10,R54` (REAL for setpoint)
- **Min**: 15.0
- **Max**: 30.0
- **Step**: 0.5
- **REAL Precision**: 1
- **Entity Type**: Number
- **Name**: "HVAC Setpoint"

### High-Precision Scientific Data

**Scenario**: Laboratory environment requiring high-precision measurements (double precision).

**Configuration**:
- **Address**: `DB50,LR0` (LREAL for high-precision sensor, 64-bit)
- **Device Class**: temperature
- **REAL Precision**: 4 (four decimal places)
- **Entity Type**: Sensor
- **Name**: "Lab Temperature (High Precision)"

**Note**: LReal (64-bit double precision) provides significantly higher precision than Real (32-bit float). Use LReal when your PLC stores values that require precision beyond ~7 significant digits. Common use cases: scientific measurements, GPS coordinates, precise flow rates.

### Multi-Point Lighting Control

**Scenario**: 8 lights in a warehouse controlled from multiple locations.

**Configuration for each light**:
```
Light 1: State=DB2,X0.0, Command=DB2,X1.0, Sync=Yes
Light 2: State=DB2,X0.1, Command=DB2,X1.1, Sync=Yes
Light 3: State=DB2,X0.2, Command=DB2,X1.2, Sync=Yes
...
```

Create the first light, then use **Duplicate entity** in its **⋮** menu and change the addresses and the name.

### Weather Data to PLC

**Scenario**: Send outdoor temperature to PLC for automated ventilation control.

**Configuration**:
- **Entity Type**: Entity Sync
- **Address**: `DB30,R10` (REAL for temperature)
- **Source Entity**: `sensor.openweathermap_temperature`
- **Name**: "Outdoor Temp to PLC"

The PLC receives real-time weather updates and can adjust ventilation based on outdoor conditions.

### Energy Monitoring

**Scenario**: Log power consumption data in PLC for production tracking.

**Configuration**:
- **Entity Type**: Entity Sync
- **Address**: `DB40,R0` (REAL for power in kW)
- **Source Entity**: `sensor.production_line_power`
- **Name**: "Production Power Usage"

Production power data is automatically sent to the PLC for energy monitoring and cost calculation.

### Tank Level with Scaled Values

**Scenario**: Tank level sensor outputs 0-27648 for 0-100% level.

**Configuration**:
- **Entity Type**: Sensor
- **Address**: `DB15,I50` (INT from the analog input)
- **Value conversion**: linear scale, PLC range `0`–`27648`, Home Assistant range `0`–`100`
- **Device Class**: None
- **Unit**: %
- **Name**: "Storage Tank Level"

Home Assistant displays the level as 0-100% directly. In YAML mode the same
conversion is:

```yaml
name: Storage Tank Level
address: DB15,I50
unit_of_measurement: "%"
value_conversions:
  value:
    type: linear_scale
    plc_min: 0
    plc_max: 27648
    ha_min: 0
    ha_max: 100
```

See [Value Conversions](value-conversions.md) for multipliers, expressions and
enumerations.

### Door Access Control

**Scenario**: Monitor door contacts and control electromagnetic locks.

**Door sensor**:
- **Entity Type**: Binary Sensor
- **Address**: `DB5,X10.0`
- **Device Class**: door
- **Name**: "Server Room Door"

**Lock control**:
- **Entity Type**: Switch
- **State Address**: `DB5,X11.0` (lock feedback)
- **Command Address**: `DB5,X12.0` (lock command)
- **Sync State**: Enabled
- **Name**: "Server Room Lock"

### Production Counter

**Scenario**: Track production units manufactured.

**Configuration**:
- **Entity Type**: Sensor
- **Address**: `DB50,DI100` (DINT for counter)
- **Device Class**: None
- **Name**: "Production Units Today"

Display the counter on a dashboard and use it in automations.

### Emergency Stop Status

**Scenario**: Monitor emergency stop circuit status.

**Configuration**:
- **Entity Type**: Binary Sensor
- **Address**: `DB1,X5.7`
- **Device Class**: safety
- **Name**: "Emergency Stop Circuit"

Create automations to notify when emergency stop is activated.

### Roller Shutter/Cover

**Scenario**: Automated roller shutter with open/close/stop commands.

**Configuration**:
- **Entity Type**: Cover
- **Open Command Address**: `DB20,X0.0`
- **Close Command Address**: `DB20,X0.1`
- **Opening State Address**: `DB20,X1.0` (optional feedback)
- **Closing State Address**: `DB20,X1.1` (optional feedback)
- **Operate Time**: 30 (30 seconds to fully open/close)
- **Name**: "Loading Bay Door"

The integration automatically manages the timing and state transitions.

### Position-Based Roller Shutter

**Scenario**: Motorized blinds with 0–100% position control and stop capability.

**Configuration**:
- **Entity Type**: Cover, control type **Position 0–100%**
- **Position State Address**: `DB25,W0` (current position, 0–100)
- **Position Command Address**: `DB25,W2` (target position)
- **Invert Position**: No
- **Device Class**: shutter
- **Name**: "Living Room Blinds"

Features:
- Drag the position slider to set any target between 0% (closed) and 100% (open)
- **Stop** writes the current actual position to the target register, halting movement immediately
- Open/Close buttons set position to 100% / 0% respectively

## Polling Interval Optimization

### Fast Critical Alarms

For safety-critical inputs that need rapid detection:

```
Binary Sensor: Emergency Stop
Address: DB1,X0.0
Scan Interval: 0.1 (100ms)
```

### Normal Process Values

For standard process monitoring:

```
Sensor: Tank Temperature
Address: DB10,R50
Scan Interval: 1.0 (1 second)
```

### Slow Changing Values

For values that change rarely:

```
Sensor: Total Production Count
Address: DB50,DI0
Scan Interval: 10.0 (10 seconds)
```

**Tip**: Leave scan interval empty to inherit the global PLC scan interval set during initial configuration.

## Export/Import Example

### Exporting Your Entity Configuration

1. Open **Advanced YAML** in the Side Panel for the source PLC.
2. Select **Download backup** and store the downloaded file safely.

### Importing to Another PLC Entry

1. Install the integration and add the target PLC.
2. Open **Advanced YAML** in the Side Panel for the target PLC.
3. Select **Import YAML** and choose the backup file.
4. Review the editor. Home Assistant is unchanged until you select **Save changes**.
5. Save only when ready: the complete entity lists are replaced atomically, while
   non-entity options are preserved. Invalid entities prevent the entire save.

Valid UIDs are retained when restoring to the same PLC entry. For another
entry, or for missing or duplicate UIDs, the integration generates safe
UIDs. This YAML backup contains entities only and does not restore the PLC
connection.

## Advanced Patterns

### Bidirectional Temperature Display

Combine entities for complete control:

**Read PLC value** (Sensor entity):
```
Address: DB10,R50
Name: PLC Temperature Reading
```

**Send external temperature to PLC** (Entity Sync):
```
Address: DB10,R60
Source Entity: sensor.weather_temperature
Name: External Temp to PLC
```

### Cascaded Control

**Level sensor from PLC**:
```
Sensor: DB30,R0 → sensor.tank_level
```

**Control valve based on level** (automation in HA):
```yaml
automation:
  - triggers:
      - trigger: numeric_state
        entity_id: sensor.tank_level
        above: 80
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.fill_valve
```

**Send HA decision back to PLC** (Entity Sync):
```
Address: DB30,X10.0
Source Entity: switch.fill_valve
Name: Fill Valve Command Writer
```

## Tips and Best Practices

1. **Use meaningful names**: Include location and function (e.g., "Workshop North Door" not "Door 1")

2. **Group related entities**: Use consistent naming prefixes for entities that belong together

3. **Document addresses**: Keep a spreadsheet mapping entity names to PLC addresses

4. **Test connection first**: Use binary sensors (simpler) to verify PLC communication before adding complex entities

5. **Start with slower scan intervals**: Begin with 1-2 second intervals and optimize only if needed

6. **Use entity sync for external data**: Don't poll external APIs just to write to PLC - use entity sync

7. **Enable sync state selectively**: Only enable for entities with physical controls or multiple command sources

8. **Export regularly**: Keep backups of your configuration in case you need to rebuild

## Next Steps

- Learn about [Advanced Features](advanced-features.md) like State Synchronization
- Review [Troubleshooting](troubleshooting.md) for common issues
- Check [S7 Addressing](addressing.md) for detailed address formats
