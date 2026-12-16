# Troubleshooting Guide

Common issues and solutions for the S7 PLC integration.

## Quick diagnosis

| Symptom | Go to |
|---|---|
| The integration is not listed in **Add integration** | [Installation issues](#installation-issues) |
| Setup fails with "Cannot connect to the PLC" | [Cannot connect to PLC](#cannot-connect-to-plc) |
| The PLC shows **Disconnected** right after setup | [PLC shows Disconnected after setup](#plc-shows-disconnected-after-setup) |
| The **S7 PLC** sidebar item is missing | [Side panel is missing](#side-panel-is-missing) |
| Entities are unavailable or values are wrong | [Data issues](#data-issues) |
| The connection drops from time to time | [Intermittent disconnections](#intermittent-disconnections) |
| Updates are slow | [Performance issues](#performance-issues) |

## Installation Issues

### Integration Not Listed in "Add integration"

1. **Restart Home Assistant** after installing. A custom integration is loaded
   only at startup.
2. For a manual installation, check that this file exists:
   `<config>/custom_components/s7plc/manifest.json`. A common mistake is an
   extra folder level, such as `custom_components/ha-s7plc/custom_components/s7plc`.
3. Search for **Siemens S7**, and reload the browser page (clear the cache if
   needed).
4. Check **Settings → System → Logs** for errors mentioning `s7plc`.

### Side Panel Is Missing

- The **S7 PLC** sidebar item appears only after at least one PLC has been
  added, and only for **administrators**.
- Reload the browser page, or restart the Companion app, after installing or
  updating.
- Check that the item is not hidden: long-press (or click and hold) the sidebar
  title to edit the sidebar.

### Setup Form Errors

| Message | Meaning |
|---|---|
| **Cannot connect to the PLC** | The test connection failed; see [Cannot connect to PLC](#cannot-connect-to-plc). Nothing is saved until the test succeeds. |
| **The selected PLC family is not compatible with this connection method** | LOGO! 0BA7 supports TSAP only. Go back and choose **TSAP**. |
| **This PLC is already configured** | An entry with the same host and connection parameters already exists. |

## Connection Issues

### Cannot Connect to PLC

**Symptoms**: Integration setup fails with "Cannot connect to the PLC", or every entity shows "Unavailable".

**Troubleshooting steps**:

1. **Check network connectivity**:
   ```bash
   ping <PLC_IP>
   ```
   If ping fails, check network cables, switches, and router configuration.

2. **Verify port 102 is accessible**:
   ```bash
   telnet <PLC_IP> 102
   # or
   nc -zv <PLC_IP> 102
   ```
   If connection fails:
   - Check firewall rules on Home Assistant host
   - Check firewall rules on PLC
   - Verify PLC allows connections on port 102

3. **Verify rack/slot or TSAP settings**:
   - S7-1200/1500: typically `rack: 0`, `slot: 1`
   - S7-300/400: often `rack: 0`, `slot: 2` (verify in hardware config)
   - LOGO! 8 and LOGO! 9: `rack: 0`, `slot: 2`
   - LOGO! 0BA7: TSAP connection, usually local `10.00` and remote `10.01`
   - For TSAP connections: verify Local and Remote TSAP values match PLC configuration

4. **Check PLC configuration**:
   - Ensure ISO-on-TCP communication is enabled
   - **Verify PUT/GET access is allowed** (critical for read/write operations):
     
     **For S7-1200/1500 in TIA Portal:**
     1. Open your project and select the CPU
     2. Go to **Properties → Protection & Security → Connection mechanisms**
     3. Check **"Permit access with PUT/GET communication from remote partner"**
     4. Under **Access level**, make sure reading and writing are allowed
        without a password (**Full access** always works)
     5. Download the configuration to the PLC
     
     **For S7-300/400 in STEP 7:**
     1. Open Hardware Config (HW Config)
     2. Double-click the CPU
     3. Go to **Protection** tab
     4. Ensure PUT/GET access is not disabled
     
     **For LOGO! 8 and LOGO! 9:**
     - No project setting is normally needed. If access control is enabled
       on the device, make sure S7 access is allowed

     **For LOGO! 0BA7:**
     - A server connection must exist in LOGO!Soft Comfort
       (**Tools → Ethernet Connections**)

   - Check connection resources are available (not all consumed). If the PG
     connections of the PLC are in use, try the **OP** or **S7 Basic**
     connection type in the connection settings

5. **Test with minimal configuration**:
   - Try connecting without entities first
   - Add a simple binary sensor after connection succeeds

### PLC Shows Disconnected After Setup

**Symptoms**: Setup succeeded, but the panel and the connection binary sensor show **Disconnected**.

This is expected for a PLC without entities. The setup test connection is
temporary, and the operational connection opens only when something has to be
read or written. Add an entity and the status changes to **Connected**. See
[on-demand connections](configuration.md#on-demand-connections).

If entities exist and the PLC stays disconnected, check whether the **Enable
connection** switch of the PLC device is off (it exists only when **Manual
connection control** is enabled), then follow
[Cannot connect to PLC](#cannot-connect-to-plc).

### Intermittent Disconnections

**Symptoms**: Connection drops randomly, entities become unavailable then recover.

**Possible causes and solutions**:

1. **Network instability**:
   - Check network quality with prolonged ping test: `ping -c 1000 <PLC_IP>`
   - Look for packet loss or high latency spikes
   - Consider using wired connection instead of WiFi

2. **PLC resource exhaustion**:
   - Check PLC connection table (other systems may be consuming connections)
   - Increase the scan interval to decrease the communication load
   - Verify PLC CPU load is acceptable

3. **Timeout settings too aggressive**:
   - Increase operation timeout in integration settings
   - Increase retry backoff times for slower networks
   - See [Configuration Guide](configuration.md#network-profile-guidelines) for recommended values

4. **Optimize batch reads issues**:
   - Try disabling "Optimize batch reads" in integration settings
   - Some older PLCs don't support optimized reads properly

### Connection Succeeds But No Data

**Symptoms**: Integration shows connected but entity values are stuck or show unknown.

**Troubleshooting steps**:

1. **Verify addresses are correct**:
   - Double-check DB numbers and offsets
   - Ensure bit indexes are 0-7 for bit addresses
   - Verify data type matches PLC configuration

2. **Check PLC program is running**:
   - Ensure PLC is in RUN mode, not STOP
   - Verify the data you're trying to read is actually being written by the PLC program

3. **Test with a known good address**:
   - Try reading a simple input or output that you can physically toggle
   - This verifies the communication path works

4. **Review Home Assistant logs**:
   ```
   Settings → System → Logs
   ```
   Look for S7 PLC integration errors with specific details about what failed.

## Data Issues

### Values Look Wrong or Show Zeros

**Symptoms**: Entity values are incorrect, always zero, or nonsensical.

**Common causes**:

1. **Wrong address**:
   - Verify the DB number is correct
   - Check byte offset matches your PLC program
   - Ensure bit index is correct for boolean values

2. **Wrong data type**:
   - Reading a REAL as INT will show wrong values
   - Reading multi-byte values at wrong offset gives garbage
   - Ensure type identifier matches: X=bit, B=byte, W=word, I=int, DW=dword, DI=dint, R=real

3. **Optimized Data Blocks (S7-1200/1500)**:
   - On S7-1200/1500, ensure target DBs have **"Optimized block access" disabled**
   - Optimized blocks don't support absolute addressing
   - Byte offsets won't match if optimization is enabled

4. **Offset issues**:
   - Take the offset from the **Offset** column of the DB in the PLC project
   - Multi-byte values in a standard DB start at even offsets (0, 2, 4, ...)
   - A wrong offset reads parts of two neighbouring variables

5. **Signed/unsigned mismatch**:
   - A negative INT read as `W` appears as a large number (for example 65535)
   - Use `I`/`DI` for INT/DINT and `W`/`DW` for WORD/DWORD

6. **Value conversion misconfigured**:
   - Check whether a value conversion (multiplier, linear scale, expression) is applied
   - Remove it temporarily to see the raw value
   - See [Value Conversions](value-conversions.md)

### Time Entity or RGB Light Is Rejected

| Message | What to do |
|---|---|
| *Use TOD only with Time or Entity Sync* | `TOD` addresses hold a clock time. For a duration use `TIME` on a sensor or number. |
| *Select a TOD or a WORD containing a LOGO! BCD time* | A Time entity needs `DBn,TODx` or a BCD `WORD` (LOGO! `VWx`). |
| *State and command addresses must use the same time format* | Use `TOD` for both or `WORD` for both. |
| *Enter a command address for every selected color channel* | RGB needs red, green and blue; RGBW also needs white. |
| *Brightness and color registers must be separate…* | Give brightness and each color its own register. `DB1,WORD8` and `DB1,WORD9` overlap at byte 9. |
| *Use BIT addresses for power and numeric registers…* | Color and brightness commands must be numeric and writable (DB, M or Q). A `SINT` color register only fits the 0–100 % range. |

A Time entity that shows **Unknown** on a LOGO! holds a value that is not a valid
BCD time (for example minutes above 59).

### Binary Sensor Shows Inverted State

**Symptoms**: Binary sensor shows "on" when it should be "off" and vice versa.

**Solutions**:

1. **Enable "Invert state"**: Edit the binary sensor in the Side Panel and turn
   on **Invert state**. This is the usual fix for normally-closed contacts.

2. **Check the device class**: Some classes read the other way round than you
   may expect. For example, `door` is *on* when open and `lock` is *on* when
   unlocked.

3. **Check wiring**: Verify if hardware uses normally-open or normally-closed contacts

### String Sensors Show Garbage

**Symptoms**: String sensor displays unreadable characters or wrong text.

**Troubleshooting**:

1. **Verify S7 STRING format**:
   - Address should be `DB#,S<offset>.<length>`
   - First 2 bytes are max length and current length
   - Actual string data starts at offset+2

2. **Check string encoding**:
   - STRING and CHAR use Latin-1 (ISO-8859-1), including `°`, `ü`, and `é`
   - WSTRING uses UTF-16; use it for characters outside Latin-1, such as `€` or emoji
   - Control characters may display incorrectly

3. **Verify length parameter**:
   - Length in address should match STRING definition in PLC
   - Too short: truncates text
   - Too long: may read into other variables

### A String Entity Becomes Unavailable

If a complete string response cannot be decoded (for example, a WSTRING contains
an invalid UTF-16 surrogate), only the affected reading is cleared. With the
default availability policy, its entity becomes unavailable. With **Always
available**, it remains available with an unknown value. Other entities continue
updating and the PLC connection stays open.

Check the warning log for the affected topic and DB offset, then correct the PLC
value or address definition. The integration retries the reading at its normal
scan interval and the entity recovers when valid text is received. Network
timeouts and other protocol errors still follow the usual reconnect behavior.

STRING writes containing characters outside Latin-1 are rejected without
disconnecting the PLC or replacing characters with `?`. In a mixed write batch,
valid values can still be written even when a STRING value fails this encoding
check.

## Performance Issues

### Slow Updates

**Symptoms**: Entities update slowly, lag behind PLC changes.

**Possible causes and solutions**:

1. **Scan interval too long**:
   - Check global scan interval in integration settings
   - Override scan interval for critical entities
   - See [Examples](examples.md#polling-interval-optimization) for guidance

2. **Network latency**:
   - Measure ping time to PLC: `ping <PLC_IP>`
   - High latency networks need larger timeout values
   - Consider local execution for time-critical automations

3. **Too many entities**:
   - Large number of entities increases cycle time
   - Consider if all entities need the same scan rate
   - Use per-entity scan intervals to stagger updates

4. **PLC CPU load**:
   - Check PLC diagnostics for CPU utilization
   - High PLC load increases response times
   - Optimize PLC program if necessary

### Home Assistant Becomes Slow

**Symptoms**: Home Assistant UI is sluggish when integration is active.

**Solutions**:

1. **Reduce polling frequency**:
   - Increase scan interval to reduce CPU load
   - Use 1-2 second intervals unless faster updates are truly needed
   - Give slow-changing values a longer per-entity scan interval

2. **Disable optimize batch reads**:
   - Some systems perform better with this disabled
   - Try both settings to see which works better

3. **Check system resources**:
   - Monitor Home Assistant host CPU/memory usage
   - Ensure adequate resources for other integrations too

## Entity Sync Issues

### Entity Sync Shows "Unavailable"

**Causes**:
- Source entity doesn't exist or is misspelled
- Source entity itself is unavailable
- PLC connection is lost

**Solutions**:
1. Verify source entity ID is correct (check in Developer Tools → States)
2. Ensure source entity is available
3. Check PLC connection status

### Error Count Increasing

**Symptoms**: `error_count` attribute keeps going up.

**Troubleshooting**:

1. **Check logs** for specific error messages:
   ```
   Settings → System → Logs → Search for "s7plc"
   ```

2. **Verify source entity provides valid data**:
   - Numeric addresses need numeric states
   - Bit addresses need boolean-compatible states
   - Check source entity history for "unknown" or "unavailable" states

3. **Confirm PLC address is correct**:
   - Test address with a regular sensor first
   - Ensure data block is writable
   - Verify data type matches expected values

4. **Check data type compatibility**:
   - Bit addresses: source must provide boolean or numeric values
   - REAL addresses: source should provide numeric values
   - INT: values must fit in -32768 to 32767; WORD: 0 to 65535

### Values Not Updating in PLC

**Symptoms**: Entity sync shows increasing `write_count` but PLC doesn't see changes.

**Troubleshooting**:

1. **Verify PLC program reads the address**:
   - Add PLC logic to display/use the value
   - Check online monitoring in TIA Portal/Step7

2. **Check data block properties**:
   - Ensure DB is not write-protected
   - Verify Standard access (not Optimized for S7-1200/1500)

3. **Confirm address offset**:
   - Double-check byte offset in PLC program
   - Verify alignment for multi-byte types

4. **Monitor write_count**:
   - If write_count increases, writes are succeeding
   - Problem is likely on PLC side (not reading the address)
   - If write_count doesn't increase, source entity isn't changing

## Configuration Issues

### Metrics Sensors Not Appearing

**Symptoms**: You enabled metrics but don't see the diagnostic sensors.

**Solutions**:

1. **Verify metrics are enabled**:
   - Go to **Settings → Devices & Services → Siemens S7 → Configure**
   - Confirm the **"Enable performance metrics"** checkbox is checked
   - Save and let the integration reload

2. **Check the device page**:
   - Open the PLC device page; metrics sensors are listed in its **Diagnostic** section

3. **Confirm PLC connection is active**:
   - Metrics sensors are unavailable until the PLC is connected
   - Check that other entities from the same device are working

### Metrics Sensors Show Unavailable

**Symptoms**: Metrics sensors exist but show "Unavailable".

**Causes**:
- The PLC is disconnected — metrics require an active connection
- The pyS7 client hasn't established a metrics object yet

**Solutions**:
1. Verify PLC connectivity (see [Connection Issues](#connection-issues))
2. Wait for the first successful connection — sensors will become available automatically

### Import YAML Fails with Error

**Symptoms**: **Import YAML** or **Save changes** shows a validation error.

**Solutions**:

1. **Check YAML syntax** in **Advanced YAML**:
   - Check indentation and list markers
   - Start from a fresh **Download backup** file when possible

2. **Verify required fields**:
   - Most entity types need an `address` field; others have their own required
     fields (for example `open_command_address` for covers)
   - Compare with a fresh export of a working entity of the same type

3. **Check data types**:
   - Numeric fields (scan_interval, min, max) should be numbers not strings
   - Boolean fields should be true/false not "true"/"false"

4. **Review before saving**:
   - **Import YAML** only loads the file into the editor
   - Correct the reported entity and select **Save changes** again; validation
     is atomic, so an invalid entity leaves the current configuration unchanged

### Entities Not Appearing

**Symptoms**: Configuration is saved but entities don't show up.

**Solutions**:

1. **Check the device page**: **Settings → Devices & Services → Siemens S7**,
   then open the PLC device. Disabled entities are listed there too.

2. **Reload the integration**: on the same page, open the **⋮** menu of the
   PLC entry and select **Reload**.

3. **Check the logs** for errors mentioning the entity or its address.

4. **Restart Home Assistant**: **Settings → System → ⏻ → Restart Home Assistant**.

### "Orphaned entities" Repair

**Symptoms**: Home Assistant shows a repair named *Orphaned entities found*.

Home Assistant still knows entities that no longer exist in the PLC
configuration, for example after restoring an older backup. Open **Settings →
System → Repairs**, select the repair and confirm to remove them. Entities that
you still need can be created again in the Side Panel.

## Getting Help

If you're still experiencing issues after trying these troubleshooting steps:

1. **Enable debug logging**: open **Settings → Devices & Services → Siemens
   S7**, then **⋮ → Enable debug logging**. Reproduce the problem and disable
   it again to download the log. Alternatively, add this to
   `configuration.yaml` and restart:
   ```yaml
   logger:
     default: warning
     logs:
       custom_components.s7plc: debug
   ```

2. **Download diagnostics**: on the same page, open the **⋮** menu of the PLC
   entry and select **Download diagnostics**.

3. **Collect information**:
   - Home Assistant version
   - Integration version
   - PLC model and firmware version
   - Full error messages from logs
   - Configuration (sanitize sensitive data)

4. **Open an issue**:
   - Visit the [issue tracker](https://github.com/xtimmy86x/ha-s7plc/issues)
   - Provide all collected information
   - Include steps to reproduce the problem

## Preventive Measures

### Best Practices

1. **Start simple**:
   - Test connection with one binary sensor first
   - Add complexity gradually

2. **Document your configuration**:
   - Keep a spreadsheet of all addresses
   - Note which PLC program sections use which addresses

3. **Use meaningful names**:
   - Makes troubleshooting easier
   - Clear error messages reference entity names

4. **Regular backups**:
   - Download an entity backup periodically (**Advanced YAML → Download backup**)
   - Store in version control or backup location

5. **Test in development**:
   - Set up a test environment if possible
   - Verify changes before deploying to production

6. **Monitor logs initially**:
   - Watch logs when adding new entities
   - Catch issues early before they become problems

7. **Use appropriate scan intervals**:
   - Don't poll faster than needed
   - Reduces PLC load and network traffic

## Next Steps

- Follow the [Getting Started guide](getting-started.md) again to verify each setup step
- Return to [Configuration Guide](configuration.md)
- Review [Examples](examples.md) for working configurations
- Check [S7 Addressing](addressing.md) for address format details
