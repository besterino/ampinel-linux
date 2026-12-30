#!/usr/bin/env python3
"""Small always-on-top, draggable Ampinel readout for KDE Plasma (Wayland)."""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

from ampinel import DEFAULT_LOG, REPORT_SIZE, decode, find_device, open_log

HERE = os.path.dirname(os.path.abspath(__file__))
POSITION_FILE = os.path.expanduser("~/.config/ampinel/position.json")
HOLD_SECONDS = 10  # keep flashing this long after the cause is gone
STALE_SECONDS = 5


class Alarm:
    """Raises on sustained line current, or on an Ampinel hotkey."""

    def __init__(self, limit, delay):
        self.limit, self.delay = limit, delay
        self.over_since = [None] * 6
        self.until = 0.0
        self.text = ""

    def update(self, amps, now):
        for line, amp in enumerate(amps):
            if amp <= self.limit:
                self.over_since[line] = None
                continue
            if self.over_since[line] is None:
                self.over_since[line] = now
            if now - self.over_since[line] >= self.delay:
                self.trigger(f"LINE {line + 1}: {amp:.1f} A", now)

    def trigger(self, text, now):
        self.text, self.until = text, now + HOLD_SECONDS

    def active(self, now):
        return now < self.until


def load_position(path=POSITION_FILE):
    """Saved (screen name, top, right), or None."""
    try:
        with open(path) as f:
            data = json.load(f)
        return data.get("screen"), int(data["top"]), int(data["right"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def save_position(screen, top, right, path=POSITION_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump({"screen": screen, "top": top, "right": right}, f)


def drop_target(screens, current, top, right, size, pointer, grab):
    """Where the overlay belongs after being released.

    screens are (x, y, width, height) on the desktop, pointer and grab are
    relative to the overlay. Returns (screen index, top, right); the screen only
    changes if the pointer was released over another one.
    """
    x, y, w, _ = screens[current]
    px = x + w - right - size[0] + pointer[0]
    py = y + top + pointer[1]
    for index, (sx, sy, sw, sh) in enumerate(screens):
        if index != current and sx <= px < sx + sw and sy <= py < sy + sh:
            new_top = max(0, min(py - grab[1] - sy, sh - size[1] - 60))
            new_right = max(0, min(sx + sw - (px - grab[0]) - size[0], sw - size[0]))
            return index, round(new_top), round(new_right)
    return current, top, right


def find_keyboard():
    """The Ampinel's keyboard interface, which sends the alarm hotkeys."""
    for path in glob.glob("/sys/class/hidraw/hidraw*"):
        with open(path + "/device/uevent") as f:
            if "00000C70:0000F015" not in f.read():
                continue
        with open(path + "/device/report_descriptor", "rb") as f:
            if f.read(4) == b"\x05\x01\x09\x06":
                return "/dev/" + os.path.basename(path)
    return None


def is_key_press(report):
    # Report ID 1 is the keyboard: modifiers, reserved byte, then key codes.
    return len(report) > 3 and report[0] == 1 and any(report[3:])


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--limit", type=float, default=9.2, help="alarm above this many amps per line (default %(default)s)")
    p.add_argument("--delay", type=float, default=2.0, help="seconds above the limit before the alarm (default %(default)s)")
    p.add_argument("--log", nargs="?", const=DEFAULT_LOG, metavar="FILE", help="save raw reports (off by default)")
    p.add_argument("--under-games", action="store_true", help="hide below fullscreen windows unless there is an alarm")
    p.add_argument("--opacity", type=float, default=0.45, help="background opacity, 0 to 1 (default %(default)s)")
    p.add_argument("--no-notify", action="store_true", help="no desktop notification")
    p.add_argument("--replay", metavar="LOG", help="play back a log instead of reading the device")
    return p.parse_args()


def main():
    args = parse_args()
    os.environ.setdefault("QT_QUICK_BACKEND", "software")  # no GPU rendering

    from PySide6.QtCore import QSocketNotifier, QTimer, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine

    app = QGuiApplication(sys.argv[:1])
    engine = QQmlApplicationEngine()
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "overlay.qml")))
    if not engine.rootObjects():
        sys.exit("could not load overlay.qml")
    win = engine.rootObjects()[0]
    win.setProperty("underGames", args.under_games)
    win.setProperty("backgroundOpacity", args.opacity)
    def place(screen, top, right):
        win.setProperty("posTop", top)
        win.setProperty("posRight", right)
        if screen != win.screen():
            win.hide()  # a layer window can only change monitors while hidden
            win.setScreen(screen)
            win.show()

    def dropped(x, y, grab_x, grab_y):
        screens = app.screens()
        index, top, right = drop_target(
            [s.geometry().getRect() for s in screens], screens.index(win.screen()),
            win.property("posTop"), win.property("posRight"),
            (win.width(), win.height()), (x, y), (grab_x, grab_y))
        place(screens[index], top, right)
        save_position(screens[index].name(), top, right)

    position = load_position()
    if position:
        name, top, right = position
        # An unplugged monitor falls back to the current one
        place(next((s for s in app.screens() if s.name() == name), win.screen()), top, right)
    win.dropped.connect(dropped)

    # A monitor came or went: restart (via systemd) to land on the right one
    app.setQuitOnLastWindowClosed(False)
    app.screenAdded.connect(lambda _: app.exit(1))
    app.screenRemoved.connect(lambda _: app.exit(1))

    alarm = Alarm(args.limit, args.delay)
    state = {"last": time.monotonic(), "alarm": False}
    log = None
    if args.log:
        log = open_log(args.log)

    def refresh_alarm(now):
        on = alarm.active(now)
        win.setProperty("alarmText", alarm.text)
        win.setProperty("alarm", on)
        if on and not state["alarm"] and not args.no_notify:
            subprocess.Popen(["notify-send", "-u", "critical", "-a", "Ampinel",
                              "Ampinel alarm", alarm.text])
        state["alarm"] = on

    def handle(report):
        if len(report) != REPORT_SIZE or report[0] != 0x01:
            return
        now = state["last"] = time.monotonic()
        if log:
            log.write(f"{time.time():.2f} {report.hex()}\n")
            log.flush()
        v = decode(report)
        alarm.update(v["amps"], now)
        win.setProperty("stale", False)
        win.setProperty("amps", " ".join(f"{a:4.1f}" for a in v["amps"]) + " A")
        hottest = f"  {max(v['temps']):.0f} °C" if v["temps"] else ""
        win.setProperty("summary", f"{sum(v['watts']):.0f} W{hottest}")
        refresh_alarm(now)

    def check_stale():
        now = time.monotonic()
        if now - state["last"] > STALE_SECONDS:
            win.setProperty("stale", True)
            win.setProperty("amps", "Ampinel: no data")
            win.setProperty("summary", "")
        refresh_alarm(now)

    stale_timer = QTimer(interval=1000)
    stale_timer.timeout.connect(check_stale)
    stale_timer.start()

    if args.replay:
        with open(args.replay) as f:
            reports = iter([bytes.fromhex(line.split()[1]) for line in f if line.strip()])
        replay_timer = QTimer(interval=500)
        replay_timer.timeout.connect(lambda: handle(next(reports, b"")))
        replay_timer.start()
    else:
        def watch(path, callback):
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except PermissionError:
                sys.exit(f"no permission to read {path}; run install.sh first")
            notifier = QSocketNotifier(fd, QSocketNotifier.Type.Read, app)

            def ready():
                try:
                    data = os.read(fd, REPORT_SIZE)
                except BlockingIOError:
                    return
                except OSError:  # unplugged: exit so the service restarts us
                    app.exit(1)
                    return
                callback(data)

            notifier.activated.connect(ready)

        def hotkey(report):
            if is_key_press(report):
                now = time.monotonic()
                alarm.trigger("AMPINEL ALARM", now)
                refresh_alarm(now)

        watch(find_device(), handle)
        keyboard = find_keyboard()
        if keyboard:
            watch(keyboard, hotkey)

    import signal
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
