#!/bin/sh
# Installs the overlay for the current user. Asks for sudo once, for the udev rule.
# Options for the overlay can be passed along: sh install.sh --log --under-games
# Run again to change them. Undo, including logs and this git clone:
# sh install.sh --uninstall
set -eu

src=$(dirname "$(readlink -f "$0")")
dest="$HOME/.local/share/ampinel-overlay"
unit="$HOME/.config/systemd/user/ampinel-overlay.service"
rule=/etc/udev/rules.d/70-ampinel.rules

if [ "$(id -u)" = 0 ]; then
    echo "Run this as your normal user, not with sudo." >&2
    exit 1
fi

if [ "${1:-}" = "--uninstall" ]; then
    sudo -v # fail here, before anything is removed

    systemctl --user disable --now ampinel-overlay.service 2>/dev/null || true
    rm -f "$unit"
    systemctl --user daemon-reload
    systemctl --user reset-failed ampinel-overlay.service 2>/dev/null || true

    # Program, Qt's compiled cache of the overlay, logs and saved position
    rm -rf "$dest" "${XDG_CACHE_HOME:-$HOME/.cache}/ampinel_overlay.py" "$HOME/.local/state/ampinel" "$HOME/.config/ampinel"

    sudo rm -f "$rule"
    sudo udevadm control --reload
    sudo udevadm trigger --subsystem-match=hidraw
    sudo udevadm settle
    # Take back the access already granted, without waiting for a reboot
    for d in /sys/class/hidraw/hidraw*; do
        if grep -qs '00000C70:0000F015' "$d/device/uevent"; then
            sudo setfacl -b "/dev/${d##*/}"
        fi
    done
    echo "Removed the service, program, cache, logs and udev rule."

    # Finally the git clone this script is in, unless it holds work that exists nowhere else
    if ! git -C "$src" remote get-url origin 2>/dev/null | grep -q 'ampinel-linux'; then
        echo "Kept $src: not a git clone of ampinel-linux."
    elif [ -n "$(git -C "$src" status --porcelain)$(git -C "$src" stash list)$(git -C "$src" log --branches --not --remotes --oneline)" ]; then
        echo "Kept $src: it has changes or commits that are not on the remote."
    else
        cd "$HOME"
        rm -rf "$src"
        echo "Removed $src."
    fi
    exit 0
fi

mkdir -p "$dest" "$(dirname "$unit")"
cp "$src/ampinel.py" "$src/ampinel_overlay.py" "$src/overlay.qml" "$dest/"

# Lets the logged-in user read the Ampinel (and only the Ampinel) without root.
echo 'KERNEL=="hidraw*", ATTRS{idVendor}=="0c70", ATTRS{idProduct}=="f015", TAG+="uaccess"' |
    sudo tee "$rule" >/dev/null
sudo udevadm control --reload
sudo udevadm trigger --subsystem-match=hidraw
sudo udevadm settle

cat >"$unit" <<EOF
[Unit]
Description=Ampinel overlay
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 -B %h/.local/share/ampinel-overlay/ampinel_overlay.py $*
Restart=on-failure
RestartSec=5
Nice=10

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload
systemctl --user enable ampinel-overlay.service
systemctl --user restart ampinel-overlay.service
echo "Done. The overlay is in the top right corner."
