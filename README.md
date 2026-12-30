# ampinel-linux

Read the [Aquacomputer AMPINEL](https://www.aquacomputer.de) 12V-2x6 balancer on Linux,
with a small see-through overlay that flashes red when a line carries too much current.

![Overlay](docs/overlay.png) ![Overlay during an alarm](docs/overlay-alarm.png)

> **Unofficial.** Not affiliated with or endorsed by Aqua Computer. The data format was
> worked out from captured USB reports, so it may be wrong or change with new firmware.
> **Do not rely on this to protect your hardware.** The Ampinel's own buzzer and
> shutdown stages remain your safety net.

## What it does

- Shows the current of all six lines, total power and the highest temperature
- Starts in the top right corner; drag it anywhere, including to another monitor, and it remembers
  the spot. It does not
  use the GPU to draw. Because it can be dragged, it catches clicks on its own small area.
- Flashes red and sends a desktop notification on an alarm
- Optional logging of raw reports
- Only reads from the device; it never writes to it

## What "alarm" means

The Ampinel's internal alarm level has **not** been located in the USB data yet. The
overlay raises its own alarm when:

- any line stays above **9.2 A for 2 seconds** (`--limit`, `--delay`), or
- the Ampinel sends a keyboard hotkey. Hotkeys must first be set up per alarm level in
  Aquacomputer's aquasuite (Windows). This path is untested.

## Requirements

- Linux with `hidraw` and systemd
- Python 3, PySide6, `layer-shell-qt`, `libnotify`
- A Wayland compositor with layer-shell support. Developed for KDE Plasma 6.

On Arch / CachyOS:

```bash
sudo pacman -S --needed python pyside6 layer-shell-qt libnotify
```

## Install

```bash
git clone https://github.com/Besterino/ampinel-linux.git
cd ampinel-linux
sh install.sh
```

Run it as your normal user. It asks for your password once, to add a udev rule that lets
the logged-in user read the Ampinel. It copies the program to
`~/.local/share/ampinel-overlay` and starts it with every login.

Options are passed through, and running the installer again replaces them:

```bash
sh install.sh --log --under-games
```

Uninstall:

```bash
sh install.sh --uninstall
```

This removes the service, the program, its cache, the logs in `~/.local/state/ampinel`, the saved position in `~/.config/ampinel`,
the udev rule and the git clone itself. The clone is kept if it has changes or commits
that are not on the remote. Logs saved elsewhere with `--log FILE` and the installed
packages stay.

## Running it

| Option | Effect |
|---|---|
| `--limit 9.2` | Alarm threshold per line in amps |
| `--delay 2` | Seconds above the limit before the alarm |
| `--log [FILE]` | Save raw reports, default `~/.local/state/ampinel/ampinel-log.txt` |
| `--under-games` | Stay below fullscreen windows unless there is an alarm |
| `--opacity 0.45` | Background opacity |
| `--no-notify` | No desktop notification |
| `--replay LOG` | Play back a log instead of reading the device |

Service control:

```bash
systemctl --user status ampinel-overlay
```

```bash
systemctl --user stop ampinel-overlay
```

```bash
journalctl --user -u ampinel-overlay
```

Terminal readout without the overlay (needs the udev rule, or `sudo`):

```bash
python3 ampinel.py
```

**Orange "no data"** means nothing is being monitored.

## Resource use

Measured on one system while replaying a log: about 0.1 % of one CPU core, 81 MB resident
memory (about 36 MB proportional), no GPU device opened. Compositor cost was not measured.
An overlay above a fullscreen game may affect latency or variable refresh rate; use
`--under-games` if you notice that.

Logging grows by roughly 8 MB per hour and is not rotated.

## Tested with

AMPINEL firmware 1004, CachyOS, KDE Plasma 6.8 (Wayland). Decoding and alarm logic were
tested against recorded data.

## Contributing

See [docs/protocol.md](docs/protocol.md). Reports from other firmware versions, and
anything about the alarm level, are welcome. **Logs contain your device's serial number**
(bytes 3–6 of each report), so remove it before sharing one.

Please don't provoke an alarm by damaging or partly unplugging the connector.

## License

[MIT](LICENSE)
