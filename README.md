# HD35P (35-pint non-Wi-Fi Sentinel) over CAN — full local ESPHome/HA write-up

**Rendered page:** https://drivenbyentropy.github.io/alorair-hd35p-esp32-ha/

Write-up of a working local ESPHome/Home Assistant integration for the AlorAir Sentinel HD35P (non-Wi-Fi) crawlspace dehumidifier over its RJ45 CAN remote port.

Originally prepared for the [Home Assistant community thread](https://community.home-assistant.io/t/automate-alorair-sentinel-hd55-dehumidifier/306084).

I got two-way local control of an **AlorAir Sentinel HD35P** (35-pint crawlspace unit, non-Wi-Fi,
wired remote jack) working with ESPHome + Home Assistant, no cloud. The HD55P/HD55S work in this
thread and EiNSTeiN's repo got me started, but the HD35P turned out to be a **different controller
revision**: 50 kbit/s, and the byte map is shifted relative to the published HD35P documents. This
is what actually works on the delivered unit, including the bits nobody documents.

**The exact unit this was done on** — read off the nameplate of the delivered machine, so the
revision below is unambiguous:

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

That 23 PPD at 65 °F is worth quoting whenever someone asks how these behave in a cold crawlspace:
it is a 34 % capacity loss at the temperature most of us actually see in February. It also explains
why runtime, not setpoint, is what climbs in winter.

## Hardware

| Part | Notes |
|---|---|
| AlorAir Sentinel HD35P, non-Wi-Fi | The unit with the RJ45 remote jack. Wi-Fi model is a dead end for local-only. |
| **Olimex ESP32-EVB-IND** | Chosen over the ECAN-E02. Ethernet, onboard CAN transceiver on screw terminals, **USB flashing with no soldering**. The ECAN-E02 needs wires soldered to six ~0.5 mm conformal-coated pads inside the case — that defeated a real attempt and is not worth it if you have the choice. |
| 5 V supply for the board | The Olimex takes **5 V** (micro-USB or the 5 V terminal). Do **not** feed it 12 V. |
| RJ45 breakout, screw terminals | Sold as a 2-pack. Plugs into the unit's remote jack; the remote and the ESP32 both stay on the bus. |
| The stock wired remote | Keep it while you characterise. It is the oracle: it proves the port works, gives you reference values to decode against, and can be the fallback control head. |
| CAT-5 patch cable (or the remote's own cable) | Only 3 conductors are used. |

## Wiring

`RJ45 pin 4 = CAN_L`, `pin 5 = CAN_H`, `pin 8 = GND`. **Pin 7 is +5 V out of the unit — leave it
disconnected and insulated.** It must not power the bridge and must never touch the 12 V side.

At the Olimex it lands on the `G H L` screw terminals: `G` = CAN_G/GND, `H` = CAN_H, `L` = CAN_L.

Two electrical facts that cost the most time:

**1. Termination.** Meter across CAN_H/CAN_L:
- unit alone = **120 Ω** (the unit terminates its end);
- unit + remote = **60 Ω** (the handset terminates too).

60 Ω is *healthy* for the assembled rig. The Olimex carries R15 = 120 Ω across CANH/CANL gated by
solder jumper `CAN_T1`, **which ships open** — leave it open for a mid-bus listener stub. A third
terminator would read ~40 Ω and that is the actual fault to look for.

**2. CANH/CAN_L swapped reads exactly like a dead bus.** A termination resistor is symmetric, so a
reversed pair still meters 60 Ω and still lets the unit and its own remote talk perfectly — it only
silences *your* node. Symptom: zero frames at every bit rate, no errors, healthy impedance.
Cheap diagnosis with the unit running, meter on DC volts, black probe on `G`:

- recessive is ~2.5 V, dominant pulls CAN_H up (~3.5 V) and CAN_L down (~1.5 V);
- so **H must average above L**. Measured `H ≈ 2.2 V`, `L ≈ 2.35–2.5 V` → reversed. Swapping the two
  wires in the H/L terminals produced 930 frames in the first 60 s.

## ESPHome

`board: esp32-evb`, `framework: esp-idf`, ESPHome 2026.10.1. Onboard CAN is **TX GPIO5 / RX GPIO35**.
Ethernet is LAN8720 (`mdc 23`, `mdio 18`, `clk GPIO0 CLK_EXT_IN`, `phy_addr 0`; add `power_pin: GPIO12`
only if the PHY refuses to link). Board was flashed over USB (CH340) with
`esphome run ecan-hd35p.yaml` — no serial pads, no soldering, and OTA from then on.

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
are logged at VERBOSE, so a DEBUG capture shows frame headers and **no bytes**, which looks exactly
like "the unit sends nothing". Raise **global** `level: VERBOSE` *and* `canbus: VERBOSE` to capture
(a component may not be more verbose than global), then drop back to DEBUG. Also: the default
`max_frames_per_loop: 50` cannot keep up with ~22 frames/s while logging — it silently drops frames
(78 warnings in one 173 s capture, and it lost two button presses). Set 200.

## Protocol

Everything is on standard ID **0x123**, DLC 8, ~22 frames/s. Two frame types share the ID and are
told apart by **byte 0**:

- `byte 0 == 0x01` → the **handset's** frame (poll or button). Bytes 3–4 are the *handset's own*
  sensor readings. Do not decode these as unit state.
- anything else → the **unit's status** frame.

### Status frame

| Byte | Meaning | Confidence |
|---|---|---|
| 0 | unit internal RH % | verified against display |
| 1 | setpoint % (35–90; 34 = continuous) | verified against display and our own writes |
| 2 | constant `0x32` (50) in every frame ever captured | unexplained, never varies |
| 3 | room temperature °C | verified against display |
| 4 | evaporator/coil temperature °C — 18–20 idle, 3–6 while running | good correlation |
| 5 | status bits, below | every bit exercised deliberately |
| 6 | `0x10` constant + `0x04` = **compressor running** | ~1,200-frame correlation |
| 7 | bit `0x20` = **startup/ready**, clear ~2.9 s after a cold start | mains power cycle |

Byte 5 bits: `0x01` demand · `0x02` satisfied/idle while powered · `0x08` continuous ·
`0x10` pump running · `0x20` compressor stop/protection condition · `0x40` sensor source = handset.

**Power is derived, not reported:** `on = (byte5 & 0x03) != 0`. Both off states (`0x00` settled,
`0x20` just after stopping) have neither bit; every on state (`0x01`, `0x21`, `0x22`) has one.

**`0x20` is not an instantaneous state.** It sets at power-off and clears ~23 s *after* power-on; it
also appears when the humidistat is satisfied with the unit still on. It looked like a fan bit and
looked like a cooldown timer and was neither. For "is the compressor actually running" use **byte 6
bit `0x04`** — it caught a 3.1 s window where the unit reported demand but the compressor had not
started, which `Dehumidifying` alone cannot show.

**The fan is not reported at all.** Measured: 60 s after demand cleared the fan audibly stopped and
*no byte changed*, including byte 6/7. So `Fan` is **derived**: `demand OR (now < last demand clear
+ 60 s)`. Re-time the constant if your unit's run-on differs.

## Entities (20 in the current build)

Sensors: `Humidity`, `Temperature`, `Coil temperature`, `Remote humidity`, `Remote temperature`,
`Fed humidity` (what we are telling the unit), plus diagnostics `Status byte`, `Byte 6 compressor`,
`Byte 7 ready`.

Binary sensors: `Dehumidifying`, `Compressor`, `Pump`, `Fan`, plus diagnostic `Unit ready`.

Controls:

| Entity | Type | Frame | Verified |
|---|---|---|---|
| `Setpoint` | `number` 35–90, `optimistic: false` | `01 05 <v> <RH> <°C> 00 00 00` | on and off, 0.1 s, max 90 confirmed on the handset |
| `Power` | `switch` | `01 01 01` / `01 01 00` | both ways, audible click |
| `Continuous mode` | `switch` | `01 05 22` on / a valid setpoint off | `0x09` ↔ `0x22`, prior setpoint restored |
| `Remote sensor` | `switch` | `01 04 01` handset / `01 04 00` internal | resolved behaviourally |
| `Run drain pump` | `button` | `01 02 01` | ran 27.6 s, stopped by itself |
| `Remote emulation` | `switch` | (local mode, polls instead of the handset) | see below |

Three rules in there that matter more than the frames:

- **`optimistic: false` everywhere, and every switch `restore_mode: DISABLED`.** Otherwise the node
  commands the appliance at boot, before it knows what state the machine is in, and entities lie
  about rejected commands.
- **Bytes 3–4 of a command frame are the remote's own sensor readings.** Fill them with plausible
  current values, not zeros — a zeroed frame can be read as a 0 % remote sensor if the source is set
  to the handset.
- **Continuous is not a command, it is setpoint 34** — below the 35 floor. Turning it off means
  writing a *valid* setpoint back, so remember the last real one and refuse to write 34 back.

**Sensor source is settled by behaviour, not by comparing values:** the unit keeps reporting its own
RH in byte 0 whichever source is active. Put the setpoint *between* the two readings — setpoint 54
with unit 59 % and handset 49 %: `0x40` set → satisfied (regulating from the handset), `0x40` clear →
dehumidifying (regulating from its own sensor). The handset sits on 25 ft of cable, so this is how
the unit can be made to regulate on the far end of the crawlspace.

## Command reliability — the part that makes it feel broken

A single frame is **accepted ~38 % of the time**. The unit only reads the bus during part of its own
cycle, so a lone frame has to land in the right slot by luck. Measured over a 96-command grid plus a
100-command sweep (unit-off 22.5 f/s vs running 22.7 f/s, so it is not an idle-sleep effect):

| repeats @120 ms | miss |
|---|---|
| 1 | ~62 % |
| 2 | 40 % |
| 3 | 20 % |
| 4 | 15 % |
| 5 | 10 % |
| 6 | 5.7 % |

`(1−p)^n` with p ≈ 0.38 fits every point. So "it works if I press it twice" is the normal symptom,
not a fault — and a clean 0/20 at six repeats still implies ~6 % miss.

Firmware does **verify-and-retry** rather than a bigger blind burst: 6 identical frames at 120 ms
(spacing must exceed one bus cycle or the repeats collapse into one attempt), wait 1.2 s, then re-send
only if the unit's *returned* state does not match. Normal case 0.66 s; two attempts ~0.3 % miss,
three ~0.02 %. Matching that with a fixed burst needs ~14 frames and 1.5 s on every command. One
script `tx_burst` touches the bus, one `tx_apply` owns the retry policy — measured 20/20 commands
ending in the requested state, with the retry firing on 2 of 20.

Frames are **absolute, never toggles**: `01 01 01` = on, `01 01 00` = off. A toggle frame drifts out
of sync the first time a command is lost or someone uses the handset. Negative test passed too: an
out-of-range setpoint (`01 05 C8 …`) left the unit's state untouched, so it does validate.

## If you want to remove the handset: the bus is request/response

This one surprised me. **All 426 status frames in the button capture arrived 0.1 ms after a poll**
from the handset (p90 0.2 ms). The unit does not talk on its own — remove the handset and it goes
completely silent, which freezes every sensor *and* breaks verify-and-retry (each command retries
three times and never confirms). Confirmed on the bench: handset unplugged, polling off → 0 frames
received, 0 transmitted.

So remote-less operation is a firmware job:

1. **Poll emitter** — `interval: 60ms` sends `01 00 00 <RH> <degC> 00 00 00` (~17/s, matching the
   handset's observed rate). Result: 16.2 frames/s back, 97 % reply rate, 0 bus errors.
2. **Feed it our own numbers** — bytes 3–4 of the poll *are* the remote's readings, and with the
   source set to remote they are what the humidistat regulates on. Two `platform: homeassistant`
   sensors import `sensor.crawlspace_humidity_average` / `..._temperature_average`; HA does the
   averaging, so the unit regulates on a crawlspace average instead of one sensor's local spot.
3. **Fallback chain** — fresh HA value (<120 s, in range) → the unit's own reported reading → 50 %/20 °C.
   An HA outage degrades to normal internal-sensor behaviour instead of nonsense.

Gating: it sits behind a `Remote emulation` switch, `restore_mode: ALWAYS_OFF`. **Never poll with the
handset plugged in** — two pollers on one bus fight and the unit may answer either one. Turn the
switch off *before* plugging the handset back. Commands carry the same fed values, so the unit sees
one consistent "remote" across polls and commands.

Proof it works: with the handset physically unplugged, 5/5 commands (power on, setpoint, source,
setpoint, power off) confirmed from the unit's own replies — `Power` is `optimistic: false` and is
published *only* from received status frames, so this is not an echo of our own traffic.

## Small things worth knowing

- Setpoints **are** accepted while the unit is off. I claimed otherwise early on and it was wrong —
  the evidence was one frame sent before I understood the 62 % single-frame miss rate. Repeat a
  negative result enough times to clear the known failure rate before writing "the device ignores X
  in state Y" into a record.
- Auto-restart after mains loss works: the unit came back on and resumed dehumidifying by itself.
- 50 kbit/s first, then 125. Deriving it from an oscilloscope is more reliable than cycling rates.
- Renaming the ESPHome device does **not** rename existing HA entity IDs — they are sticky. Decide
  the name before adoption (`sensor.dehumidifier_*`), or budget a UI rename pass.
- Keep the packaging and the return window until the write path is proven. Read-only success does
  not prove control, and revisions differ across this family.
- Don't trust the published field map for a sibling model. Same family, same mainboard, different
  controller revision, shifted bytes — establish the layout on the delivered unit.

**Status:** bench work complete. Read-only decode, all five handset commands, diagnostics, and
remote-less polling with HA-averaged humidity all verified. Remaining is the physical install
(Ethernet, crawlspace mounting, 5 V supply on the unit's circuit) and a two-week verification run.
