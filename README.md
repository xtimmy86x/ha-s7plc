<div align="center">

# ha-s7plc

**Home Assistant integration for Siemens S7 PLCs and LOGO! controllers**  
Direct + lightweight custom component using `pys7`.  
**No MQTT • No REST • No middleware**

<br/>

![ha-s7plc banner](https://raw.githubusercontent.com/xtimmy86x/ha-s7plc/main/docs/banner.png)

<br/>

[![Release](https://img.shields.io/github/v/release/xtimmy86x/ha-s7plc)](https://github.com/xtimmy86x/ha-s7plc/releases)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Custom%20Component-41BDF5)](https://www.home-assistant.io/)
[![Python](https://img.shields.io/badge/Python-3.x-3776AB)](https://www.python.org/)
[![pyS7](https://img.shields.io/badge/Library-pys7-informational)](https://github.com/xtimmy86x/pyS7)

<br/>

<a href="https://www.buymeacoffee.com/xtimmy86x" target="_blank">
  <img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" width="175" />
</a>

<br/>

**Quick Links**
[✨ Features](#features) •
[🚀 Quick Start](#quick-start) •
[📚 Documentation](#documentation) •
[🧩 Entities](#supported-entities) •
[🛠️ Troubleshooting](#troubleshooting) •
[📊 PLC Survey](https://docs.google.com/forms/d/e/1FAIpQLSd7Yi2uho8emdZ--l2RfUXGMusEcxQVUDAXA9IMkIBbcbjIiQ/viewform?usp=publish-editor)

<br/>

### 📊 Help improve PLC compatibility

**Which Siemens PLC are you using with ha-s7plc?**

Take our short voluntary survey and help us understand which PLC models and firmware versions are actually used by the community.

[**👉 Take the PLC Compatibility Survey**](https://docs.google.com/forms/d/e/1FAIpQLSd7Yi2uho8emdZ--l2RfUXGMusEcxQVUDAXA9IMkIBbcbjIiQ/viewform?usp=publish-editor)

<sub>No information is collected automatically from Home Assistant or your PLC.</sub>

</div>

---

## Features

- ⚡ **Direct PLC communication** over S7 protocol via `pys7`
- 🧩 **Multiple entity types**: `light` (on/off, dimmer, RGB/RGBW), `switch`, `cover`, `button`, `binary_sensor`, `sensor`, `number`, `select`, `text`, `time`, `climate`, alarm groups, and Entity Sync
- 🔌 **Dual connection modes**: Rack/Slot or TSAP addressing
- 🟦 **LOGO! aware**: Use LOGO! names such as `I1`, `AQ2` or `VW10` on LOGO! 0BA7, LOGO! 8 and LOGO! 9
- 🧮 **Value conversions**: Multipliers, linear scales, enumerations and custom expressions between raw PLC values and Home Assistant
- 🪶 **Lightweight**: Minimal overhead, no broker/services required
- 🛠️ **Full UI configuration**: Set up and manage entirely from Home Assistant's UI
- 🖥️ **Native side panel**: Manage every PLC entity from the Home Assistant sidebar with visual and YAML editors, live states, and validation
- 🕒 **Schedule dashboard card**: Edit native Time, BCD WORD or HHMM on/off times with a visual card editor, automatically loaded with the integration ([guide](docs/schedule-card.md))
- 🔍 **Optional auto-discovery**: Pre-populates PLCs found on your local network
- 📄 **S7 STRING and WSTRING support** for text sensors and text entities
- 🚨 **Alarm groups**: Monitor up to 8192 alarm bits with one sensor, with descriptions imported from CSV
- 🔄 **State synchronization**: Bidirectional sync for switches and lights with physical controls
- 📤 **Entity Sync**: Push any Home Assistant entity state to PLC addresses in real-time
- 🌡️ **Climate control**: Direct control and setpoint modes for HVAC systems
- 📊 **Import/Export**: Backup and restore your entity configurations
- 📈 **Performance metrics**: Optional diagnostic sensors for connection health and PLC communication stats

### 🖥️ Everything in one side panel

<p align="center">
  <img src="https://raw.githubusercontent.com/xtimmy86x/ha-s7plc/main/docs/images/sidepanel/overview.png" alt="S7 PLC side panel with the PLC header, the category sidebar and sensor cards showing live values" width="860">
</p>

<table>
  <tr>
    <td width="50%"><img src="https://raw.githubusercontent.com/xtimmy86x/ha-s7plc/main/docs/images/sidepanel/editor-sensor.png" alt="Guided entity editor with the address builder and the live value"></td>
    <td width="50%"><img src="https://raw.githubusercontent.com/xtimmy86x/ha-s7plc/main/docs/images/sidepanel/connection-details.png" alt="Connection details with the 24-hour availability timeline"></td>
  </tr>
  <tr>
    <td align="center"><b>Guided editor</b>: build PLC addresses visually and check the live value</td>
    <td align="center"><b>Connection diagnostics</b>: availability, uptime and every connection parameter</td>
  </tr>
</table>

Search, filter and edit every PLC entity, switch between PLCs, bulk-delete,
back up the whole configuration as YAML and spot unavailable entities at a
glance. See the **[Side Panel Guide](docs/sidepanel.md)**.

---

## Quick Start

> [!TIP]
> First installation? The **[Getting Started guide](docs/getting-started.md)**
> explains every step in detail, including how to prepare the PLC and what to
> do when the connection fails.

### Requirements

- **Home Assistant**, with an administrator account
- **Siemens S7 PLC** (S7-1200/1500/300/400) or **LOGO!** controller (0BA7, LOGO! 8 / 0BA8, LOGO! 9) reachable over ISO-on-TCP (TCP port 102)
- The addresses of the PLC data you want to use (for example `DB1,X0.0`)

**pyS7 3.2.0** is installed automatically by Home Assistant.

**Before you start, on the PLC:**

| Controller | What to check |
|---|---|
| S7-1200 / S7-1500 | **PUT/GET access permitted** in the CPU protection settings, and **Optimized block access disabled** on the data blocks you use |
| S7-300 / S7-400 | Rack and slot of the CPU (usually `0` / `2`) |
| LOGO! 8 / LOGO! 9 | Nothing for inputs, outputs and flags; map your own values with **Parameter VM Mapping** |
| LOGO! 0BA7 | A server connection in **Tools → Ethernet Connections**; connect with TSAP |

### 1. Install

**Via HACS (recommended)**

1. Open [HACS](https://hacs.xyz) and search for **Siemens S7 PLC**.
   If it is not listed, add `https://github.com/xtimmy86x/ha-s7plc` under
   **⋮ → Custom repositories** with the type **Integration**.
2. Select **Download**.
3. Restart Home Assistant.

**Manually**

1. Download the latest [release](https://github.com/xtimmy86x/ha-s7plc/releases).
2. Copy `custom_components/s7plc` into `<config>/custom_components/`.
3. Restart Home Assistant.

### 2. Add your PLC

1. Go to **Settings → Devices & Services → + Add integration** and search for **Siemens S7**.
2. Choose the **connection type** and the **PLC family**:

   | Controller | Connection type | PLC family | Rack / Slot or TSAP |
   |---|---|---|---|
   | S7-1200 / S7-1500 | Rack/Slot | SIMATIC S7 | `0` / `1` |
   | S7-300 / S7-400 | Rack/Slot | SIMATIC S7 | `0` / `2` |
   | LOGO! 8 (0BA8) | Rack/Slot | LOGO! 0BA8 | `0` / `2` |
   | LOGO! 9 | Rack/Slot | LOGO! 9 | `0` / `2` |
   | LOGO! 0BA7 | TSAP | LOGO! 0BA7 | `10.00` / `10.01` |

3. Enter a name and the PLC host (discovered PLCs are proposed in the list), check rack/slot or the TSAP values, and submit. The remaining fields can stay at their defaults.

The connection is tested before the PLC is saved.

> [!NOTE]
> A new PLC shows **Disconnected** until its first entity exists. The setup
> test connection is temporary, and the real connection opens only when there is
> something to read or write. See
> [on-demand connections](docs/configuration.md#on-demand-connections).

### 3. Create your first entity

1. Open **S7 PLC** in the Home Assistant sidebar (administrators only).
2. Select a category, for example **Sensors**, and choose **Add sensor**.
3. Enter the PLC address with the guided builder, for example `DB1,REAL4`.
4. Select **Save changes**. The card shows the live value.

Entities are managed only in the side panel. **Settings → Devices & Services →
Siemens S7 → Configure** edits the connection settings (host, rack/slot or
TSAP values, scan interval, timeouts and so on). The Rack/Slot ↔ TSAP method
itself cannot be changed later; add the PLC again to use the other method.

---

## Documentation

Comprehensive documentation is available in the [`docs/`](docs/README.md) directory:

- **[Getting Started](docs/getting-started.md)** - First installation, step by step: prepare the PLC, install, connect, create the first entity
- **[Configuration Guide](docs/configuration.md)** - Connection settings, every entity type and its fields, backups
- **[Side Panel Guide](docs/sidepanel.md)** - Visual and YAML entity editing, live states, connection diagnostics and alarm groups, with screenshots
- **[S7 Addressing](docs/addressing.md)** - Address formats, data types, LOGO! names and mapping tables
- **[Value Conversions](docs/value-conversions.md)** - Numeric scaling and safe custom expressions
- **[Advanced Features](docs/advanced-features.md)** - State Synchronization, pulse commands, Entity Sync, services, and Performance Metrics
- **[Schedule Card](docs/schedule-card.md)** - Dashboard card to edit on/off times stored in the PLC
- **[Examples](docs/examples.md)** - Practical use cases and configuration examples
- **[Troubleshooting](docs/troubleshooting.md)** - Common issues and solutions

### Quick Links

| Topic | Description |
|-------|-------------|
| [First installation](docs/getting-started.md) | Step-by-step setup guide |
| [Connection Types](docs/configuration.md#connection-types) | Rack/Slot vs TSAP addressing |
| [Connection Settings](docs/configuration.md#connection-settings-reference) | Every connection field, with defaults and ranges |
| [Entity Types](docs/configuration.md#entity-type-details) | Switch, Light, Dimmer Light, RGB/RGBW Light, Cover, Sensor, Number, Select, Text, Time, Climate, Entity Sync, Alarm Group |
| [S7 PLC Side Panel](docs/sidepanel.md) | Visual/YAML editing, validation, live status, and multi-PLC selection |
| [Value Conversions](docs/value-conversions.md) | Read/write scaling, clamping, and custom expressions |
| [State Sync](docs/advanced-features.md#state-synchronization) | Bidirectional synchronization for physical controls |
| [Entity Sync](docs/advanced-features.md#entity-sync) | Push HA entities to PLC addresses |
| [Performance Metrics](docs/advanced-features.md#performance-metrics) | Diagnostic sensors for connection and communication stats |
| [Alarm Groups](docs/sidepanel.md#alarm-groups) | Monitor a range of alarm bits with descriptions |
| [Services](docs/advanced-features.md#services) | `s7plc.write_multi` and `s7plc.health_check` |
| [LOGO! Support](docs/addressing.md#logo-addressing) | LOGO! names, VM memory and mapping tables |
| [Export/Import](docs/configuration.md#export-and-import) | Backup and restore configurations |

---

## Supported Entities

| Entity Type | Read | Write | Features |
|-------------|------|-------|----------|
| **Binary Sensor** | ✅ | ❌ | Device classes, bit addressing, numeric comparisons, state inversion |
| **Sensor** | ✅ | ❌ | Numeric types, strings, value conversions, enumerations, precision |
| **Switch** | ✅ | ✅ | State sync, pulse command mode, separate state/command addresses |
| **Light (On/Off)** | ✅ | ✅ | State sync, pulse command mode, separate state/command addresses |
| **RGB / RGBW Light** | ✅ | ✅ | Master brightness, color picker and optional per-channel PLC feedback |
| **Dimmer Light** | ✅ | ✅ | Brightness control, configurable scale, optional actuator relay |
| **Cover** | ✅ | ✅ | Open/close, position (0–100%) or single-button control, stop, tilt, limit-switch and status-word feedback |
| **Button** | ❌ | ✅ | Pulse output with configurable duration (0.1-60s, supports decimals) |
| **Number** | ✅ | ✅ | Min/max/step, separate read/write addresses |
| **Select** | ✅ | ✅ | Map numeric PLC values to named options (modes, fan speeds, etc.) |
| **[Time](docs/configuration.md#time)** | ✅ | ✅ | Siemens TIME_OF_DAY (TOD) or LOGO! BCD WORD |
| **Text** | ✅ | ✅ | STRING/WSTRING support, pattern validation, auto-sized limits |
| **Climate** | ✅ | ✅ | Direct control or setpoint mode, HVAC status feedback |
| **Entity Sync** | ❌ | ✅ | Monitor any HA entity, write to PLC on change |
| **Alarm Group** | ✅ | ❌ | Active-alarm count and problem sensor for a range of DB or M bits |

---

## Supported Data Types

| S7 Type | Example | Description |
|---------|---------|-------------|
| Bit | `DB1,X0.0` | Boolean values |
| Byte | `DB1,B0` | Unsigned 8-bit (0-255) |
| USInt | `DB1,USINT0` | Unsigned 8-bit (0-255, explicit USINT) |
| SInt | `DB1,SINT0` | Signed 8-bit (-128 to 127) |
| Char | `DB1,C0` | Single Latin-1 character |
| Word | `DB1,W2` | Unsigned 16-bit (0-65535) |
| Int | `DB1,I2` | Signed 16-bit (-32768 to 32767) |
| DWord | `DB1,DW4` | Unsigned 32-bit (0-4294967295) |
| DInt | `DB1,DI4` | Signed 32-bit (-2147483648 to 2147483647) |
| Real | `DB1,R4` | IEEE 754 32-bit float |
| LReal | `DB1,LR8` | IEEE 754 64-bit double precision float |
| Time | `DB1,TIME0` | Duration, shown in seconds (sensor, number, select) |
| Time of day | `DB1,TOD0` | Clock time with millisecond precision (time entity, Entity Sync) |
| String | `DB1,S0.20` | S7 STRING type (Latin-1) |
| WString | `DB1,WS0.20` | S7 WSTRING type (Unicode UTF-16) |

**Note**: Use `I`/`DI` for signed integers, `W`/`DW` for unsigned integers. Use `SINT` for signed 8-bit values. Long names (`INT`, `WORD`, `REAL`, ...) are accepted too.

Inputs, outputs and flags can be addressed directly (`I0.0`, `QB2`, `MW10`), and LOGO! controllers accept LOGO! names (`I1`, `AI1`, `VW10`).

See [S7 Addressing](docs/addressing.md) for complete details.

---

## Example Use Cases

- **HVAC Control**: Read temperatures, control setpoints, climate entities with direct or setpoint modes
- **Lighting Systems**: Multi-point control with physical switches, dimmer lights with brightness control
- **Conveyor Belts**: Monitor status, control motors
- **Door Access**: Lock control, contact monitoring
- **Data Logging**: Push weather, energy data to PLC
- **Process Control**: Tank levels, valve positions, pump control

See [Examples](docs/examples.md) for detailed configurations.

---

## FAQ

**Q: Is MQTT required?**  
A: No. Direct S7 protocol communication to PLC.

**Q: Which PLCs are supported?**  
A: Siemens devices with ISO-on-TCP (port 102) support: S7-1200, S7-1500, S7-300, S7-400, LOGO! 8 (0BA8) and LOGO! 9 via Rack/Slot, and LOGO! 0BA7 via TSAP.

**Q: Can I write values to the PLC?**  
A: Yes. `switch`, `light`, `dimmer light`, `cover`, `button`, `number`, `select`, `text`, `time`, `climate`, and Entity Sync all support writes, and the `s7plc.write_multi` service writes arbitrary addresses.

**Q: Do I need to know PLC programming?**  
A: Basic knowledge helps. You need to know your data block structure and addresses.

**Q: Can I use symbolic names?**  
A: No. S7 controllers are addressed absolutely (area + offset), which on S7-1200/1500 requires non-optimized data blocks. On LOGO! controllers you can use the LOGO! element names.

**Q: Why does my new PLC show "Disconnected"?**  
A: The connection opens only when an entity needs it. Add the first entity in the side panel and the status becomes **Connected**.

**Q: Where do I add entities?**  
A: In the **S7 PLC** side panel of the Home Assistant sidebar, not in the integration settings.

---

## Troubleshooting

Common issues:

- **Integration not listed after installing**: Restart Home Assistant
- **Connection fails**: Check network, firewall, rack/slot values, and PUT/GET access on S7-1200/1500
- **"Disconnected" right after setup**: Expected until the first entity exists
- **Wrong values**: Verify address, data type, offset, and that the data block is not optimized
- **Slow updates**: Adjust scan interval, check network latency
- **Intermittent disconnects**: Review timeout settings, network stability

See [Troubleshooting Guide](docs/troubleshooting.md) for complete solutions.

---

## Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes with clear commit messages
4. Add documentation for new features
5. Open a Pull Request

### Development

Local development requires Python and Node.js. Install both dependency sets and run the backend and panel DOM test suites:

```bash
python -m pip install -r requirements_dev.txt
npm ci

python -m pytest tests -v
npm run test:panel
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the complete environment setup, focused test commands, frontend test structure, coverage checks, and pull request guidelines.

This project also uses [pre-commit](https://pre-commit.com/):

```bash
pre-commit run --files <file1> [<file2> ...]
```

---

## Roadmap

- [x] Multiple entity types
- [x] UI-only configuration
- [x] State synchronization
- [x] Entity sync (write HA entities to PLC)
- [x] TSAP connection support
- [x] Import/Export configuration
- [x] Climate entities (direct and setpoint control)
- [x] Dimmer light with brightness control
- [x] Position-based cover with stop
- [x] Performance metrics (diagnostic sensors)
- [ ] Performance optimizations

> Have ideas? Open an **issue** or **PR**!

---

## Releases

See [Releases](https://github.com/xtimmy86x/ha-s7plc/releases) for downloads and
the release notes of every version.

### Upgrading from 6.x

Since version 7.0.0, entities are managed in the **S7 PLC Side Panel**; the
entity editor in the integration options has been removed. Existing config
entries, entity definitions and UIDs remain compatible: there is no destructive
migration and no need to recreate entities. After upgrading and restarting Home
Assistant, use the Side Panel for entities and **Configure** for connection
settings.

Before a major upgrade, download an entity backup from **Advanced YAML →
Download backup** in the Side Panel.

---

## Security & Safety

- Use on **trusted networks** only: the S7 protocol used here is neither authenticated nor encrypted
- Anything Home Assistant can write, an automation or a dashboard user can write too: expose only what is safe to operate remotely, and keep safety functions in the PLC
- Apply standard Home Assistant secrets handling
- Consider read-only DBs for monitoring to prevent accidental writes
- Test thoroughly in non-production environments first

---

## License

This project is licensed under the MIT License - see [LICENSE](LICENSE) for details.

---

## Acknowledgements

- Built on [`pyS7`](https://github.com/xtimmy86x/pyS7) library
- Inspired by the Home Assistant community
- Not affiliated with Siemens AG or Home Assistant

---

## Support

- 📖 Read the [documentation](docs/README.md)
- 🐛 Report bugs via [GitHub Issues](https://github.com/xtimmy86x/ha-s7plc/issues)
- 💬 Discuss in [Home Assistant Community](https://community.home-assistant.io/)
- ☕ [Buy me a coffee](https://www.buymeacoffee.com/xtimmy86x) if this helps you!
