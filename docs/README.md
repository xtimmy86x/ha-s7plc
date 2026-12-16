# ha-s7plc Documentation

## Start here

| Guide | Read it when |
|---|---|
| **[Getting Started](getting-started.md)** | You are installing the integration for the first time. |
| **[Side Panel Guide](sidepanel.md)** | You want to add, edit, back up or bulk-edit entities. |
| **[Troubleshooting](troubleshooting.md)** | Something does not work. |

## Reference

| Guide | Content |
|---|---|
| [Configuration Guide](configuration.md) | Connection types and settings, every entity type and its fields, availability policies, export and import. |
| [S7 Addressing](addressing.md) | Address syntax, data types, inputs/outputs/flags, LOGO! names and mapping tables. |
| [Value Conversions](value-conversions.md) | Multipliers, linear scales, enumerations, custom expressions, PLC durations and the YAML schema. |
| [Advanced Features](advanced-features.md) | State synchronization, pulse and single-fire commands, Entity Sync, services, manual connection control, performance metrics. |
| [Schedule Card](schedule-card.md) | Dashboard card to edit on/off times stored in the PLC. |
| [Examples](examples.md) | Ready-to-copy configurations and common use cases. |
| [LOGO! addressing profiles](logo-addressing.md) | Technical background of the LOGO! mapping tables and their sources. |

## Where do I find...

| Question | Answer |
|---|---|
| How do I prepare an S7-1200/1500? | [Getting Started: Prepare the PLC](getting-started.md#2-prepare-the-plc) |
| Which rack and slot do I use? | [Connection types](configuration.md#connection-types) |
| Why is my PLC "Disconnected" after setup? | [On-demand connections](configuration.md#on-demand-connections) |
| How do I write an address? | [Address format](addressing.md#address-format) |
| How do I address LOGO! inputs and outputs? | [LOGO! addressing](addressing.md#logo-addressing) |
| How do I scale an analog value? | [Value Conversions](value-conversions.md) |
| How do I control an RGB or RGBW light? | [RGB and RGBW lights](configuration.md#rgb-and-rgbw-lights) |
| How do I edit a clock time stored in the PLC? | [Time entities](configuration.md#time) and the [Schedule Card](schedule-card.md) |
| How do I show PLC seconds as mm:ss? | [PLC durations in seconds](value-conversions.md#plc-durations-in-seconds) |
| How do I keep physical buttons and Home Assistant in sync? | [State Synchronization](advanced-features.md#state-synchronization) |
| How do I send a Home Assistant value to the PLC? | [Entity Sync](advanced-features.md#entity-sync) |
| How do I monitor many alarm bits? | [Alarm groups](sidepanel.md#alarm-groups) |
| How do I back up my entities? | [Export and import](configuration.md#export-and-import) |
| How do I write several addresses from an automation? | [Services](advanced-features.md#services) |

Contributing to the project? See [CONTRIBUTING.md](../CONTRIBUTING.md).
