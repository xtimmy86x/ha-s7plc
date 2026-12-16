# S7 Addressing Reference

Every entity points to PLC data through an **absolute address**: a memory area,
a data type and a byte offset. This page describes the address syntax accepted
by the integration.

> [!TIP]
> You do not have to type addresses by hand. The entity editor has a **guided**
> address builder that composes the address from drop-down choices. See
> [Address fields](sidepanel.md#address-fields).

## Contents

- [Address format](#address-format)
- [Data types](#data-types)
- [Inputs, outputs and flags](#inputs-outputs-and-flags)
- [Addressing rules](#addressing-rules)
- [Important notes](#important-notes)
- [LOGO! addressing](#logo-addressing)
- [Finding the right address](#finding-the-right-address)
- [Common mistakes](#common-mistakes)

## Address format

A data block address has this form:

```text
DB<number>,<type><offset>[.<bit or length>]
```

| Part | Meaning | Example |
|---|---|---|
| `DB<number>` | Data block number | `DB1` |
| `<type>` | Data type identifier | `X`, `INT`, `REAL` |
| `<offset>` | Byte offset inside the data block | `0`, `12` |
| `.<bit>` | Bit number 0–7, for bits only | `.3` |
| `.<length>` | Maximum length, for strings only | `.20` |

Examples: `DB1,X0.3` is bit 3 of byte 0 in DB1; `DB5,REAL12` is a REAL starting
at byte 12 of DB5; `DB2,S10.20` is a 20-character STRING at byte 10 of DB2.

Addresses are not case sensitive.

## Data types

Each type has a short and a long identifier. Both are accepted and equivalent;
this documentation uses them interchangeably.

| S7 type | Identifiers | Example | Size | Range / description |
|---|---|---|---|---|
| Bool | `X` | `DB1,X0.0` | 1 bit | `false` / `true` |
| Byte | `B`, `BYTE` | `DB1,B0` | 8 bits | 0 to 255 |
| USInt | `USINT`, `USI` | `DB1,USINT0` | 8 bits | 0 to 255 |
| SInt | `SINT`, `SI` | `DB1,SINT0` | 8 bits | -128 to 127 |
| Char | `C`, `CHAR` | `DB1,C0` | 8 bits | Single Latin-1 character |
| Word | `W`, `WORD` | `DB1,W2` | 16 bits | 0 to 65535 |
| Int | `I`, `INT` | `DB1,I2` | 16 bits | -32768 to 32767 |
| DWord | `DW`, `DWORD` | `DB1,DW4` | 32 bits | 0 to 4294967295 |
| DInt | `DI`, `DINT` | `DB1,DI4` | 32 bits | -2147483648 to 2147483647 |
| Real | `R`, `REAL` | `DB1,R4` | 32 bits | IEEE 754 floating point |
| LReal | `LR`, `LREAL` | `DB1,LR8` | 64 bits | IEEE 754 double precision |
| Time | `TIME` | `DB1,TIME0` | 32 bits | Duration, shown in seconds. Sensor, number and select only; see [TIME durations](configuration.md#siemens-time-durations) |
| Time of day | `TOD`, `TIME_OF_DAY` | `DB1,TOD0` | 32 bits | Local clock time with millisecond precision. [Time](configuration.md#time) entities and Entity Sync only |
| String | `S`, `STRING` | `DB1,S0.20` | 2+N bytes | S7 STRING, Latin-1 text |
| WString | `WS`, `WSTRING` | `DB1,WS0.20` | 4+2N bytes | S7 WSTRING, Unicode UTF-16 text |

Other Siemens types (for example `LTIME`, `DATE`, `DATE_AND_TIME`, `LINT`, arrays
and structures as a whole) are not supported. Read the individual members of a
structure or array by their own offsets.

## Inputs, outputs and flags

Besides data blocks, the process image and the flag (merker) memory can be
addressed directly. The German mnemonics `E` (input) and `A` (output) are also
accepted.

| Area | Bit | Byte | Word (unsigned) | Int (signed) | DWord | DInt | Real |
|---|---|---|---|---|---|---|---|
| Inputs | `I0.0` | `IB0` | `IW0` | `II0` | `ID0` | `IDI0` | `IR0` |
| Outputs | `Q0.0` | `QB0` | `QW0` | `QI0` | `QD0` | `QDI0` | `QR0` |
| Flags | `M0.0` | `MB0` | `MW0` | `MI0` | `MD0` | `MDI0` | `MR0` |

`TIME` is available in data blocks only.

> [!NOTE]
> Inputs are overwritten by the PLC at every cycle, so writing to them has no
> lasting effect. Outputs written from Home Assistant are overwritten as well if
> the PLC program assigns them. For commands, prefer a flag or a data block bit
> that the PLC program evaluates.

On a LOGO! entry, names such as `I1`, `Q1` and `M1` are LOGO! elements, not S7
areas. See [LOGO! addressing](#logo-addressing).

## Addressing Rules

### Offsets

Always take the offset from the **Offset** column of the data block in the PLC
project:

- Bits, bytes and characters can be at any byte.
- In a standard (non-optimized) data block, the PLC places every multi-byte
  value (`WORD`, `INT`, `DWORD`, `DINT`, `REAL`, `LREAL`, `TIME`, strings) at an
  **even** byte offset. An odd offset for one of these types is almost always a
  mistake.
- A STRING occupies its declared length plus 2 header bytes; a WSTRING occupies
  twice its declared length plus 4 header bytes.

A value read from the wrong offset, or with the wrong type, is not rejected by
the PLC: it simply produces a meaningless number.

### Signed vs unsigned integers

Choose the identifier that matches the data type declared in the PLC:

| Size | Unsigned | Signed |
|---|---|---|
| 8 bits | `B` / `USINT` (0 to 255) | `SINT` (-128 to 127) |
| 16 bits | `W` (0 to 65535) | `I` (-32768 to 32767) |
| 32 bits | `DW` (0 to 4294967295) | `DI` (-2147483648 to 2147483647) |

Reading a signed value with an unsigned identifier (or the opposite) gives
wrong results as soon as the value is negative or large: `-1` stored in an INT
is read as `65535` with `W`.

## Important Notes

### S7-1200/1500 Optimized Blocks

For S7-1200/1500 PLCs:

- If you use **absolute addresses** (DB + byte/bit offsets), ensure the data blocks you read/write are **not optimized**
- Disable *Optimized block access* for those DBs in TIA Portal
- Otherwise byte/bit offsets may not match your source symbols
- Optimized blocks use symbolic access which is not compatible with absolute addressing

### Data Type Conversion

The integration automatically handles conversions:

- **Binary sensors**: A bit is `on` when true. Numeric values can be compared with a threshold; see [numeric comparison binary sensors](sidepanel.md#numeric-comparison-binary-sensors)
- **Sensors**: Numeric types become numbers; STRING and CHAR are decoded as Latin-1, WSTRING as UTF-16
- **Numbers**: Respects min/max bounds and converts to appropriate PLC type on write
- **Switches/Lights**: Boolean values (true/false) are written as 1/0 to bit addresses

To scale or transform a value (for example tenths of a degree to degrees), use a
[value conversion](value-conversions.md) rather than a different data type.

## LOGO! Addressing

A LOGO! exposes all of its data through one variable memory (VM), which the S7
protocol sees as **DB1**. Where each input, output or flag sits in that memory
depends on the LOGO! generation, so select the right **PLC family** when you add
the controller.

| | LOGO! 0BA7 | LOGO! 8 (0BA8) | LOGO! 9 |
|---|---|---|---|
| **PLC family** | LOGO! 0BA7 | LOGO! 0BA8 | LOGO! 9 |
| **Connection** | TSAP (`10.00` / `10.01`) | Rack/Slot (`0` / `2`) | Rack/Slot (`0` / `2`) |
| **Network I/O** (NI, NQ, NAI, NAQ) | Not available | Available | Available |

### Using LOGO! names

With a LOGO! family selected, address fields accept the names you know from
LOGO!Soft Comfort. The integration converts them to the matching `DB1` address
when the entity is saved, and rejects element numbers that do not exist on the
selected generation.

| You type | Meaning | Saved as (LOGO! 8) |
|---|---|---|
| `I1` | Digital input 1 | `DB1,X1024.0` |
| `Q3` | Digital output 3 | `DB1,X1064.2` |
| `M5` | Flag 5 | `DB1,X1104.4` |
| `AI1` | Analog input 1 | `DB1,INT1032` |
| `V10.3` | VM bit 10.3 | `DB1,X10.3` |
| `VB20` | VM byte 20 | `DB1,BYTE20` |
| `VW30` | VM word 30 | `DB1,WORD30` |
| `VD40` | VM double word 40 | `DB1,DWORD40` |

Plain `DB1,...` addresses remain valid on a LOGO! and are required for types
that have no LOGO! name, for example `DB1,INT30` or `DB1,REAL40` for a mapped
parameter.

> [!NOTE]
> On a LOGO! entry, `I1`, `Q1` and `M1` always mean LOGO! elements, numbered
> from 1. The S7 process-image syntax (`I0.0`, `Q0.0`, `M0.0`) described in
> [Inputs, outputs and flags](#inputs-outputs-and-flags) applies to SIMATIC S7
> controllers.

### Your own values: VM 0–850

Bytes **0 to 850** of the variable memory are free for your own data on every
generation. To exchange a block parameter (a setpoint, a counter value, a timer
preset) with Home Assistant, map it to a VM address in LOGO!Soft Comfort with
**Tools → Parameter VM Mapping**, then use that address (`VW10`, or
`DB1,INT10` for a signed value).

This is also the recommended way to send commands to a LOGO!: write a VM bit
that the program evaluates (on LOGO! 8 and LOGO! 9, through a network input
block that reads from the local variable memory), instead of writing an output
that the program overwrites at every cycle.

### Fixed mapping: LOGO! 0BA7

| Element | LOGO! address | S7 address | Type |
|---|---|---|---|
| Digital inputs | `I1` to `I24` | `DB1,X923.0` to `DB1,X925.7` | Bit |
| Analog inputs | `AI1` to `AI8` | `DB1,INT926` to `DB1,INT940` | INT |
| Digital outputs | `Q1` to `Q16` | `DB1,X942.0` to `DB1,X943.7` | Bit |
| Analog outputs | `AQ1` to `AQ2` | `DB1,INT944` to `DB1,INT946` | INT |
| Digital flags | `M1` to `M27` | `DB1,X948.0` to `DB1,X951.2` | Bit |
| Analog flags | `AM1` to `AM16` | `DB1,INT952` to `DB1,INT982` | INT |

Additional addresses without a LOGO! name:

| VM address | Description | S7 address |
|------------|-------------|-----------------|
| V984 | Diagnostic bit array | `DB1,BYTE984` |
| V985–V990 | Clock: year, month, day, hour, minute, second | `DB1,BYTE985` (year) |

### Fixed mapping: LOGO! 8 (0BA8)

| Element | LOGO! address | S7 address | Type |
|---|---|---|---|
| Digital inputs | `I1` to `I24` | `DB1,X1024.0` to `DB1,X1026.7` | Bit |
| Analog inputs | `AI1` to `AI8` | `DB1,INT1032` to `DB1,INT1046` | INT |
| Digital outputs | `Q1` to `Q20` | `DB1,X1064.0` to `DB1,X1066.3` | Bit |
| Analog outputs | `AQ1` to `AQ8` | `DB1,INT1072` to `DB1,INT1086` | INT |
| Digital flags | `M1` to `M64` | `DB1,X1104.0` to `DB1,X1111.7` | Bit |
| Analog flags | `AM1` to `AM64` | `DB1,INT1118` to `DB1,INT1244` | INT |
| Network inputs | `NI1` to `NI64` | `DB1,X1246.0` to `DB1,X1253.7` | Bit |
| Network analog inputs | `NAI1` to `NAI32` | `DB1,INT1262` to `DB1,INT1324` | INT |
| Network outputs | `NQ1` to `NQ64` | `DB1,X1390.0` to `DB1,X1397.7` | Bit |
| Network analog outputs | `NAQ1` to `NAQ32` | `DB1,INT1406` to `DB1,INT1468` | INT |

### Fixed mapping: LOGO! 9

LOGO! 9 uses its own memory layout; the LOGO! 8 addresses above do not apply.

| Element | LOGO! address | S7 address | Type |
|---|---|---|---|
| Digital inputs | `I1` to `I64` | `DB1,X6024.0` to `DB1,X6031.7` | Bit |
| Analog inputs | `AI1` to `AI16` | `DB1,INT6040` to `DB1,INT6070` | INT |
| Digital outputs | `Q1` to `Q60` | `DB1,X6104.0` to `DB1,X6111.3` | Bit |
| Analog outputs | `AQ1` to `AQ16` | `DB1,INT6120` to `DB1,INT6150` | INT |
| Digital flags | `M1` to `M128` | `DB1,X6184.0` to `DB1,X6199.7` | Bit |
| Analog flags | `AM1` to `AM128` | `DB1,INT6216` to `DB1,INT6470` | INT |
| Float analog flags | `FAM1` to `FAM32` | `DB1,REAL6728` to `DB1,REAL6852` | REAL |
| Network inputs | `NI1` to `NI512` | `DB1,X6984.0` to `DB1,X7047.7` | Bit |
| Network analog inputs | `NAI1` to `NAI128` | `DB1,INT7112` to `DB1,INT7366` | INT |
| Network outputs | `NQ1` to `NQ480` | `DB1,X7624.0` to `DB1,X7683.7` | Bit |
| Network analog outputs | `NAQ1` to `NAQ128` | `DB1,INT7752` to `DB1,INT8006` | INT |
| Network float analog inputs | `NFAI1` to `NFAI32` | `DB1,INT8264` to `DB1,INT8326` | INT |
| Network float analog outputs | `NFAQ1` to `NFAQ32` | `DB1,INT8392` to `DB1,INT8454` | INT |

The sources of these tables and the handling of reserved VM ranges are
documented in [LOGO! addressing profiles](logo-addressing.md).

### LOGO! clock values

Weekly-timer on/off times are stored by the LOGO! as BCD words. The **LOGO!
time BCD** value conversion shows them as `HHMM` numbers (0–2359) in a number
entity, and the [schedule dashboard card](schedule-card.md) edits them with a
time picker.

## Address Validation

Addresses are checked when an entity is saved:

- **Syntax**: area, type identifier, offset, and a bit number between 0 and 7
- **Type**: the data type must suit the field, for example a bit for a switch
  command or a STRING/WSTRING for a text entity
- **LOGO! ranges**: on a LOGO! entry, element numbers must exist on the selected
  LOGO! generation

An invalid address is rejected with an error message and nothing is saved. The
check does not contact the PLC, so an address that is valid but does not exist
in the PLC is accepted and the entity then shows as unavailable.

## Finding the Right Address

### TIA Portal (S7-1200/1500)

1. Open your project in TIA Portal
2. Navigate to the Program blocks section
3. Open the Data Block you want to read/write
4. Note the offset shown for each variable
5. Use format: `DB<number>,<type><offset>`

### Step 7 (S7-300/400)

1. Open your project in Step 7
2. Open the data block in the DB editor
3. Check the byte offset column for each variable
4. Use format: `DB<number>,<type><offset>`

### LOGO!Soft Comfort

1. For inputs, outputs and flags, use the LOGO! name directly (`I1`, `Q2`,
   `M3`, `AI1`); no project change is needed.
2. For block parameters, open **Tools → Parameter VM Mapping**, assign the
   parameter to a free VM address between 0 and 850 and transfer the program.
3. Use that VM address in Home Assistant with the type shown in the mapping
   table (for example `VW10` for a word).

## Common Mistakes

### Wrong offset
```
❌ DB1,R1  (REAL at byte 1: multi-byte values never start at an odd offset)
✅ DB1,R2  (the offset shown in the Offset column of the DB)
```

### Offset of the variable name instead of the value
```
❌ Counting variables by hand (a BOOL followed by an INT is not at byte 1)
✅ Reading the Offset column after compiling the data block
```

### Missing bit index
```
❌ DB1,X0  (incomplete bit address)
✅ DB1,X0.0  (bit 0 of byte 0)
```

### Wrong type for signed value
```
❌ DB1,W0  (using WORD for a signed INT value in PLC)
✅ DB1,I0  (use I for signed INT)
```

### Wrong type for unsigned value
```
❌ DB1,I0  (using INT for an unsigned WORD value in PLC)
✅ DB1,W0  (use W for unsigned WORD)
```

### String vs WString confusion
```
❌ DB1,S0.20  (for Unicode text stored as WSTRING in PLC)
✅ DB1,WS0.20  (use WS for WSTRING, Unicode UTF-16)
```
STRING and CHAR use Latin-1 (ISO-8859-1), one byte per character. This includes
`°`, `ü`, and `é`. WSTRING uses UTF-16 for Unicode text. STRING writes containing
characters outside Latin-1, such as `€` or emoji, are rejected; use WSTRING for
those values.

### Optimized DB on S7-1200/1500
```
❌ Using DB1,W10 on an optimized block
✅ Disable "Optimized block access" in block properties
```

## Next Steps

- Return to [Configuration Guide](configuration.md)
- Learn about [Advanced Features](advanced-features.md)
- Check [Examples](examples.md) for real-world addressing scenarios
