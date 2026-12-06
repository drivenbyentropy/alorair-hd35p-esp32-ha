#!/usr/bin/env python3
"""Summarise ESPHome canbus verbose logs into a distinct-payload table.

ESPHome logs a frame header and then ONE LINE PER BYTE, so no single-line regex
finds a frame:

    [D][canbus:080]: received can message (#1) std can_id=0x123 size=8
    [V][canbus:088]:   can_message.data[0]=01
    [V][canbus:088]:   can_message.data[1]=05

Frames are reassembled from the consecutive byte lines. Output is sorted by
frequency: high counts are polls/status, count-1 and count-2 rows are the
button presses you are actually hunting.

Usage:
    python parse_canbus_log.py captures/*.log
    python parse_canbus_log.py capture.log --max 12    # only rare payloads
"""
import argparse
import collections
import re

MSG = re.compile(r"received can message .*size=(\d+)")
DAT = re.compile(r"can_message\.data\[(\d+)\]\s*=\s*([0-9A-Fa-f]{2})")


def parse(path):
    seen = collections.Counter()
    size, cur = 0, []
    with open(path, errors="ignore") as fh:
        for line in fh:
            m = MSG.search(line)
            if m:
                size, cur = int(m.group(1)), []
                continue
            d = DAT.search(line)
            if d and size:
                idx, val = int(d.group(1)), int(d.group(2), 16)
                if idx == len(cur):          # ignore duplicated / out-of-order lines
                    cur.append(val)
                    if len(cur) == size:
                        seen[bytes(cur)] += 1
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--max", type=int, default=0,
                    help="only show payloads seen at most this many times (0 = all)")
    a = ap.parse_args()

    for path in a.logs:
        seen = parse(path)
        total = sum(seen.values())
        print(f"\n=== {path}: {total} frames, {len(seen)} distinct ===")
        rows = sorted(seen.items(), key=lambda kv: -kv[1])
        for payload, count in rows:
            if a.max and count > a.max:
                continue
            print(f"  {payload.hex(' ').upper():<26} x{count}")
        if total == 0:
            print("  no frames parsed -- check the log level: payload bytes are VERBOSE,")
            print("  a DEBUG capture shows headers only and looks like a silent bus")


if __name__ == "__main__":
    main()
