# tools

Two scripts used while characterising the HD35P bus. Neither contains a host
address or a key; both take them as arguments.

## parse_canbus_log.py

Turns an ESPHome `canbus` verbose log into a frequency-sorted table of distinct
payloads. ESPHome logs a frame header and then one line per data byte, so no
single-line regex finds a frame — this reassembles them.

```
python3 parse_canbus_log.py capture.log
python3 parse_canbus_log.py capture.log --max 12   # only the rare payloads
```

Rare payloads (count 1–2) are the button presses; high counts are polls and
status frames. Capture first with the log level raised to VERBOSE, otherwise the
payload bytes are not logged at all.

## record_entity_states.py

Records entity state transitions with timestamps and a t=0 baseline, read
through the ESPHome API rather than grepped from logs (`Sending state` is not a
guaranteed log line in current ESPHome, so a grep for it reports zero publishes
on a healthy node).

```
export PSK='your api_encryption_key'
python3 record_entity_states.py 192.0.2.10 --key "$PSK" --out run.log
python3 record_entity_states.py 192.0.2.10 --key "$PSK" --out run.log \
    --seconds 300 --entity setpoint --entity status_byte
```

`192.0.2.10` is a documentation address — substitute your node's hostname or IP.
Requires `aioesphomeapi` (`pip install aioesphomeapi`).
