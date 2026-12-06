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

The 23 PPD at 65 °F rating matters in a cold crawlspace: a 34 % capacity loss at the temperature
typical of mid-winter. It also explains why runtime, rather than setpoint, is what rises in winter.

The published specification gives a humidistat range of 25–80 % in 5 % steps, while this unit's
setpoint value on the bus runs **35–90 in 1 % steps**, with 34 meaning continuous mode. Both the range
and the field map were taken from this machine, not from the manual.

## Hardware

| Part | Notes |
|---|---|
| AlorAir Sentinel HD35P, non-Wi-Fi | The unit with the RJ45 remote jack. The Wi-Fi variant is not usable for a local-only integration. |
| **Olimex ESP32-EVB-IND** | Used instead of the ECAN-E02. Ethernet, onboard CAN transceiver on screw terminals, **USB flashing with no soldering**. The ECAN-E02 requires wires soldered to six ~0.5 mm conformal-coated pads inside the case; that was attempted on this project and did not succeed, so the Olimex is the practical choice. |
| 5 V supply for the board | The Olimex takes **5 V** (micro-USB or the 5 V terminal). **Do not feed it 12 V.** |
| RJ45 male breakout with screw terminals (FdcZeyxior 2-pack, 20 cm lead) | Plugs into the unit's remote jack; the handset and the ESP32 then share the bus. The flexible lead matters: a rigid breakout board levers on the plastic socket. |
| The stock wired remote | Keep it during characterisation. It proves the port works, supplies reference values for decoding, and serves as a fallback control head. |
| CAT-5 patch cable | Only 3 conductors are used. |

## Wiring

`RJ45 pin 4 = CAN_L`, `pin 5 = CAN_H`, `pin 8 = GND`. **Pin 7 is +5 V out of the unit — leave it
disconnected and insulated.** It must not power the bridge and must never touch the 12 V side.

At the Olimex these land on the `G H L` screw terminals: `G` = CAN_G/GND, `H` = CAN_H, `L` = CAN_L.
Number the breakout terminals with a continuity meter against the plug contacts; the printed order,
the conductor colours and T568B are not reliable.

Two electrical details dominate troubleshooting:

**1. Termination.** Meter across CAN_H/CAN_L:
- unit alone = **120 Ω** (the unit terminates its end);
- unit + handset = **60 Ω** (the handset terminates too).

60 Ω is correct for the assembled rig. The Olimex carries R15 = 120 Ω across CANH/CANL gated by
solder jumper `CAN_T1`, **which ships open** — leave it open for a mid-bus listener stub. A third
terminator reads ~40 Ω, and that is the fault worth looking for.

**2. CANH/CAN_L swapped presents exactly like a dead bus.** A termination resistor is symmetric, so a
reversed pair still meters 60 Ω and the unit and its own handset still communicate — only the bridge
node is silenced. Symptom: zero frames at every bit rate, no errors, healthy impedance.
Diagnosis with the unit running, meter on DC volts, black probe on `G`:

- recessive is ~2.5 V; dominant pulls CAN_H up (~3.5 V) and CAN_L down (~1.5 V);
- therefore **H must average above L**. Measured `H ≈ 2.2 V`, `L ≈ 2.35–2.5 V` → reversed. Swapping
  the two wires in the H/L terminals produced 930 frames in the first 60 s.

## ESPHome

`board: esp32-evb`, `framework: esp-idf`, ESPHome 2026.10.1. Onboard CAN is **TX GPIO5 / RX GPIO35**.
Ethernet is LAN8720 (`mdc 23`, `mdio 18`, `clk GPIO0 CLK_EXT_IN`, `phy_addr 0`; add `power_pin: GPIO12`
only if the PHY refuses to link). Flashing is over USB (CH340) with `esphome run ecan-hd35p.yaml` —
no serial pads, no soldering, and OTA afterwards.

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

Two logging traps: `can_id:` is the **send** id, it does not filter reception; and the payload bytes
are logged at VERBOSE, so a DEBUG capture shows frame headers and **no bytes**, which reads as "the
unit sends nothing". Raise **global** `level: VERBOSE` *and* `canbus: VERBOSE` to capture (a component
may not be more verbose than global), then drop back to DEBUG. The default `max_frames_per_loop: 50`
also cannot keep up with ~22 frames/s while logging and drops frames silently — 78 warnings in one
173 s capture, with two button presses lost. Set 200.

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
| 6 | `0x10` constant + `0x04` = **compressor running** | ~1,200-frame correlation |
| 7 | bit `0x20` = **startup/ready**, clear ~2.9 s after a cold start | mains power cycle |

Byte 5 bits: `0x01` demand · `0x02` satisfied/idle while powered · `0x08` continuous ·
`0x10` pump running · `0x20` compressor stop/protection condition · `0x40` sensor source = handset.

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

## Entities (20 in the current build)

Sensors: `Humidity`, `Temperature`, `Coil temperature`, `Remote humidity`, `Remote temperature`,
`Fed humidity` (the value being presented to the unit), plus diagnostics `Status byte`,
`Byte 6 compressor`, `Byte 7 ready`.

Binary sensors: `Dehumidifying`, `Compressor`, `Pump`, `Fan`, plus diagnostic `Unit ready`.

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

## Removing the handset: the bus is request/response

**All 426 status frames in the button capture arrived 0.1 ms after a poll** from the handset (p90
0.2 ms). The unit does not transmit spontaneously: with the handset removed it is completely silent,
which freezes every sensor *and* breaks verify-and-retry, because each command retries three times and
never confirms. Measured on the bench: handset unplugged, polling off → 0 frames received, 0
transmitted.

Remote-less operation is therefore a firmware change:

1. **Poll emitter** — `interval: 60ms` sends `01 00 00 <RH> <degC> 00 00 00` (~17/s, matching the
   handset's observed rate). Result: 16.2 frames/s returned, 97 % reply rate, 0 bus errors.
2. **Supplied values** — bytes 3–4 of the poll *are* the remote's readings, and with the source set to
   remote they are what the humidistat regulates on. Two `platform: homeassistant` sensors import
   `sensor.crawlspace_humidity_average` / `..._temperature_average`, so Home Assistant performs the
   averaging and the unit regulates on a crawlspace average instead of one sensor's local reading.
3. **Fallback chain** — fresh HA value (<120 s, in range) → the unit's own reported reading → 50 %/20 °C.
   An HA outage degrades to normal internal-sensor behaviour rather than to invalid data.

Gating: the poller sits behind a `Remote emulation` switch with `restore_mode: ALWAYS_OFF`. The
handset must not be connected while polling — two pollers on one bus contend, and the unit may answer
either. The switch is turned off *before* the handset is reconnected. Command frames carry the same
supplied values, so the unit sees one consistent "remote" across polls and commands.

Verification: with the handset physically unplugged, 5/5 commands (power on, setpoint, source,
setpoint, power off) were confirmed from the unit's own replies. `Power` is `optimistic: false` and is
published *only* from received status frames, so the traffic is not an echo of the transmitted polls.

## Additional findings

- Setpoints **are** accepted while the unit is off. An earlier record claimed otherwise; that
  conclusion rested on a single frame sent before the 62 % single-frame miss rate was known. A
  negative result must be repeated enough times to clear the known failure rate before concluding that
  a device ignores a command in a given state.
- Auto-restart after mains loss works: the unit returned on and resumed dehumidifying by itself.
- 50 kbit/s first, then 125. Deriving the rate from an oscilloscope is more reliable than cycling them.
- The pump is **momentary** (~28 s, self-terminating), hence a button rather than a switch. The
  integral pump lifts 19.6 ft, so the drain route must be established before it is tested.
- Renaming the ESPHome device does **not** rename existing Home Assistant entity IDs — they are
  sticky. Decide the name before adoption (`sensor.dehumidifier_*`), or budget a UI rename pass.
- Retain the packaging and the return window until the write path is proven. Read-only success does
  not prove control, and revisions differ across this family.
- The published field map and the printed humidity range do not transfer between sibling models: same
  family and possibly the same mainboard, different controller revision, shifted bytes. Establish the
  layout on the delivered unit.

**Status:** bench work complete. Read-only decode, all five handset commands, diagnostics, and
remote-less polling with Home Assistant-averaged humidity are verified.
