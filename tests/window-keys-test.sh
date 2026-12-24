#!/usr/bin/env bash
# The window's keyboard test: the real window on a hidden display, driving
# the real SonoBus, in a group with two more SonoBus instances on a
# connection server of the test's own (tests/window_keys_test.py says what
# is checked).
#
#   nix build -f tests/test-tools.nix -o /tmp/sbw-tools     (once)
#   nix build -f tests/window.nix -o /tmp/sbw-window
#   nix build github:sona-linux/sonobus -o /tmp/sbw-sonobus  (or a checkout of it)
#   PATH=$(readlink -f /tmp/sbw-tools)/bin:$PATH tests/private.sh tests/window-keys-test.sh \
#       /nix/store/...-sona-sonobus-window-test-0 \
#       /nix/store/...-sonobus-1.7.2-control/bin/sonobus \
#       /nix/store/...-sonobus-1.7.2-control/bin/sonobus-aooserver
# (give the /nix/store paths: readlink -f /tmp/sbw-window and so on; paths
# in /tmp are not seen inside tests/private.sh.)
#
# Run inside tests/private.sh: no network but 127.0.0.1, no sound cards, a
# /tmp of its own. Here the test also gets its own HOME and folders, its own
# D-Bus session (dbus-run-session), its own hidden display (Xvfb :60 in the
# private /tmp), its own accessibility bus, stand-ins for spd-say, xdg-open,
# linda and sona-reader that only write down what they are given, and a
# PipeWire of its own for each SonoBus. Nothing is heard, nothing is typed
# on the real display, nothing leaves the computer.
#
# Needs on PATH: Xvfb, xdotool, dbus-run-session, pipewire, pipewire-pulse,
# wireplumber, pactl, pacat, parec, python3 (with PyGObject and pyatspi).
set -euo pipefail
window=$(readlink -f "${1:?the window}")
sonobus=$(readlink -f "${2:?the sonobus program}")
aooserver=$(readlink -f "${3:?the sonobus-aooserver program}")
here=$(cd "$(dirname "$0")" && pwd)
tools=$(dirname "$(dirname "$(readlink -f "$(command -v Xvfb)")")")
for prog in Xvfb xdotool dbus-run-session pipewire pipewire-pulse wireplumber pactl pacat parec python3; do
    command -v "$prog" > /dev/null || { echo "$prog is missing"; exit 1; }
done

T=/tmp/sbw-keys-test
rm -rf "$T"; mkdir -p "$T/home" "$T/bin"
export HOME=$T/home
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS XDG_RUNTIME_DIR PULSE_SERVER PIPEWIRE_REMOTE || true

# Stand-ins, first on PATH; the test proves they are the ones found.
for name in spd-say xdg-open linda sona-reader; do
    cat > "$T/bin/$name" <<EOI
#!/bin/sh
echo "$name \$*" >> "$T/standins.log"
EOI
    chmod +x "$T/bin/$name"
done
export PATH=$T/bin:$PATH

# The accessibility bus launcher, from the test tools (bin/../libexec).
launcher=$(dirname "$(readlink -f "$(command -v python3)")")/../libexec/at-spi-bus-launcher
for d in "$(dirname "$(command -v python3)")/../libexec" "$tools/libexec"; do
    [ -x "$d/at-spi-bus-launcher" ] && launcher=$d/at-spi-bus-launcher
done
[ -x "$launcher" ] && export SB_ATSPI_LAUNCHER=$launcher

conf=$(dirname "$(dirname "$(readlink -f "$(command -v dbus-run-session)")")")/share/dbus-1/session.conf
args=()
[ -f "$conf" ] && args=(--config-file="$conf")
dbus-run-session "${args[@]}" -- python3 -I "$here/window_keys_test.py" "$window" "$sonobus" "$aooserver" "$T"
