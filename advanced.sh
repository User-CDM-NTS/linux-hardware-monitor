#!/usr/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin
cd -- "$(dirname -- "$0")/systemd"
[[ $EUID == 0 && ${SUDO_UID:-} =~ ^[1-9][0-9]*$ ]] || { echo 'Use sudo from your desktop account.'; exit 1; }
case ${1:-} in
    cpu) names=(cpu);;
    gpu) names=(gpu);;
    both|remove) names=(cpu gpu);;
    *) echo 'Choose cpu, gpu, both or remove.'; exit 1;;
esac
units=/etc/systemd/system
reader=/usr/local/libexec/lhm-cpu.py
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for n in "${names[@]}"; do
    sed "s/@UID@/$SUDO_UID/g" "lhm-$n.socket" > "$tmp/lhm-$n.socket"
done
if [[ $1 == remove ]]; then
    for n in "${names[@]}"; do
        sock=lhm-$n.socket
        service=lhm-$n@.service
        [[ -e $units/$sock ]] || continue
        cmp "$tmp/$sock" "$units/$sock"
        cmp "$service" "$units/$service"
        if [[ $n == cpu ]]; then cmp cpu_reader.py "$reader"; fi
        systemctl disable --now "$sock"
        rm -- "$units/$sock" "$units/$service"
        if [[ $n == cpu ]]; then rm -- "$reader"; fi
    done
    systemctl daemon-reload
    exit
fi
for n in "${names[@]}"; do
    paths=("$units/lhm-$n.socket" "$units/lhm-$n@.service")
    if [[ $n == cpu ]]; then
        paths+=("$reader")
        getent passwd nobody >/dev/null
        [[ -r /sys/class/powercap/intel-rapl:0/energy_uj ]] || { echo 'Package energy counter unavailable.'; exit 1; }
    else
        helper=/usr/local/bin/gputemps
        [[ -f $helper && ! -L $helper && $(stat -c '%u:%g:%a' "$helper") == 0:0:755 ]] || { echo 'Check gputemps installation.'; exit 1; }
    fi
    for f in "${paths[@]}"; do
        if [[ -e $f || -L $f ]]; then echo "Already installed or conflicting file: $f"; exit 1; fi
    done
done
put() {
    install -D -o root -g root -m 0644 "$1" "$2"
    if command -v restorecon >/dev/null; then restorecon "$2"; fi
}
for n in "${names[@]}"; do
    if [[ $n == cpu ]]; then put cpu_reader.py "$reader"; fi
    put "lhm-$n@.service" "$units/lhm-$n@.service"
    put "$tmp/lhm-$n.socket" "$units/lhm-$n.socket"
done
systemctl daemon-reload
for n in "${names[@]}"; do systemctl enable --now "lhm-$n.socket"; done
