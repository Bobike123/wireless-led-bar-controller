#!/bin/sh
# Flashes the box over its Wi-Fi (ledbar.ino, ArduinoOTA). Needs "Connect by default: Wi-Fi" chosen in the app.
# The laptop leaves its own Wi-Fi for about a minute and comes back. sh firmware/ledbar/ota.sh [wifi password, if you changed it in the app]
set -e
cd "$(dirname "$0")"
field() { sed -n "s/^const char $1\[\] = \"\([^\"]*\)\".*/\1/p" secrets.h; }
dev=$(nmcli -t -f DEVICE,TYPE dev | awk -F: '$2=="wifi"{print $1; exit}')
was=$(nmcli -t -g GENERAL.CONNECTION dev show "$dev")
arduino-cli compile --fqbn esp32:esp32:esp32c3:CDCOnBoot=cdc,PartitionScheme=min_spiffs --output-dir build .
trap '[ -n "$was" ] && nmcli con up id "$was" >/dev/null' EXIT
nmcli dev wifi connect ledbar password "${1:-$(field WIFI_PASS)}" ifname "$dev"
python3 "$(ls -d ~/.arduino15/packages/esp32/hardware/esp32/*/tools/espota.py | tail -1)" \
  -i 192.168.4.1 -a "$(field OTA_PASS)" -f build/ledbar.ino.bin
