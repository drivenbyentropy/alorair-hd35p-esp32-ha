# AlorAir Sentinel HD35P: ESPHome + Home Assistant

**Rendered page:** https://drivenbyentropy.github.io/alorair-hd35p-esp32-ha/

Control the **non-Wi-Fi AlorAir Sentinel HD35P dehumidifier locally** from Home Assistant using an ESP32 connected to the unit's RJ45 remote port.

- No cloud service is required.
- Home Assistant can monitor the dehumidifier and send commands.
- You can use the unit's wired remote, or replace it with a humidity reading from Home Assistant.
- The project includes wiring details, ESPHome configuration, protocol notes, and troubleshooting guidance.

The HD55P/HD55S work in the [Home Assistant community thread](https://community.home-assistant.io/t/automate-alorair-sentinel-hd55-dehumidifier/306084)
and [EiNSTeiN's esphome-alorair-sentinel-hd55p repository](https://github.com/EiNSTeiN-/esphome-alorair-sentinel-hd55p)
provided the starting point. This machine is a **different controller revision** — 50 kbit/s, with a
byte map shifted from the published HD35P documents — so what follows describes the revision tested
here.

> **Important:** These findings were verified on one Sentinel HD35P manufactured on 2025-12-10. Other HD35P production revisions, and other models in the Sentinel family, may use a different CAN protocol. Check your unit before relying on this configuration.

## 1. What you need

### Required hardware

| Item | Purpose |
|---|---|
| AlorAir Sentinel HD35P, non-Wi-Fi version | The dehumidifier. It must have the wired RJ45 remote port. |
| Olimex ESP32-EVB-IND | ESP32 board with Ethernet and an onboard CAN transceiver. |
| 5 V power supply | Powers the Olimex board. Use micro-USB or its 5 V terminal. |
| RJ45 male breakout with screw terminals | Connects the dehumidifier's remote port to the ESP32. A short flexible lead is preferable. |
| Ethernet cable (optional) | For the Ethernet version of the ESPHome firmware. |

The Wi-Fi version of the dehumidifier is not suitable for this local wired integration.

The stock wired remote is optional. You do not need it for normal Home Assistant control. It was used during protocol testing and can be useful as a fallback control.

### Why this ESP32 board?

The Olimex ESP32-EVB-IND was chosen because it has an onboard CAN transceiver and Ethernet. It can be flashed over USB without soldering.

The ECAN-E02 is another possible board, but this project would require soldering wires to six small, coated pads inside its case.

## 2. Wiring the ESP32 to the dehumidifier

The dehumidifier's RJ45 remote port carries CAN data. It is **not an Ethernet connection**.

### RJ45 pinout

| RJ45 pin | Signal | Connect to Olimex |
|---:|---|---|
| 4 | CAN_L | `L` |
| 5 | CAN_H | `H` |
| 8 | Ground | `G` |
| 7 | +5 V output from dehumidifier | **Leave disconnected and insulate** |

The Olimex screw terminals are labelled:

- `G` = CAN ground
- `H` = CAN high
- `L` = CAN low

**Do not use pin 7 to power the ESP32.** Leave it disconnected and insulated. Never connect it to the 12 V side.

Use a continuity meter to identify the breakout's terminals by checking them against the RJ45 plug contacts. Do not rely on the breakout's printed order, wire colours, or T568B colour convention.

### Wiring diagram

![Wiring: HD35P RJ45 jack → breakout → Olimex CAN terminals](wiring.svg?v=7d0a960bcb)

### Check the CAN wiring before troubleshooting software

Two checks are especially useful.

**A. Check termination resistance**

With power disconnected, measure resistance between CAN_H and CAN_L:

| Setup | Expected resistance |
|---|---:|
| Dehumidifier only | 120 Ω |
| Dehumidifier + wired handset | 60 Ω |

The dehumidifier and handset each provide a 120 Ω termination. Together they measure about 60 Ω.

The Olimex board has another 120 Ω resistor (`R15`) controlled by the `CAN_T1` solder jumper. It ships open. **Leave it open** for this connection, which is a listener attached in the middle of the bus.

A reading near 40 Ω usually means that a third 120 Ω terminator has been added by mistake.

**B. Check CAN_H and CAN_L polarity**

Reversing CAN_H and CAN_L can produce a confusing failure: the dehumidifier and its handset may continue to communicate, and the resistance can still measure 60 Ω, but the ESP32 receives no frames.

With the unit running, measure each signal against ground (`G`):

- When the bus is idle, both lines are around 2.5 V.
- During communication, CAN_H moves towards 3.5 V.
- During communication, CAN_L moves towards 1.5 V.
- The terminal marked `H` should read higher on average than the terminal marked `L`.

If the ESP32 receives no frames despite a correct resistance reading, check the H/L polarity.

## 3. Choose Wi-Fi or Ethernet

The project provides two ESPHome configurations. Both use the same CAN protocol and Home Assistant entities; only the network connection differs.

| Configuration | ESPHome node name | Use it when |
|---|---|---|
| `esphome/dehumidifier-hd35p-wifi.yaml` | `hd35p-can-wifi` | You need Wi-Fi or cannot run an Ethernet cable. |
| `esphome/dehumidifier-hd35p-ethernet.yaml` | `hd35p-can-eth` | You can connect Ethernet and prefer the more reliable connection. |

The first firmware installation must be done over USB. After that, updates can be installed wirelessly over the network.

## 4. Install the firmware

### Step 1 — Get the project files

```bash
git clone https://github.com/drivenbyentropy/alorair-hd35p-esp32-ha
cd alorair-hd35p-esp32-ha
cp esphome/secrets.example.yaml esphome/secrets.yaml
```

### Step 2 — Configure your secrets

Open `esphome/secrets.yaml`.

Create an ESPHome API encryption key:

```bash
openssl rand -base64 32
```

Paste the generated key into the configuration. ESPHome does not accept an all-zero key.

For the Wi-Fi build, enter the name (SSID) and password of the **2.4 GHz Wi-Fi network** that the ESP32 should join. The ESP32 does not support 5 GHz Wi-Fi.

Open `esphome/secrets.yaml` and replace the example values under the Wi-Fi settings:

```yaml
wifi_ssid: "Your_2.4GHz_WiFi_Name"
wifi_password: "Your_WiFi_Password"
api_encryption_key: "PASTE_THE_KEY_GENERATED_ABOVE"
```

Use your actual Wi-Fi name and password, keeping the quotation marks. The name is case-sensitive. If your router uses one name for both 2.4 GHz and 5 GHz, that is normally fine as long as 2.4 GHz is enabled; the ESP32 will connect using 2.4 GHz. If your router has separate network names, enter the 2.4 GHz one.

For the Ethernet build, Wi-Fi credentials are not used, so you only need to set `api_encryption_key`.

Keep `secrets.yaml` private. It is excluded from the repository so that keys and network details are not committed.

### Step 3 — Install ESPHome

Use ESPHome **2026.10 or newer**.

You can install it in a Python virtual environment:

```bash
pip install esphome
```

Or use the ESPHome add-on in Home Assistant.

### Step 4 — Connect the ESP32 over USB

Connect the Olimex board to your computer using USB.

For this first flash:

- Power the Olimex board from USB.
- Do not connect the dehumidifier's CAN wiring yet.
- You do not need to press BOOT or RESET.
- You do not need to solder anything.

The Olimex board has a CH340 USB-to-serial adapter with automatic reset.

Find the serial port:

| Operating system | Typical port |
|---|---|
| Linux | `/dev/ttyUSB0` (check `dmesg` after connecting the board) |
| macOS | `/dev/cu.usbserial-*` |
| Windows | `COMx` in Device Manager |

On Linux, if you get a permission error, add your user to the `dialout` group:

```bash
sudo usermod -aG dialout "$USER"
```

Log out and back in for the group change to take effect.

### Step 5 — Flash the Wi-Fi or Ethernet build

Choose **one** command.

For Wi-Fi:

```bash
esphome run esphome/dehumidifier-hd35p-wifi.yaml --device /dev/ttyUSB0
```

For Ethernet:

```bash
esphome run esphome/dehumidifier-hd35p-ethernet.yaml --device /dev/ttyUSB0
```

Replace `/dev/ttyUSB0` with the serial port for your computer.

ESPHome will compile the firmware, upload it over USB, and show the device log.

A successful first boot should show that the network connects and the ESPHome API starts. The CAN bus will remain quiet because the dehumidifier is not connected yet. That is expected.

For the Ethernet build, connect the network cable after the first boot.

### Step 6 — Connect the CAN wiring

After the firmware has been installed, connect the RJ45 breakout to the dehumidifier and wire CAN_H, CAN_L, and ground to the Olimex board as described above.

Check the wiring and termination before enabling control.

### Step 7 — Add the device to Home Assistant

The ESPHome device should be discovered automatically.

If it is not discovered:

1. Open **Settings → Devices & Services**.
2. Select **Add Integration**.
3. Search for **ESPHome**.
4. Enter the ESPHome node name or its IP address.
5. Enter the API encryption key from `esphome/secrets.yaml`.

The same process applies to both Wi-Fi and Ethernet.

> **Entity naming tip:** Choose the device name before adding it to Home Assistant. Renaming the ESPHome device later does not automatically rename existing Home Assistant entity IDs. Those IDs remain unchanged unless you rename them separately in Home Assistant.

## 5. Update the firmware over the network

After the first USB flash, you can update the ESP32 over the network. You do not need to reconnect USB.

For Wi-Fi:

```bash
esphome run esphome/dehumidifier-hd35p-wifi.yaml
esphome upload esphome/dehumidifier-hd35p-wifi.yaml --device <host-or-address>
```

For Ethernet:

```bash
esphome run esphome/dehumidifier-hd35p-ethernet.yaml
esphome upload esphome/dehumidifier-hd35p-ethernet.yaml --device <host-or-address>
```

You can also use the ESPHome dashboard: select the device, then **Install → Wirelessly**.

OTA updates use the ESPHome node name (`esphome.name`), not the friendly name shown in the interface. Keep the node name stable if you use a DHCP reservation.

After an update that adds new entities, reload the ESPHome integration in Home Assistant if the new entities do not appear.

### Switching from Wi-Fi to Ethernet (or the other way around)

Flash the other YAML file, either over USB or while the existing build is still reachable over OTA.

Keep in mind:

- The node name changes between `hd35p-can-wifi` and `hd35p-can-eth`.
- The Wi-Fi and Ethernet interfaces have different MAC addresses. Create or update the DHCP reservation for the new interface.
- If you switch builds and the old node is no longer reachable, use USB to install the new one.

The Ethernet interface uses a LAN8720 PHY:

- MDC: GPIO23
- MDIO: GPIO18
- Clock: GPIO0 (`CLK_EXT_IN`)
- PHY address: `0`

Only uncomment `power_pin: GPIO12` if the Ethernet PHY does not establish a link.

Do not enable Wi-Fi and Ethernet together in one build unless you also configure ESPHome's `network:` priority list. ESP32 requires a priority list when both interfaces are enabled.

## 6. What appears in Home Assistant?

The current build provides **26 entities**.

### Sensors

- `Device Humidity` — humidity measured by the dehumidifier's own sensor.
- `Device Temperature` — temperature measured by the dehumidifier's own sensor.
- `Coil Temperature` — evaporator/coil temperature.
- `Handset Humidity` and `Handset Temperature` — the wired handset's own readings. They show `Unknown` when no handset is connected, because nothing is measuring them.
- `Home Assistant Humidity` — the value the ESP32 will send to the unit when `Humidity Reference` is set to `Home Assistant`.
- `Drain Mode` — `Pump` or `Gravity`.
- Diagnostics: `Status Byte`, `Byte 6 Compressor`, `Byte 7 Ready`, `Last Remote Command`, and three ages: `Home Assistant Humidity Age`, `Home Assistant Temperature Age` and `Heartbeat Age`.

The three ages are the diagnostic that matters when the feed misbehaves. The humidity and temperature ages will climb into the hours whenever the average is steady, which is normal — Home Assistant only sends a value when it changes. `Heartbeat Age` is the one to watch: above 180 seconds and the firmware has stopped trusting Home Assistant and fallen back to the unit's own reading.

### Binary sensors

- `Dehumidifying` — the humidistat is calling for dehumidification (status bit `0x01`).
- `Compressor` — the compressor is actually running (byte 6 bit `0x04`). Demand alone does not prove it started, and the protection delay can hold it off.
- `Pump` — the drain pump is running, either from the button or from the unit's own schedule.
- `Fan` — derived, not measured. There is no fan bit on this revision, so it reports demand plus a measured 60 s run-on after demand clears.
- `Fault` — the unit is regulating abnormally, typically in GPP mode. It is the only warning that it is chasing a target the bus cannot see.
- `Unit Ready` — the unit is answering polls. False means no status frames are arriving, which usually means nothing is polling (diagnostic).

### Controls

| Entity | Home Assistant type | What it does |
|---|---|---|
| `Setpoint` | Number | Sets the relative-humidity target from 35% to 90%. |
| `Power` | Switch | Turns the dehumidifier on or off. |
| `Continuous Mode` | Switch | Enables or disables continuous operation. |
| `Humidity Reference` | Select | Chooses which humidity the humidistat regulates on: `Device` (its own sensor) or `Home Assistant` (the value the ESP32 sends). |
| `Run Drain Pump` | Button | Runs the drain pump for a short, self-limited cycle. |
| `Handset Emulation` | Switch | Makes the ESP32 poll the unit and send readings in place of the wired handset. On by default; switch it off before reconnecting a handset. |

## 7. Important operating details

### The setpoint range is different from the manual

The manual lists a humidistat range of 25–80% in 5% steps.

On the tested unit, the CAN interface accepts 35–90% in 1% steps. A value of `34` means continuous mode.

These values were measured on the tested machine; do not assume every production revision behaves the same way.

### Drain mode can only be changed on the appliance

The unit reports whether it is configured for pump or gravity drainage:

| CAN status | Meaning | Front-panel PUMP light |
|---|---|---|
| Byte 6 bit `0x10` set | Pump drainage | On |
| Byte 6 bit `0x10` clear | Gravity drainage | Off |

The setting survives a power cycle.

However, the CAN interface cannot change this setting. You must use the dehumidifier's front panel. The manual says to hold the Drain button for three seconds. Set the mode on the appliance itself; for a crawlspace installation using the built-in pump, select pump mode.

### Beware of GPP mode

**GPP mode is an important limitation of this integration.**

Pressing GPP on the appliance switches it from relative humidity (RH) control to an absolute-humidity target measured in grains per pound (gr/lb).

The two modes use separate setpoints:

| | RH mode | GPP mode |
|---|---|---|
| Setpoint range on tested unit | 35–90% (34 = continuous) | 20–200 gr/lb |
| Visible over CAN | Yes | No |
| Adjustable over CAN | Yes | No |
| Setpoint used by the appliance | RH target | GPP target |

When GPP mode is active, the unit ignores the RH setpoint sent over CAN. Home Assistant cannot read or change the GPP target.

This can be misleading: Home Assistant may show that the RH target has been reached while the compressor continues running because the appliance is actually following its hidden GPP target.

A power cycle does **not** exit GPP mode. Press GPP on the appliance's front panel to return to RH mode.

### Use the `Fault` sensor and create an alert

The `Fault` binary sensor monitors status byte 5, bit `0x80`.

On the tested unit:

- `Fault` on means the appliance is regulating outside the RH setpoint it reports. This was observed when GPP mode was active.
- `Fault` off means normal RH regulation was observed.

The exact meaning of this undocumented status bit is not confirmed by the manufacturer. Its repeated correlation with GPP mode makes it a useful warning, but do not treat it as a complete diagnostic system.

Create a Home Assistant alert so you know if the unit enters this state:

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
        The unit may be regulating outside its RH setpoint.
        Check whether GPP mode is active and, if so, press GPP
        once on the dehumidifier.
```

Also consider an alert if the compressor runs continuously for too long:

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
      message: Check humidity, setpoint and the front panel.
```

The second alert is a general runtime safeguard. Adjust the one-hour threshold to suit your installation.

## 8. Using Home Assistant humidity sensors instead of the wired remote

You can make the ESP32 act as the wired remote. This lets the dehumidifier regulate based on a humidity sensor in Home Assistant rather than its own inlet sensor.

For example, you could use:

- One sensor at the dampest point in the crawlspace.
- An average of several crawlspace sensors.
- A template sensor that applies offsets, weighting, minimum values, or other logic.

The ESP32 only needs a numeric humidity value from Home Assistant. It does not care how that value was calculated.

### How it works

There are three parts:

| Part | Where | What it does |
|---|---|---|
| Humidity source | Home Assistant | Provides the humidity value to use. |
| Sensor import | ESP32 | Reads the selected Home Assistant sensor. |
| Handset emulation | ESP32 → dehumidifier | Sends the humidity and temperature values as if they came from the wired handset. |

The default configuration expects these Home Assistant entities:

- `sensor.crawlspace_humidity_average`
- `sensor.crawlspace_temperature_average`

The ESP32 imports the average, the temperature and a heartbeat entity. It sends remote poll frames approximately every 60 ms.

The dehumidifier responds to the remote's poll. It does not transmit status frames on its own, which is why the ESP32 must generate the polls.

In the captures, all 426 status frames arrived about 0.1 ms after a poll. With the ESP32 polling every
60 ms, the unit answered 16.2 frames per second — a 97% reply rate, with no bus errors.

### Option A — Use one existing humidity sensor

If you want to use one sensor, you do not need to create an average.

In `esphome/common.yaml`, find the Home Assistant humidity import and change its `entity_id`:

```yaml
- platform: homeassistant
  id: ha_rh
  entity_id: sensor.your_humidity_sensor
  internal: true
```

Replace `sensor.your_humidity_sensor` with the entity ID of your numeric humidity sensor, then reflash the ESP32.

### Option B — Average several sensors

For a simple average, you can create a Home Assistant `min_max` helper and select the **Mean** option.

For more flexible sensor membership, use the package included in this repository:

[`ha/crawlspace-average.yaml`](ha/crawlspace-average.yaml)

This package stores the list of humidity sensors in an `input_text` helper. You can change the list from a dashboard, script, automation, or service call without reflashing the ESP32.

The example configuration is:

```yaml
input_text:
  crawlspace_humidity_members:
    name: Crawlspace humidity members
    max: 255
    initial: "sensor.bay_a_humidity, sensor.bay_b_humidity, sensor.far_end_humidity"

template:
  - sensor:
      - name: "Crawlspace humidity average"
        unique_id: crawlspace_humidity_average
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

To change the sensor list, call:

```yaml
service: input_text.set_value
target:
  entity_id: input_text.crawlspace_humidity_members
data:
  value: "sensor.bay_a_humidity, sensor.new_sensor"
```

**Important: the entity IDs must match exactly.**

The ESP32 expects three entities, with exactly these IDs:

- `sensor.crawlspace_humidity_average` — the humidity to regulate on.
- `sensor.crawlspace_temperature_average` — Celsius, and deliberately without a unit; see below.
- `sensor.crawlspace_heartbeat` — must change value at least once a minute.

The heartbeat exists because Home Assistant only sends a value when it changes, so the average can
sit still for hours. It needs no meaning, only movement: minutes since the epoch is the usual
choice. It costs one small state change per minute, and until it exists the firmware accepts the
readings without checking whether Home Assistant is alive.

```yaml
template:
  - sensor:
      - name: "Crawlspace heartbeat"
        unique_id: crawlspace_heartbeat
        icon: mdi:heart-pulse
        state: "{{ (as_timestamp(now()) // 60) | int }}"
```

The name is what produces the entity ID, so it has to end up as `sensor.crawlspace_heartbeat`.
Leave the unit and the device class off: it is a counter of minutes, not a measurement, and a unit
invites Home Assistant to convert it. The value only has to keep moving.

**The temperature sensor must be unitless.** If it declares `°C` while Home Assistant's system unit
is °F, Home Assistant stores the state in Fahrenheit, and the firmware — which expects Celsius —
transmits 70 as 70 °C. The remote temperature then reads 158 °F, which looks like a protocol fault
and is a unit mismatch. Leave the unit off that sensor and have it output Celsius.

Home Assistant creates entity IDs from the sensor names. If an ID is already in use, Home Assistant may add `_2` to the new entity. The ESP32 will not automatically find that renamed entity. Check the actual entity IDs in Home Assistant before enabling remote emulation.

The firmware imports should point to the expected IDs:

```yaml
- platform: homeassistant
  id: ha_rh
  entity_id: sensor.crawlspace_humidity_average
  internal: true
```

### Handset Emulation and Humidity Reference — both have to be right

These are two separate decisions about one question: whose humidity does the unit believe?

| | `Handset Emulation` | `Humidity Reference` |
|---|---|---|
| Where it acts | ESP32 | Dehumidifier |
| The question it answers | Is anything polling the unit? | Which humidity does the humidistat obey? |
| Options | on / off | `Device` / `Home Assistant` |
| How to verify | Poll frames are being sent and `Home Assistant Humidity` updates. | Status Byte bit `0x40` is set. |

Neither is enough on its own:

- **Emulation on, reference `Device`:** the ESP32 sends readings and the dehumidifier ignores them, regulating on its own sensor.
- **Emulation off, reference `Home Assistant`:** the dehumidifier expects readings that nobody is sending. Do not leave the unit in this state.

### Activate Home Assistant humidity control

Follow these steps in order:

1. Create your Home Assistant humidity source and the heartbeat entity. Confirm that both have the exact expected entity IDs, that the humidity reports a valid number, and that the heartbeat changes once a minute.
2. Unplug the physical wired handset from the RJ45 breakout. Do not run the handset and ESP32 poller together.
3. Check that `Handset Emulation` is on. It is on by default, so this is a check rather than an action unless you turned it off earlier.
4. Check that `Home Assistant Humidity` shows the value from Home Assistant.
5. Turn on the dehumidifier.
6. Set `Humidity Reference` to `Home Assistant`.
7. Confirm that `Status Byte` bit `0x40` is set.
8. Confirm that `Fault` is off. GPP mode overrides the RH target and would defeat this setup.

To return to the physical handset: turn off `Handset Emulation` first, then reconnect the handset.

### Verify which humidity sensor the dehumidifier is using

Do not verify this by comparing `Device Humidity` with `Home Assistant Humidity`.

`Device Humidity` always reports the dehumidifier's own sensor, even when the humidistat is following the sent value. Matching values do not prove which one is in control.

Instead, temporarily set the target between the two readings.

Example:

| Reading | Value |
|---|---:|
| Home Assistant humidity source | 50% |
| Dehumidifier internal humidity | 60% |
| Setpoint | 55% |

Expected result:

- If the dehumidifier uses the Home Assistant reading (50%), the target of 55% has been reached, so it should be satisfied and the compressor should be off.
- If it uses its internal reading (60%), humidity is above the 55% target, so it should demand dehumidification and run the compressor.

This test confirms which sensor is controlling the humidistat.

### What happens if Home Assistant becomes unavailable?

The firmware uses this fallback order:

1. The Home Assistant humidity value, while the link is alive.
2. The dehumidifier's own humidity reading.
3. A default value of 50% RH and 20 °C.

"While the link is alive" is judged on a heartbeat, not on the age of the number. Home Assistant only pushes a state change when a value actually changes, so a crawlspace average that holds at 45.4% for hours is normal, not stale. An earlier build treated anything older than two minutes as stale and quietly swapped in the unit's own reading, which made the whole feature look broken in exactly the weather where it matters. The heartbeat entity changes once a minute; the firmware tolerates three missed minutes before it falls back. Until the heartbeat exists, the value alone is accepted, so a fresh install works before it is added.

An empty or invalid average sensor list makes the Home Assistant sensor unavailable. The firmware treats that value as stale and falls back rather than sending an invalid reading.

### Avoid running two remote pollers

Never run the physical handset and `Handset Emulation` at the same time.

When `Handset Emulation` is on, the handset must be unplugged. Two pollers can cause conflicting readings and command contention.

`Handset Emulation` starts switched on, because most builds replace the handset and without a poller the unit never transmits at all. It uses `RESTORE_DEFAULT_ON`: a fresh flash comes up polling, and if you deliberately switch it off — which you must do before reconnecting a handset — that off state survives a reboot and a reflash of the same config. Only a full erase, or a first boot with no stored state, returns it to on.

If emulation is off and the handset is unplugged, the CAN bus becomes silent. Home Assistant sensor values will stop updating, and commands cannot be confirmed. After a reboot, entities may show `Unknown` because no status frames are arriving. This can look like a wiring fault.

Since emulation restores on at boot, that state is now something you create deliberately rather than something you inherit. If every entity reads `Unknown` at once, check the `Handset Emulation` switch before suspecting the cable.

## 9. CAN protocol details (for advanced users)

This section is mainly for people modifying the ESPHome configuration or debugging the CAN bus.

The unit uses:

- CAN ID: `0x123`
- Data length: 8 bytes
- Bit rate: 50 kbit/s
- Approximately 22 frames per second

The tested HD35P uses **50 kbit/s**. A 125 kbit/s setting did not receive frames on this unit.

### ESPHome CAN configuration

The Olimex onboard CAN connection uses TX GPIO5 and RX GPIO35.

```yaml
canbus:
  - platform: esp32_can
    id: can0
    tx_pin: GPIO5
    rx_pin: GPIO35
    can_id: 0x123
    bit_rate: 50kbps
    max_frames_per_loop: 200
    mode: LISTENONLY
```

Use `LISTENONLY` while observing traffic. Change to `NORMAL` only after you are ready to send and have verified the commands.

The `max_frames_per_loop: 200` setting is needed to keep up with the bus traffic.

The original captures were made with the handset connected. Payload bytes appear in ESPHome logs at `VERBOSE` level; `DEBUG` shows only frame headers.

### Identify the two types of frames

Both frame types use CAN ID `0x123`. Byte 0 identifies the sender:

- `byte 0 == 0x01`: a handset frame (poll or button press). Bytes 3 and 4 contain the handset's own sensor readings, not the dehumidifier's readings.
- Any other value: a dehumidifier status frame.

### Dehumidifier status frame

| Byte | Meaning |
|---:|---|
| 0 | Internal relative humidity (%) |
| 1 | RH setpoint (35–90; 34 means continuous mode) |
| 2 | Constant `0x32` (50) in all captured frames; purpose unknown |
| 3 | Room temperature (°C) |
| 4 | Coil temperature (°C) |
| 5 | Operating status flags (see below) |
| 6 | Drain mode and compressor status |
| 7 | Startup/ready status |

Byte 5 contains these flags:

| Bit | Meaning |
|---|---|
| `0x01` | Dehumidification demand |
| `0x02` | Humidity target satisfied / idle while powered |
| `0x08` | Continuous mode |
| `0x10` | Pump running |
| `0x20` | Compressor stop/protection condition |
| `0x40` | Remote handset is the selected sensor source |
| `0x80` | Abnormal state; exposed as `Fault` |

Power is calculated from byte 5:

```text
on = (byte5 & 0x03) != 0
```

The `0x20` flag is not a simple on/off or fan indicator. It can appear after power-off, clear around 23 seconds after power-on, and also appear when the humidistat is satisfied while the unit remains powered.

To determine whether the compressor is actually running, use byte 6 bit `0x04`. The `Dehumidifying` sensor alone does not distinguish every moment between demand being reported and the compressor starting.

The fan is not reported directly by the unit. The project estimates fan operation as demand being active, or for 60 seconds after demand clears. This 60-second run-on period was measured on the tested unit and may need adjustment if another revision behaves differently.

## 10. How commands are sent reliably

The dehumidifier does not accept every command frame. A single frame was accepted only about 38% of the time in testing.

Repeated frames improve reliability:

| Identical attempts | Approximate chance of a missed command |
|---:|---:|
| 1 | 62% |
| 2 | 40% |
| 3 | 20% |
| 4 | 15% |
| 5 | 10% |
| 6 | 5.7% |

The firmware therefore uses a **send, verify, and retry** approach:

1. Send six identical frames, 120 ms apart.
2. Wait 1.2 seconds for the unit to respond.
3. Check whether the unit reached the requested state.
4. If it did not, send the command again.

The spacing matters: repeats must be more than one CAN bus cycle apart to count as separate attempts.

In testing, 20 out of 20 commands reached the requested state. The retry step was needed for two of them.

Commands are absolute rather than toggles. For example:

- `01 01 01` means turn on.
- `01 01 00` means turn off.

This is safer than a toggle because a missed command cannot leave the software and appliance permanently out of sync.

### Command frames

Bytes 3–4 of every frame carry the remote's own humidity and temperature readings, so they must hold
plausible values rather than zeros.

| Action | Frame |
|---|---|
| Power on | `01 01 01` |
| Power off | `01 01 00` |
| Setpoint | `01 05 <35–90>` |
| Continuous mode | `01 05 22` (34 is the continuous-mode value) |
| Sensor source → remote handset | `01 04 01` |
| Sensor source → internal sensor | `01 04 00` |
| Run drain pump (~28 s) | `01 02 01` |
| Idle poll | `01 00 00 <RH> <°C> 00 00 00` |

## 11. Other findings and limitations

- Setpoints can be changed while the unit is off.
- The bus carries whole numbers only: the humidity and temperature bytes are single bytes, so the
  node rounds the averaged reading to the nearest integer. Truncating instead would bias the value
  the humidistat obeys downward by up to a full percent, which makes the space settle wetter than
  the setpoint asks for.
- The unit automatically restarted after a mains power loss in testing.
- The drain pump runs for about 28 seconds and stops by itself. It is therefore exposed as a button, not a switch.
- The built-in pump can lift water about 19.6 ft. Establish the drain route before testing it.
- The front-panel buttons do not work while the unit is in standby. Power the unit on before testing panel functions.
- On this revision, pressing `ON/OFF + GPP` can display `E2`. AlorAir support confirmed that this results from an incorrect button operation and is not a malfunction. `DRAIN + GPP` displays coil temperature.
- Changing the panel's temperature display does not change the CAN data: the bus continues to report humidity in percent and temperature in °C.
- Do not assume another Sentinel model has the same CAN map. The HD55P/HD55S work documented elsewhere provided a starting point, but the tested HD35P uses a different controller revision, a different bit rate, and shifted data bytes.
- Keep the packaging and return window until you have verified that commands work. Read-only monitoring does not prove that control commands will work.

## 12. Repository files

| Path | Purpose |
|---|---|
| `esphome/common.yaml` | Shared board settings, API/OTA, CAN protocol, and entities. |
| `esphome/dehumidifier-hd35p-wifi.yaml` | Wi-Fi configuration. |
| `esphome/dehumidifier-hd35p-ethernet.yaml` | Ethernet configuration. |
| `esphome/secrets.example.yaml` | Template for the required secrets. |
| `ha/crawlspace-average.yaml` | Optional Home Assistant package for averaging crawlspace sensors. |
| `wiring.svg` | Wiring diagram. |
| `tools/parse_canbus_log.py` | Converts ESPHome verbose CAN logs into a table of distinct payloads. |
| `tools/record_entity_states.py` | Records Home Assistant entity changes through the API. |
| `build.py` | Regenerates the README and project web page from the Markdown source. |
| `index.html` | Rendered project page. |

The CAN protocol and entities are defined in one shared file. The Wi-Fi and Ethernet configurations include that file, so protocol changes apply to both builds.

Secrets, local host addresses, ESPHome build files, firmware binaries, and CAN capture logs are excluded from version control.

## 13. Project status

The bench testing for this project is complete on the tested HD35P revision.

Verified functions include:

- Read-only CAN decoding.
- All five handset commands.
- Drain-mode reporting.
- GPP-mode reporting and the `Fault` warning.
- Remote-less polling using humidity values from Home Assistant.
- Command verification and retry handling.

Drain mode and GPP mode are reported or detected where possible, but they cannot be controlled over CAN. Those settings must be changed on the appliance itself.

## License

MIT. See [`LICENSE`](LICENSE).

The license covers the ESPHome configuration, tools, wiring diagram, and documentation.
