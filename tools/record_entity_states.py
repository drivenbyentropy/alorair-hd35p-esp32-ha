#!/usr/bin/env python3
"""Record ESPHome entity state transitions for a fixed window, with a t=0 baseline.

Why this exists instead of grepping logs: `Sending state` is not a guaranteed log
line in current ESPHome, so a grep for it reports zero publishes on a perfectly
healthy node. Read the values from the API instead.

Usage:
    python record_entity_states.py 192.0.2.10 --key "$PSK" --out run.log
    python record_entity_states.py 192.0.2.10 --key "$PSK" --out run.log \
        --seconds 300 --entity status_byte --entity fan

Omit --entity to watch everything. --seconds defaults to 300 (5 minutes).

The Noise PSK is the `api: encryption: key:` value from the device config. Pass it
via an environment variable or argument; never commit it into a capture file.
"""
import argparse
import asyncio
import datetime

from aioesphomeapi import APIClient


async def run(a):
    t0 = datetime.datetime.now(datetime.timezone.utc)

    def elapsed():
        return (datetime.datetime.now(datetime.timezone.utc) - t0).total_seconds()

    cli = APIClient(a.host, a.port, None, noise_psk=a.key)
    await cli.connect(login=True)
    entities, _ = await cli.list_entities_services()

    # object_id, NOT name: name is the display string ("Status byte"), so filtering on
    # names matches nothing and produces an empty capture that looks like a dead device.
    names = {e.key: (e.object_id or e.name) for e in entities}
    watch = set(a.entity) if a.entity else set(names.values())

    fh = open(a.out, "w", buffering=1)          # line-buffered: survives a kill
    fh.write(f"# start={t0.isoformat()} window={a.seconds}s\n")
    print(f"watching: {sorted(n for n in names.values() if n in watch)}", flush=True)

    seen = {}

    def on_state(state):
        name = names.get(state.key, "?")
        if name not in watch:
            return
        value = getattr(state, "state", None)
        if seen.get(name) != value:
            seen[name] = value
            line = f"t={elapsed():8.2f}  {name:<20} = {value}"
            print(line, flush=True)
            fh.write(line + "\n")

    # subscribe_states replays current values on subscribe: that replay IS the baseline.
    # Sleeping before subscribing gives an empty log whenever the device is already settled.
    cli.subscribe_states(on_state)

    await asyncio.sleep(a.seconds)
    await cli.disconnect()
    fh.close()
    print("CAPTURE DONE", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("host")
    ap.add_argument("--key", required=True, help="api encryption key (Noise PSK)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=300)
    ap.add_argument("--port", type=int, default=6053)
    ap.add_argument("--entity", action="append", default=None,
                    help="object_id to watch; repeatable")
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
