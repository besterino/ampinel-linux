#!/bin/sh
# Installs the overlay for the current user. Asks for sudo once, for the udev rule.
# Options for the overlay can be passed along: sh install.sh --log --under-games
# Run again to change them. Undo: sh install.sh --uninstall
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
    systemctl --user disable --now ampinel-overlay.service || true
    rm -f "$unit"
    rm -rf "$dest"
    systemctl --user daemon-reload
    sudo rm -f "$rule"
    sudo udevadm control --reload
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
