#!/usr/bin/env bash
set -euo pipefail
(( EUID != 0 )) || { echo 'Run as your desktop user.'; exit 1; }
cd -- "$(dirname -- "$0")"
root=$(pwd -P)
apps=${XDG_DATA_HOME:-"$HOME/.local/share"}/applications
entry="$apps/linux-hardware-monitor.desktop"
if [[ ${1:-} == remove ]]; then
    grep -Fxq "X-LHM-Source=$root" "$entry" || { echo 'No matching launcher.'; exit 1; }
    rm -- "$entry"
    exit
fi
[[ $root =~ ^[a-zA-Z0-9_./\ +-]+$ ]] || { echo 'Use a directory with simple characters.'; exit 1; }
python=$(type -P python3)
[[ $python =~ ^/[a-zA-Z0-9_./\ +-]+$ ]] || exit 1
"$python" -c 'from PySide6.QtWidgets import QApplication'
mkdir -p "$apps"
tmp=$(mktemp "$apps/.lhm-XXXXXX")
trap 'rm -f "$tmp"' EXIT
cat > "$tmp" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Linux Hardware Monitor
Exec="$python" "$root/hardware_monitor_gui.py"
Icon=utilities-system-monitor
Terminal=false
Categories=System;Monitor;
X-LHM-Source=$root
DESKTOP
if [[ -e $entry ]]; then
    backup=$(mktemp "$apps/.lhm-previous-XXXXXX")
    cp -- "$entry" "$backup"
    echo "Previous launcher saved at $backup"
fi
chmod 644 "$tmp"
mv -fT -- "$tmp" "$entry"
echo "Menu entry installed for $root"
