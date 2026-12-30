#!/usr/bin/env python3
"""Read-only Ampinel monitor: prints decoded values, optionally logs raw reports.

Offsets were worked out from captured reports, not from vendor documentation.
"""
import argparse
import glob
import os
import sys
import time

REPORT_SIZE = 544
DEFAULT_LOG = os.path.expanduser("~/.local/state/ampinel/ampinel-log.txt")


def find_device():
    """Return the hidraw node of the Ampinel's vendor data interface."""
    for path in glob.glob("/sys/class/hidraw/hidraw*"):
        with open(path + "/device/uevent") as f:
            if "00000C70:0000F015" not in f.read():
                continue
        with open(path + "/device/report_descriptor", "rb") as f:
            if f.read(3) == b"\x06\x00\xff":  # vendor page, not the keyboard
                return "/dev/" + os.path.basename(path)
    sys.exit("Ampinel data interface not found")


def decode(report):
    def u16(offset):
        return int.from_bytes(report[offset:offset + 2], "big")

    def six(offset, scale):
        return [u16(offset + 2 * i) / scale for i in range(6)]

    return {
        "amps": six(0x6F, 1000),
        "volts": six(0x7B, 1000),
        "watts": six(0x93, 100),
        "temps": [u16(o) / 100 for o in (0xD9, 0xDB, 0xDD) if u16(o) != 0x7FFF],
    }


def open_log(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    return open(path, "a")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--log", nargs="?", const=DEFAULT_LOG, metavar="FILE",
                   help="save raw reports (off by default)")
    args = p.parse_args()

    device = find_device()
    try:
        fd = os.open(device, os.O_RDONLY)
    except PermissionError:
        sys.exit(f"no permission to read {device}; run install.sh or use sudo")
    log = open_log(args.log) if args.log else None
    print(f"Reading {device}. Stop with Ctrl+C.")
    if log:
        print(f"Logging to {args.log}")
    while True:
        report = os.read(fd, REPORT_SIZE)
        if len(report) != REPORT_SIZE or report[0] != 0x01:
            continue
        if log:
            log.write(f"{time.time():.2f} {report.hex()}\n")
            log.flush()
        v = decode(report)
        amps = " ".join(f"{a:5.2f}" for a in v["amps"])
        temps = " ".join(f"{t:.1f}" for t in v["temps"])
        print(f"{time.strftime('%H:%M:%S')}  A: {amps}  "
              f"sum {sum(v['amps']):5.1f} A  {sum(v['watts']):5.0f} W  "
              f"{min(v['volts']):.2f} V min  temps {temps} °C", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
