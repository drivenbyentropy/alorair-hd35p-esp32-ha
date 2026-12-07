# HD35P (non-Wi-Fi Sentinel) over CAN — ESPHome + Home Assistant

**Rendered page:** https://drivenbyentropy.github.io/alorair-hd35p-esp32-ha/

Two-way local control of an **AlorAir Sentinel HD35P** (35-pint crawlspace unit, non-Wi-Fi, wired
remote jack) is working with ESPHome + Home Assistant, with no cloud dependency. The HD55P/HD55S work
in the [Home Assistant community thread](https://community.home-assistant.io/t/automate-alorair-sentinel-hd55-dehumidifier/306084)
and [EiNSTeiN's esphome-alorair-sentinel-hd55p repository](https://github.com/EiNSTeiN-/esphome-alorair-sentinel-hd55p)
provided the starting point, but the
HD35P is a **different controller revision**: 50 kbit/s, and the byte map is shifted relative to the
published HD35P documents. The following describes what works on the delivered unit, including fields
that are not documented elsewhere.

**Unit examined** — from the nameplate of the delivered machine, so the revision below is unambiguous:

| Nameplate | |
|---|---|
| Model | **Sentinel HD35P** |
| Build date | manufactured **2025-12-10** |
| Power supply | 110–120 V AC, 60 Hz, **2.9 A** |
| BCSC / full-load current | 15 A / 0.41 A |
| Compressor | RLA **2.2 A**, LRA **13.2 A** |
| Fan motor | 0.05 HP |
| Refrigerant | R32, **6.35 oz**, safety group **A2L** |
| Max design pressure | 35 bar high side / 15 bar low side |
| Capacity | 35 PPD @ 80 °F / 60 % RH — and **23 PPD @ 65 °F / 60 % RH** |
| Approval | ETL Intertek **4007648**, conforms to UL 60335-1 / -2-40, CSA C22.2 No. 60335-1 / -2-40 |

The published specification gives a humidistat range of 25–80 % in 5 % steps, while this unit's
setpoint value on the bus runs **35–90 in 1 % steps**, with 34 meaning continuous mode. Both the range
and the field map were taken from this machine, not from the manual.

## Hardware

| Part | Notes |
|---|---|
| AlorAir Sentinel HD35P, non-Wi-Fi | The unit with the RJ45 remote jack. The Wi-Fi variant is not usable for a local-only integration. |
| **Olimex ESP32-EVB-IND** | Used instead of the ECAN-E02. Ethernet, onboard CAN transceiver on screw terminals, **USB flashing with no soldering**. The ECAN-E02 requires wires soldered to six ~0.5 mm conformal-coated pads inside the case. |
| 5 V supply for the board | The Olimex takes **5 V** (micro-USB or the 5 V terminal). |
| RJ45 male breakout with screw terminals (FdcZeyxior 2-pack, 20 cm lead) | Plugs into the unit's remote jack; the handset and the ESP32 then share the bus. The flexible lead matters: a rigid breakout board levers on the plastic socket. |
| The stock wired remote | Not required for Home Assistant or ESP32 control — it was bought only to characterise the protocol during reverse engineering. Useful during that work: it proves the port works, supplies reference values for decoding, and serves as a fallback control head. |
| CAT-5 patch cable | Also not required for Home Assistant or ESP32 control — it was used during the reverse-engineering work to keep the handset inline in the tap and to reach the unit. Only 3 of its conductors are used. |

## Wiring

`RJ45 pin 4 = CAN_L`, `pin 5 = CAN_H`, `pin 8 = GND`. **Pin 7 is +5 V out of the unit — leave it
disconnected and insulated.** It must not power the bridge and must never touch the 12 V side.

At the Olimex these land on the `G H L` screw terminals: `G` = CAN_G/GND, `H` = CAN_H, `L` = CAN_L.

![Wiring: HD35P RJ45 jack → breakout → Olimex CAN terminals](wiring.svg?v=7d0a960bcb)

Number the breakout terminals with a continuity meter against the plug contacts; the printed order,
the conductor colours and T568B are not reliable.

Two electrical details dominate troubleshooting:

**1. Termination.** Meter across CAN_H/CAN_L:
- unit alone = **120 Ω** (the unit terminates its end);
- unit + handset = **60 Ω** (the handset terminates too).

60 Ω is correct for the assembled rig. The Olimex carries R15 = 120 Ω across CANH/CANL gated by
solder jumper `CAN_T1`, **which ships open** — leave it open for a mid-bus listener stub. A third
terminator reads ~40 Ω, and that is the fault worth looking for.

**2. CANH/CAN_L are not interchangeable.** A termination resistor is symmetric, so a reversed pair still
meters 60 Ω, and the dehumidifier keeps communicating with its own handset — only the bridge node is
silenced. The symptom is zero frames at every bit rate, no bus errors, and a healthy impedance reading.

The correct state, checked with the unit running and a DC voltmeter, black probe on `G`:

- recessive is ~2.5 V; dominant pulls CAN_H up toward ~3.5 V and CAN_L down toward ~1.5 V;
- therefore **the terminal labelled `H` reads higher on average than the one labelled `L`**. These two
  figures are the acceptance criterion for the tap; the H/L pair is only correct when that relation
  holds.

## ESPHome

`board: esp32-evb`, `framework: esp-idf`, ESPHome 2026.10.1. Onboard CAN is **TX GPIO5 / RX GPIO35**.
Ethernet is LAN8720 (`mdc 23`, `mdio 18`, `clk GPIO0 CLK_EXT_IN`, `phy_addr 0`; add `power_pin: GPIO12`
only if the PHY refuses to link). Flashing is over USB (CH340) — no serial pads, no soldering — and OTA afterwards. The commands are in
[Flashing](#flashing) below.

```yaml
canbus:
  - platform: esp32_can
    id: can0
    tx_pin: GPIO5
    rx_pin: GPIO35
    can_id: 0x123
    bit_rate: 50kbps        # documented HD35P rate; 125k was silent on this unit
    max_frames_per_loop: 200
    mode: LISTENONLY        # NORMAL only after commands are proven
```

The frame set was captured passively with the handset attached. Payload bytes appear in the log only at
VERBOSE level; DEBUG shows frame headers alone. The `max_frames_per_loop: 200` in the configuration
above is required to keep up with the bus rate.

## Repository contents

| Path | What it is |
|---|---|
| `esphome/common.yaml` | board, API/OTA, the whole CAN protocol and every entity — no network config |
| `esphome/dehumidifier-hd35p-wifi.yaml` | WiFi build: includes `common.yaml`, for the first USB flash and anywhere there is no cable |
| `esphome/dehumidifier-hd35p-ethernet.yaml` | Ethernet build: includes `common.yaml`, the more reliable transport |
| `esphome/secrets.example.yaml` | the values the configurations expect |
| `wiring.svg` | the diagram on this page, as a standalone file |
| `tools/parse_canbus_log.py` | turns an ESPHome CAN verbose log into a table of distinct payloads |
| `tools/record_entity_states.py` | records entity transitions through the API, with a t=0 baseline |
| `build.py` | regenerates this page and the README from the markdown source |
| `index.html` | this page |

The protocol code lives in one file and the two transports are thin wrappers, so a change to a decode or
a command cannot diverge between WiFi and Ethernet. Neither wrapper defines both interfaces: ESP32 needs
a `network:` priority list to run them together, and nothing here needs that.

No keys, host addresses or captures are committed: `.gitignore` excludes `secrets.yaml`, `.esphome/`,
firmware binaries and capture logs.

## Flashing

Two builds share one protocol file. They differ only in the transport, so every command below is given
for both — pick the one you are flashing.

| Build | Node name | When |
|---|---|---|
| `dehumidifier-hd35p-wifi.yaml` | `hd35p-can-wifi` | first USB flash, and anywhere no cable reaches |
| `dehumidifier-hd35p-ethernet.yaml` | `hd35p-can-eth` | the more reliable link, where a cable is practical |

The ESP32 ROM bootloader listens on UART0 only, so the first image goes in over USB. The Olimex board
carries a CH340 USB-serial bridge wired for auto-reset, so no BOOT/RST sequence and no soldering are
needed. Every later change goes over the air.

### 1. Prepare the configuration

```
git clone https://github.com/drivenbyentropy/alorair-hd35p-esp32-ha
cd alorair-hd35p-esp32-ha
cp esphome/secrets.example.yaml esphome/secrets.yaml
```

Fill in `secrets.yaml`: an API key from `openssl rand -base64 32` (ESPHome rejects the all-zeros key),
plus the 2.4 GHz SSID and passphrase if you are using the WiFi build. The Ethernet build reads only the
key.

ESPHome 2026.10 or newer is required: `pip install esphome` in a virtualenv, or the ESPHome add-on in
Home Assistant.

### 2. First flash over USB

Connect the board's USB port. The dehumidifier and the CAN wiring stay disconnected for this step, and
USB power is sufficient.

| Host | Port |
|---|---|
| Linux | `/dev/ttyUSB0` — check with `dmesg` after plugging in |
| macOS | `/dev/cu.usbserial-*` |
| Windows | `COMx` in Device Manager |

For WiFi:

```
esphome run esphome/dehumidifier-hd35p-wifi.yaml --device /dev/ttyUSB0
```

For Ethernet:

```
esphome run esphome/dehumidifier-hd35p-ethernet.yaml --device /dev/ttyUSB0
```

Both compile the image, upload it over serial and then attach to the log. A healthy first boot ends with
the network connection established and the API listening; `canbus` stays silent until the unit is wired
and polling is enabled, which is expected. On the Ethernet build, plug the network cable in after the
first boot and before expecting the device in Home Assistant.

On Linux a permission error on the port means the user is not in `dialout`: add it
(`sudo usermod -aG dialout $USER`, then log out and back in), or install a udev rule that gives the port
mode `0660` with group `dialout`.

### 3. Over-the-air updates

Once the node is on the network, every later change goes over the air on port 3232 — no USB and no case
opening. Same build you flashed:

For WiFi:

```
esphome run esphome/dehumidifier-hd35p-wifi.yaml
esphome upload esphome/dehumidifier-hd35p-wifi.yaml --device <host-or-address>
```

For Ethernet:

```
esphome run esphome/dehumidifier-hd35p-ethernet.yaml
esphome upload esphome/dehumidifier-hd35p-ethernet.yaml --device <host-or-address>
```

The ESPHome dashboard equivalent is **Install → Wirelessly**. OTA targets the node name, not the friendly
name: `esphome.name` is the mDNS/OTA identity and the key a DHCP reservation matches, so keep it stable
when the friendly name changes.

The first OTA is also the point to confirm the node reboots without acting on the appliance: the
`restore_mode: DISABLED` switches must leave the unit untouched, and every entity should populate from
the first status frame the unit sends.

### 4. Switching build

Flashing the other build is the same `esphome run` with the other file, over OTA or USB. Two details
change with it:

- the node name changes (`hd35p-can-wifi` ↔ `hd35p-can-eth`), and the node name is the OTA and mDNS
  identity — flash the new build while the old one still answers, or fall back to USB;
- the Ethernet interface has a **different MAC address** from the WiFi interface, so the DHCP reservation
  has to be made again for the wired interface.

The Ethernet PHY is a LAN8720: `mdc_pin: GPIO23`, `mdio_pin: GPIO18`, `clk: GPIO0` in `CLK_EXT_IN` mode,
`phy_addr: 0`. Uncomment `power_pin: GPIO12` only if no link appears. Do not enable both `wifi:` and
`ethernet:` in one build without a `network:` priority list — ESPHome requires it on ESP32, and only one
interface can be primary.

### 5. Add it to Home Assistant

The node is discovered automatically once it is on the network; otherwise **Settings → Devices &
Services → Add Integration → ESPHome**, with the node name or address and the API key from
`secrets.yaml`. This is the same for both builds.

Entities added by a later firmware update do not appear until the integration is reloaded, and renaming
the device does not rename existing entity IDs — those are sticky, so decide the naming before adoption
or budget a UI rename pass.

## Protocol

Everything is on standard ID **0x123**, DLC 8, ~22 frames/s. Two frame types share the ID and are
distinguished by **byte 0**:

- `byte 0 == 0x01` → the **handset's** frame (poll or button). Bytes 3–4 are the *handset's own*
  sensor readings and must not be decoded as unit state.
- anything else → the **unit's status** frame.

### Status frame

| Byte | Meaning | Confidence |
|---|---|---|
| 0 | unit internal RH % | verified against display |
| 1 | setpoint % (35–90 on the bus; 34 = continuous) | verified against display and against written commands |
| 2 | constant `0x32` (50) in every captured frame | unexplained, never varies |
| 3 | room temperature °C | verified against display |
| 4 | evaporator/coil temperature °C — 18–20 idle, 3–6 running | good correlation |
| 5 | status bits, below | every bit exercised deliberately |
| 6 | bit `0x10` = **pump drain mode**; `0x04` = **compressor running** | both verified against the panel and the machine |
| 7 | bit `0x20` = **startup/ready**, clear ~2.9 s after a cold start | mains power cycle |

Byte 5 bits: `0x01` demand · `0x02` satisfied/idle while powered · `0x08` continuous ·
`0x10` pump running · `0x20` compressor stop/protection condition · `0x40` sensor source = handset ·
`0x80` **abnormal state** (see [`Fault`](#what-fault-means)).

**Power is derived, not reported:** `on = (byte5 & 0x03) != 0`. Both off states (`0x00` settled,
`0x20` just after stopping) have neither bit; every on state (`0x01`, `0x21`, `0x22`) has one.

**`0x20` is not an instantaneous state.** It sets at power-off and clears ~23 s *after* power-on, and
it also appears when the humidistat is satisfied with the unit still on. It is neither a fan bit nor a
cooldown timer. For "is the compressor actually running", use **byte 6 bit `0x04`**: it exposes a
3.1 s window in which the unit reported demand but the compressor had not started, which
`Dehumidifying` alone cannot show.

**The fan is not reported.** Measured: 60 s after demand cleared the fan stopped audibly and *no byte
changed*, including bytes 6 and 7. `Fan` is therefore **derived**: `demand OR (now < last demand clear
+ 60 s)`. Re-time the constant if the unit's run-on differs.

## Entities (23 in the current build)

Sensors: `Humidity`, `Temperature`, `Coil temperature`, `Remote humidity`, `Remote temperature`,
`Fed humidity` (the value being presented to the unit), `Drain mode` (`Pump` / `Gravity`), plus
diagnostics `Status byte`, `Byte 6 compressor`, `Byte 7 ready`, `Last remote command`.

Binary sensors: `Dehumidifying`, `Compressor`, `Pump`, `Fan`, `Fault` (see below), plus
diagnostic `Unit ready`.

Controls:

| Entity | Type | Frame | Verified |
|---|---|---|---|
| `Setpoint` | `number` 35–90, `optimistic: false` | `01 05 <v> <RH> <°C> 00 00 00` | on and off, 0.1 s, maximum 90 confirmed on the handset |
| `Power` | `switch` | `01 01 01` / `01 01 00` | both directions, audible click |
| `Continuous mode` | `switch` | `01 05 22` on / a valid setpoint off | `0x09` ↔ `0x22`, prior setpoint restored |
| `Remote sensor` | `switch` | `01 04 01` handset / `01 04 00` internal | resolved behaviourally |
| `Run drain pump` | `button` | `01 02 01` | ran 27.6 s, stopped by itself |
| `Remote emulation` | `switch` | (local mode, polls instead of the handset) | see below |

Three constraints matter more than the frame contents:

- **`optimistic: false` on every entity, and `restore_mode: DISABLED` on every switch.** Otherwise the
  node commands the appliance at boot, before it knows the machine's state, and entities misreport
  rejected commands.
- **Bytes 3–4 of a command frame are the handset's own sensor readings.** They must carry plausible
  current values rather than zeros; a zeroed frame is read as a 0 % remote sensor when the source is
  set to the handset.
- **Continuous is not a command, it is setpoint 34**, below the 35 floor. Exiting it means writing a
  *valid* setpoint back, so the last real setpoint must be remembered and 34 must never be written
  back as one.

**Sensor source is resolved by behaviour, not by comparing reported values:** the unit reports its own
RH in byte 0 whichever source is active. Placing the setpoint *between* the two readings settles it —
setpoint 54 with unit 59 % and handset 49 %: `0x40` set → satisfied (regulating from the handset),
`0x40` clear → dehumidifying (regulating from the unit's own sensor). This matches the manual, where
the handset display shows a different symbol in remote-sensor mode. The handset sits on 25 ft of
cable, so this is the mechanism for regulating on the far end of the crawlspace.

## Drain system: readable, panel-switched

The unit stores which drain system is in use and reports it as **byte 6 bit `0x10`**:

| byte 6 | Drain system | Panel `PUMP` LED |
|---|---|---|
| `0x10` | pump drain (integral pump lifts condensate) | on |
| `0x00` | gravity drain (condensate falls to the drain port) | off |
| `+0x04` | compressor running, added to either | — |

The setting survives a mains power cycle and is exposed as the **`Drain mode`** text sensor
(`Pump` / `Gravity`).

**It cannot be set from the bus.** The manual's "hold the Drain button for 3 seconds" is a
panel-only function: the handset has no equivalent (a 5 s hold emits one frame byte-for-byte
identical to a tap), and no frame in the command space changes it — `01 02 00/02/03/04` and
`01 03 00/01` all leave it untouched. Set it once on the panel and leave it; for a crawlspace
that is pump.

## GPP mode: a second setpoint the bus cannot see

Pressing **GPP** on the panel switches the unit to an **absolute-humidity** setpoint in grains per
pound (20–200) instead of the relative-humidity setpoint. These are two separate setpoints, and
only one of them is on the wire:

| | RH setpoint | GPP setpoint |
|---|---|---|
| Range | 35–90 (34 = continuous) | 20–200 gr/lb |
| Reported on CAN | byte 1 | **no** |
| Settable on CAN (`01 05`) | yes | **no** |
| Governs when | RH mode | GPP mode |

What follows from that, all measured:

- **In GPP mode the unit ignores byte 1.** It regulates on the GPP setpoint, which Home Assistant
  cannot see. Observed with setpoint 90 on the wire and 55 % RH on the sensor: the compressor ran
  continuously. Any automation reading `Setpoint` and `Humidity` would conclude "satisfied" while
  the machine dried flat out.
- **The bus command is RH-only.** `01 05 96` (150 — valid only on the GPP scale) is rejected in
  GPP mode, so the GPP setpoint can only be read and set on the panel.
- **A power cycle does not clear it.** After off/on the unit was still in GPP mode and still
  demanding 90 s later. Only a GPP press on the panel returns it to RH regulation.

The GPP setpoint on the tested unit was **50 gr/lb — about 49 % RH at 20 °C**, so one accidental
press quietly commits the machine to drying well below any sensible RH target, with no visible
symptom in Home Assistant.

### What `Fault` means

`Fault` is status byte 5 bit `0x80`, and it exists to catch exactly the situation above:

- **Set** — the unit is in an abnormal state: it is regulating outside the RH setpoint it reports.
  In practice that means GPP mode, and the machine may be running continuously while `Setpoint`
  and `Humidity` both look satisfied.
- **Clear** — normal operation; the RH setpoint is what governs.

It is named for the behaviour rather than a guessed cause, because the vendor documents nothing
about this bit. What is certain is the correlation: it set when GPP mode engaged and cleared when
the mode was exited, on every trial, and it also latched through a power-off.

Because GPP mode cannot be read, set or cleared over CAN, **an alert on `Fault` is the only
warning available** — treat it as required, not optional, for a unit you do not look at daily:

```yaml
alias: Dehumidifier - abnormal state
trigger:
  - platform: state
    entity_id: binary_sensor.dehumidifier_fault
    to: "on"
    for: "00:02:00"
action:
  - service: persistent_notification.create
    data:
      title: Dehumidifier in abnormal state
      message: >-
        Unit is regulating outside its RH setpoint (status bit 0x80). Most likely
        the panel is in GPP mode - press GPP once on the unit.
```

Pair it with a cause-agnostic runtime guard, which catches this and anything else that leaves the
compressor running unattended:

```yaml
alias: Dehumidifier - running too long
trigger:
  - platform: state
    entity_id: binary_sensor.dehumidifier_compressor
    to: "on"
    for: "01:00:00"
action:
  - service: persistent_notification.create
    data:
      title: Dehumidifier running 1 h non-stop
      message: Check humidity, setpoint and the panel.
```

## Command reliability

A single frame is **accepted ~38 % of the time**. The unit reads the bus during part of its own cycle
only, so a lone frame has to land in the correct slot. Measured over a 96-command grid plus a
100-command sweep (unit off 22.5 f/s vs running 22.7 f/s, so there is no idle-sleep effect):

| repeats @120 ms | miss |
|---|---|
| 1 | ~62 % |
| 2 | 40 % |
| 3 | 20 % |
| 4 | 15 % |
| 5 | 10 % |
| 6 | 5.7 % |

`(1−p)^n` with p ≈ 0.38 fits every point. A command that needs pressing twice is therefore the
expected result, not a fault — and a clean 0/20 at six repeats still implies ~6 % miss.

The firmware uses **verify-and-retry** rather than a larger blind burst: 6 identical frames at 120 ms
(spacing must exceed one bus cycle or the repeats collapse into one attempt), then a 1.2 s wait, then
a re-send only if the unit's *returned* state does not match. Normal case 0.66 s; two attempts ~0.3 %
miss, three ~0.02 %. Matching that with a fixed burst needs ~14 frames and 1.5 s on every command. One
script, `tx_burst`, writes to the bus; one script, `tx_apply`, owns the retry policy. Measured: 20/20
commands ended in the requested state, with the retry firing on 2 of 20.

Frames are **absolute, never toggles**: `01 01 01` = on, `01 01 00` = off. A toggle drifts out of sync
the first time a command is lost or the handset is used. The negative test passes as well: an
out-of-range setpoint (`01 05 C8 …`) leaves the unit's state untouched, so commands are validated.

## Remote emulation: regulate on a Home Assistant reading

The unit's own humidity sensor sits at its inlet. The handset carries a second sensor, and when the
sensor source is set to the handset, *that* is the reading the humidistat obeys. The node can take
the handset's place — sending the poll frames and putting a number of your choosing into them — so
the unit regulates on a humidity value that comes from Home Assistant instead of from the unit's own
inlet.

That value does **not** have to be an average. It is whatever numeric humidity entity you point the
node at: a single sensor placed where you actually want to control (the damp corner, the far end,
next to the wood you care about), an average across several, a minimum, or any expression you can
write as a template. Averaging is a common choice, not part of the mechanism.

This works only because the bus is strictly request/response: **all 426 status frames measured
arrived 0.1 ms after a poll**. The unit never transmits unprompted, so with no poller it is
completely silent — which is why removing the handset is a firmware job, not just unplugging a
cable.

Three layers, each replaceable on its own:

| Layer | Where | Role |
|---|---|---|
| **Source value** | Home Assistant | the humidity entity you point the node at — one sensor, an average, or a template. `sensor.crawlspace_humidity_average` by default |
| **Import** | ESP32 | `platform: homeassistant` reads those two entities, with a 120 s freshness window |
| **Poll emitter** | ESP32 → unit | `01 00 00 <RH> <°C> 00 00 00` every 60 ms (~17/s); bytes 3–4 *are* the "remote's" readings |

Measured with the handset unplugged: 16.2 frames/s returned, 97 % reply rate, 0 bus errors.

### Where the number comes from

Three shapes, all identical as far as the firmware is concerned — it only ever asks Home Assistant
for a number:

| Approach | Use when | How |
|---|---|---|
| **A single sensor** | one location is the one that matters — hold *that* spot at target | point the import at an existing entity; no template needed |
| **An average** | the space varies and you want a representative reading | a `min_max` helper ("Mean"), or the package below |
| **Anything else** | weighted values, offset-corrected sensors, a minimum, a clamped or rate-limited value | a template sensor; the node cannot tell the difference |

The firmware default is `sensor.crawlspace_humidity_average` plus `..._temperature_average`. To
regulate on a single sensor, or on any entity with a different name, change one line and reflash —
no other logic is involved:

```yaml
- platform: homeassistant
  id: ha_rh
  entity_id: sensor.your_entity_here   # any numeric humidity entity
  internal: true
```

### The two switches do different jobs

Both are needed, and they live in different places:

| | `Remote emulation` | `Remote sensor` |
|---|---|---|
| Lives on | the ESP32 node (a local mode) | the unit (a device setting; frame `01 04 01` / `01 04 00`) |
| Means | *"I am the handset"* — poll and carry the fed readings | *"regulate on the remote's reading, not your internal sensor"* |
| Evidence | frames returning ~16/s | status byte bit **`0x40`** set |
| Requires | handset **physically unplugged** | a remote to exist — emulation, or the real handset |

Neither alone does anything useful:

- **Emulation on, source off** — the unit hears your number every 60 ms and ignores it, regulating
  on its own sensor. It looks connected and does nothing.
- **Source on, no remote** — the unit is told to trust a sensor that is not transmitting. Do not
  leave it in that state.

### Configure (Home Assistant)

**If one sensor is enough, there is nothing to build.** Put its entity ID in the `entity_id:` line
above and reflash. For several fixed sensors, a `min_max` helper set to "Mean" is the point-and-click
equivalent — though its member list can only be edited in the UI.

**To change the members without touching YAML,** use the package:
[`ha/crawlspace-average.yaml`](ha/crawlspace-average.yaml). Membership is kept in an `input_text`
helper, so it is *data* — change it from a dashboard, a script, an automation or a service call, with
no ESP32 involvement:

```yaml
input_text:
  crawlspace_humidity_members:
    name: Crawlspace humidity members
    max: 255
    initial: "sensor.bay_a_humidity, sensor.bay_b_humidity, sensor.far_end_humidity"

template:
  - sensor:
      - name: "Crawlspace humidity average"      # -> sensor.crawlspace_humidity_average
        unique_id: crawlspace_humidity_average   # this is what the node imports
        unit_of_measurement: "%"
        device_class: humidity
        state_class: measurement
        state: >-
          {% set ns = namespace(total=0.0, n=0) %}
          {% for m in expand(states('input_text.crawlspace_humidity_members').split(',')
                             | map('trim') | reject('eq', '') | list) %}
            {% if m.state is is_number %}
              {% set ns.total = ns.total + (m.state | float) %}
              {% set ns.n = ns.n + 1 %}
            {% endif %}
          {% endfor %}
          {{ (ns.total / ns.n) | round(0) | int if ns.n > 0 else 'unavailable' }}
```

Change members at any time:

```yaml
service: input_text.set_value
target: {entity_id: input_text.crawlspace_humidity_members}
data: {value: "sensor.bay_a_humidity, sensor.new_sensor"}
```

**With the package, the resulting entity ID must be exactly `sensor.crawlspace_humidity_average`**
(and `..._temperature_average`). Home Assistant derives it from the name; if that name is already taken
it appends `_2`, the node never sees the value, and everything silently stays on the fallback. This
is the single most likely way to get the feature wrong.

The firmware side needs nothing beyond the two imports already in `common.yaml`:

```yaml
- platform: homeassistant
  id: ha_rh
  entity_id: sensor.crawlspace_humidity_average
  internal: true
```

### Activate

1. Create the average in Home Assistant and confirm the entity ID is exact and numeric.
2. **Unplug the handset** from the breakout.
3. Turn **`Remote emulation` on**. `Fed humidity` should now show your average instead of the unit's
   own reading.
4. Turn the **unit on** — the humidistat only acts when powered.
5. Turn **`Remote sensor` on** and confirm status byte bit `0x40` is set.
6. Confirm **`Fault` is clear** — GPP mode overrides the RH target entirely and would defeat all of
   the above.

Reversal is two steps: turn `Remote emulation` off, replug the handset.

### Verify

Not by comparing numbers. The unit keeps reporting **its own** humidity in byte 0 whichever source
is active, so `Humidity` and `Fed humidity` agreeing proves nothing. Put the **setpoint between the
two readings** instead:

| | average | unit's own sensor | setpoint | expected |
|---|---|---|---|---|
| regulating on the average | 50 % | 60 % | **55 %** | satisfied, compressor off |
| regulating on its internal sensor | 50 % | 60 % | **55 %** | demand, compressor running |

That is how the source was originally resolved (setpoint 54, unit 59 %, handset 49 % → `0x40` set
meant satisfied).

### Failure modes

- **Never run two pollers.** Emulation on requires the handset out; turn emulation off *before*
  replugging it. Two pollers on one bus produces flapping readings and command contention — at
  50 kbit/s the bus load is only ~17 %, so this is a confusion, not damage.
- **A dead feed degrades safely.** Fallback order: fresh HA value (<120 s, in range) → the unit's
  own reading → 50 % / 20 °C. An empty or invalid member list makes the template `unavailable`,
  which the firmware treats as stale, so an HA outage behaves like the internal sensor rather than
  feeding the unit a wrong number.
- **With emulation off and the handset out, the bus is silent.** Every entity freezes, and
  verify-and-retry cannot confirm commands. After a reboot the entities publish `nan`, which Home
  Assistant renders as *Unknown* — visually identical to a broken cable.

## Additional findings

- Setpoints **are** accepted while the unit is off. An earlier record claimed otherwise; that
  conclusion rested on a single frame sent before the 62 % single-frame miss rate was known. A
  negative result must be repeated enough times to clear the known failure rate before concluding that
  a device ignores a command in a given state.
- Auto-restart after mains loss works: the unit returned on and resumed dehumidifying by itself.
- 50 kbit/s first, then 125. Deriving the rate from an oscilloscope is more reliable than cycling them.
- The pump is **momentary** (~28 s, self-terminating), hence a button rather than a switch. The
  integral pump lifts 19.6 ft, so the drain route must be established before it is tested.
- **The panel is dead in standby.** Panel buttons do nothing until the unit is powered on, so a
  panel-function test run against a unit that is merely plugged in produces no beep, no display
  change and a flat payload — indistinguishable from "this function does not exist".
- **`E2` from `ON/OFF + GPP` is benign.** On this revision that combination is a leftover from a
  sibling model (where it toggled °C/°F) and displays `E2`; AlorAir support confirms it is caused
  by an incorrect button operation and does not indicate a malfunction. `DRAIN + GPP` does show
  coil temperature. Note the frame reports RH % and °C whatever the panel displays, so display
  toggles do not corrupt the entities.
- Renaming the ESPHome device does **not** rename existing Home Assistant entity IDs — they are
  sticky. Decide the name before adoption (`sensor.dehumidifier_*`), or budget a UI rename pass.
- Retain the packaging and the return window until the write path is proven. Read-only success does
  not prove control, and revisions differ across this family.
- The published field map and the printed humidity range do not transfer between sibling models: same
  family and possibly the same mainboard, different controller revision, shifted bytes. Establish the
  layout on the delivered unit.

**Status:** bench work complete. Read-only decode, all five handset commands, drain-mode and
GPP-mode reporting, the `Fault` detector, and remote-less polling with Home Assistant-averaged
humidity are verified. Drain mode and GPP mode are panel-only settings and deliberately not
presented as controllable entities.

## License

MIT — see [LICENSE](LICENSE). Covers everything here: the ESPHome configuration, the
tooling, the wiring diagram and this write-up.

The protocol findings themselves are facts about the appliance rather than authored work,
so they are simply documented for anyone to use — no attribution needed to act on them,
though a link back is always appreciated if the write-up saved you the reverse engineering.
