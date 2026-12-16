# Getting Started

This guide takes you from nothing to a working PLC value in Home Assistant. It
covers the first installation only; every step links to the reference page with
the full details.

**What you will do:**

1. [Check the requirements](#1-check-the-requirements)
2. [Prepare the PLC](#2-prepare-the-plc)
3. [Install the integration](#3-install-the-integration)
4. [Add your PLC to Home Assistant](#4-add-your-plc-to-home-assistant)
5. [Check the result](#5-check-the-result)
6. [Create your first entity](#6-create-your-first-entity)

Plan for about 15 minutes, plus the time needed to download a configuration
change to the PLC if step 2 requires one.

---

## 1. Check the requirements

| You need | Details |
|---|---|
| **Home Assistant** | Any installation type (OS, Container, Supervised, Core). You must be logged in as an **administrator**. |
| **A supported controller** | SIMATIC S7-1200, S7-1500, S7-300, S7-400, or LOGO! (0BA7, 0BA8 / LOGO! 8, LOGO! 9). |
| **Network access** | Home Assistant must reach the PLC on **TCP port 102** (ISO-on-TCP). No MQTT broker, gateway or add-on is needed. |
| **The PLC addresses** | The integration uses absolute addresses such as `DB1,X0.0`. You need to know where your data is stored, or have access to the PLC project. |

The `pyS7` library is installed automatically by Home Assistant.

> [!TIP]
> Give the PLC a fixed IP address. The integration connects to the address you
> enter during setup and does not follow a PLC that changes address.

---

## 2. Prepare the PLC

Most connection problems on a first installation come from a PLC that does not
accept the connection yet. Follow the section for your controller.

### S7-1200 / S7-1500 (TIA Portal)

1. **Allow PUT/GET access.** Open the CPU **Properties → Protection & Security →
   Connection mechanisms** and tick **Permit access with PUT/GET communication
   from remote partner**.
2. **Check the access level.** Under **Protection & Security → Access level**,
   the level must allow reading (and writing, if Home Assistant will write)
   without a password. **Full access (no protection)** always works.
3. **Use non-optimized data blocks.** For every DB that Home Assistant reads or
   writes, open the DB **Properties → Attributes** and untick **Optimized block
   access**. Without this, the byte offsets the integration needs do not exist.
4. **Compile and download** the hardware configuration and the blocks to the
   PLC.

> [!WARNING]
> Changing **Optimized block access** re-initializes the data block when you
> download it. Do this while the machine can be stopped, and note the offsets
> shown in the **Offset** column afterwards: these are the numbers you will type
> in Home Assistant.

### S7-300 / S7-400 (STEP 7)

No special setting is normally required. If a protection level is configured on
the CPU (**HW Config → CPU → Protection**), make sure it does not block read or
write access. Note the rack and slot of the CPU from the hardware configuration;
the usual values are rack `0`, slot `2`.

### LOGO! 8 (0BA8) and LOGO! 9

No project change is required for the built-in inputs, outputs and flags. To
exchange your own values (setpoints, counters, parameters), map them to the
variable memory with **Tools → Parameter VM Mapping** in LOGO!Soft Comfort. If
the access-control settings of your LOGO! restrict S7 access, enable it there.

### LOGO! 0BA7

The LOGO! needs a **server connection** that Home Assistant can use: in
LOGO!Soft Comfort open **Tools → Ethernet Connections** and add one. The TSAP
values configured there are the ones you enter in Home Assistant. The setup form
proposes `10.00` (local) and `10.01` (remote).

### Quick network test

From a computer on the same network as Home Assistant:

```bash
ping <PLC_IP>
```

```bash
nc -zv <PLC_IP> 102
```

If port 102 is not reachable, fix the network (cables, VLANs, firewall) before
continuing.

---

## 3. Install the integration

Choose **one** of the two methods.

### Option A: HACS (recommended)

[HACS](https://hacs.xyz) installs the integration and notifies you about
updates.

1. Make sure HACS is installed and open **HACS** from the sidebar.
2. Search for **Siemens S7 PLC**.
3. If the search finds nothing, add the repository first: open the **⋮** menu
   (top right) → **Custom repositories**, paste
   `https://github.com/xtimmy86x/ha-s7plc`, choose the type **Integration** and
   select **Add**. Then search again.
4. Open the result and select **Download**.
5. **Restart Home Assistant** (**Settings → System → ⏻ → Restart Home
   Assistant**).

### Option B: Manual installation

1. Download the source archive of the latest version from the
   [Releases page](https://github.com/xtimmy86x/ha-s7plc/releases) and extract
   it.
2. Copy the folder `custom_components/s7plc` into the `custom_components`
   folder of your Home Assistant configuration directory. Create
   `custom_components` if it does not exist.
3. Check the result. The file `manifest.json` must be at exactly this path:

   ```text
   <config>/
   ├── configuration.yaml
   └── custom_components/
       └── s7plc/
           ├── __init__.py
           ├── manifest.json
           └── ...
   ```

4. **Restart Home Assistant.**

> [!NOTE]
> The restart is required with both methods. Until Home Assistant has
> restarted, the integration does not appear in the **Add integration** list.

---

## 4. Add your PLC to Home Assistant

1. Go to **Settings → Devices & Services**.
2. Select **+ Add integration** (bottom right).
3. Search for **Siemens S7** and select it.

<p align="center">
  <img src="images/setup/add-integration.png" alt="Add integration dialog with Siemens S7 found by the search" width="520">
</p>

The setup has two screens.

### Screen 1: connection type and PLC family

<p align="center">
  <img src="images/setup/connection-type.png" alt="First setup screen with the Connection Type and PLC family fields" width="520">
</p>

| Field | What to choose |
|---|---|
| **Connection Type** | **Rack/Slot** for almost every installation. **TSAP** for LOGO! 0BA7, or when your network setup requires explicit TSAP addressing. |
| **PLC family** | **SIMATIC S7** for S7-300/400/1200/1500, or your LOGO! generation. The family enables the matching address helpers in the entity editor. |

Use this table if you are unsure:

| Controller | Connection Type | PLC family |
|---|---|---|
| S7-1200, S7-1500, S7-300, S7-400 | Rack/Slot | SIMATIC S7 |
| LOGO! 8 (0BA8) | Rack/Slot | LOGO! 0BA8 |
| LOGO! 9 | Rack/Slot | LOGO! 9 |
| LOGO! 0BA7 | TSAP | LOGO! 0BA7 |

> [!IMPORTANT]
> The connection type (Rack/Slot or TSAP) **cannot be changed later**. To use
> the other method you must add the PLC again as a new entry. Everything else,
> including the PLC family, can be edited at any time.

### Screen 2: connection details

Only the first group of fields needs your attention. The remaining fields have
sensible defaults that you can leave unchanged.

<p align="center">
  <img src="images/setup/connection-details.png" alt="Second setup screen with the name, host, port, rack and slot filled in" width="520">
</p>

**Fields to fill in**

| Field | What to enter |
|---|---|
| **Name** | A friendly name such as `Boiler room PLC`. It becomes the device name and the prefix of every entity name. |
| **Host** | The IP address or hostname of the PLC. The list proposes devices found on your network with port 102 open. To enter an address yourself, open the list, type it and select **Add custom item** (see below). |
| **Port** | `102`, unless a router or gateway forwards a different port. |
| **Rack** / **Slot** *(Rack/Slot only)* | See the table below. |
| **Local TSAP** / **Remote TSAP** *(TSAP only)* | In the form `XX.YY`, for example `10.00` and `10.01` for LOGO! 0BA7. |

| Controller | Rack | Slot |
|---|---|---|
| S7-1200 / S7-1500 | 0 | 1 |
| S7-300 / S7-400 | 0 | 2 (check the hardware configuration) |
| LOGO! 8 (0BA8) / LOGO! 9 | 0 | 2 (proposed automatically) |

**Typing the host address.** The **Host** field is a list. If your PLC is not
proposed, open the list, type the IP address and select **Add custom item**:

<p align="center">
  <img src="images/setup/host.png" alt="Host field with a typed IP address and the Add custom item entry" width="520">
</p>

**Fields you can leave at their defaults**

| Field | Default | Purpose |
|---|---|---|
| **Connection type** | PG | The S7 connection resource used on the PLC (PG, OP or S7 Basic). Change it only if the PG connections of the PLC are all in use. |
| **Scan interval (s)** | 1 | How often entities are read. Individual entities can override it. |
| **Operation timeout (s)** | 5 | Maximum time for one read or write. |
| **Retry attempts** | 3 | Retries before an operation is reported as failed. |
| **Retry backoff start / max (s)** | 0.5 / 2 | Waiting time between retries. |
| **Optimize batch reads** | On | Groups reads into fewer requests. |
| **Enable write batching** | On | Groups writes issued at the same moment. |
| **Enable performance metrics** | Off | Adds diagnostic sensors with communication statistics. |
| **Manual connection control** | Off | Adds a switch to suspend the PLC connection. |

All of these can be changed later; see the
[connection settings reference](configuration.md#connection-settings-reference).

Select **Submit**. Home Assistant opens a test connection to the PLC:

- **Success**: the PLC is created. Home Assistant asks for an optional area;
  choose one or select **Skip and finish**.
- **"Cannot connect to the PLC"**: nothing is saved. Correct the values and
  submit again, or see [if something goes wrong](#if-something-goes-wrong).

<p align="center">
  <img src="images/setup/device-created.png" alt="Confirmation dialog shown after a successful connection test, with the device name and the area field" width="520">
</p>

---

## 5. Check the result

After a successful setup you should see:

- your PLC under **Settings → Devices & Services → Siemens S7**, with one
  device and its **connection** binary sensor. The **⚙** button on the entry
  opens the connection settings (**Configure**);
- a new **S7 PLC** item in the Home Assistant **sidebar** (administrators only).
  If it is missing, reload the browser page.

<p align="center">
  <img src="images/setup/integration-page.png" alt="Siemens S7 integration page listing the new PLC entry, with the S7 PLC item in the sidebar" width="820">
</p>

Open **S7 PLC** in the sidebar. The panel shows your PLC with no entities yet:

<p align="center">
  <img src="images/setup/panel-empty.png" alt="S7 PLC side panel for a new PLC: Disconnected badge, the on-demand connection note and an empty entity list" width="820">
</p>

> [!NOTE]
> **The PLC shows "Disconnected". This is normal.** The setup test connection
> is temporary. The integration opens the real connection only when there is
> something to read or write, and a new PLC has no entities yet. The status
> changes to **Connected** as soon as you create the first entity in the next
> step. See [on-demand connections](configuration.md#on-demand-connections).

---

## 6. Create your first entity

Entities are created in the **S7 PLC** side panel, not in the integration
settings. Start with something simple that you can verify, such as a bit you can
toggle or a value you can see in the PLC project.

1. Open **S7 PLC** from the sidebar. With several PLCs, select the right one in
   the header.
2. Select a category on the left, for example **Binary sensors** for a bit or
   **Sensors** for a number.
3. Select **Add binary sensor** (or **Add sensor**).
4. Fill in the **address**. The **guided** builder asks for the memory area, DB
   number, data type, offset and bit, and shows the resulting address. You can
   also switch to **Type manually** and enter it directly:

   | You want to read | Example address |
   |---|---|
   | A bit in a data block | `DB1,X0.0` |
   | A 16-bit integer | `DB1,INT2` |
   | A floating-point value | `DB1,REAL4` (or the short form `DB1,R4`) |
   | A flag (merker) bit | `M10.0` |
   | LOGO! input 1 / analog input 1 | `I1` / `AI1` |

5. Optionally choose a **device class** (for example *Temperature*, which also
   sets the unit) and enter a **name** further down in the form. Without a name,
   it is derived from the address.
6. Select **Save changes**.

The example below reads a REAL value at byte 4 of DB1. The **address preview**
shows the address built from your choices:

<p align="center">
  <img src="images/setup/first-entity-editor.png" alt="Add sensor editor with memory area DB, DB number 1, data type Real and offset 4, giving the address preview DB1,R4" width="760">
</p>

The entity card appears with its live value, and the connection badge in the
header turns to **Connected**:

<p align="center">
  <img src="images/setup/first-entity-result.png" alt="Side panel after saving: Connected badge and the Flow temperature sensor card showing 68.4 °C" width="820">
</p>

The entity is now a normal Home Assistant entity:
you can add it to dashboards and use it in automations.

> [!TIP]
> If the card shows **unavailable** or a wrong value, the connection works but
> the address does not match the PLC data. Check the DB number, the offset and
> the data type against your PLC project. See
> [S7 Addressing](addressing.md#common-mistakes).

---

## If something goes wrong

| Symptom | Likely cause | What to do |
|---|---|---|
| **Siemens S7** is not in the **Add integration** list | Home Assistant was not restarted, or the files are in the wrong folder | Restart Home Assistant. For a manual installation, check the folder structure in step 3. Clear the browser cache. |
| **Cannot connect to the PLC** | Wrong IP, rack/slot or TSAP; port 102 blocked; PUT/GET not permitted | Repeat the [network test](#quick-network-test), then check [step 2](#2-prepare-the-plc) and the rack/slot table. |
| **The selected PLC family is not compatible with this connection method** | LOGO! 0BA7 selected together with Rack/Slot | Choose **TSAP** for LOGO! 0BA7. |
| **This PLC is already configured** | An entry with the same host and connection parameters exists | Use the existing entry, or delete it first. |
| The setup works but the PLC shows **Disconnected** | No entity exists yet | Expected. Create an entity ([step 6](#6-create-your-first-entity)). |
| The **S7 PLC** sidebar item is missing | You are not an administrator, or the browser still has the old page | Log in as an administrator and reload the page. |
| An entity is **unavailable** on S7-1200/1500 | The DB is still optimized, or PUT/GET is not permitted | Check [step 2](#s7-1200--s7-1500-tia-portal). |

More cases are covered in the [Troubleshooting Guide](troubleshooting.md).

---

## Updating and removing

- **Update (HACS):** HACS shows available updates; install the update and
  restart Home Assistant.
- **Update (manual):** replace the `custom_components/s7plc` folder with the new
  version and restart Home Assistant.
- **Before a major update:** download a backup of your entities from the side
  panel (**Advanced YAML → Download backup**).
- **Remove:** delete the PLC entry under **Settings → Devices & Services →
  Siemens S7**, then remove the integration in HACS (or delete the folder) and
  restart.

---

## Next steps

- [Side Panel Guide](sidepanel.md): everything the entity editor can do.
- [Configuration Guide](configuration.md): all entity types and their fields.
- [S7 Addressing](addressing.md): address syntax, data types and LOGO! mapping.
- [Examples](examples.md): ready-to-copy configurations.
- [Advanced Features](advanced-features.md): state sync, pulse commands, entity
  sync, services and metrics.
