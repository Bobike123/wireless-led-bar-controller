# Wireless LED light bar controller

I built a wireless controller for my car's LED light bar because I felt like it.
A small box in the engine bay switches the bar from an Android app: no switches or wires into the cabin.

![CAD render of the box](images/box.png)

**[Full engineering report (PDF, 34 pages)](report/Box-Report.pdf)**: electrical, mechanical and software documentation with drawings.

## How it works

![System block diagram](images/block-diagram.png)

- Two car relays carry the bar current. The high beam still triggers the light; the box only decides **whether** it may (Power) and **which beam** it gets (Off-road: full-power boost and amber position light).
- The ESP32 drives a small relay board. It never touches the high-beam signal or the bar current.
- Relays rest open: no power, a reset or a broken wire means the bar is dark.

## What is in it

| Area | Work |
|---|---|
| Electronics | ESP32-C3, buck converter, relay board, hand-wired veroboard, fused 12 V wiring. A script checks the veroboard netlist for opens and shorts. |
| Firmware (C++) | Bluetooth LE with encrypted pairing, 4-digit code with lockout, owner-managed phone list, optional Wi-Fi access point, over-the-air updates, watchdog. Switching rules have no hardware calls and are tested on a PC. |
| App (Java) | Native Android app, built with a shell script (no Gradle, no libraries). |
| Enclosure | PETG, designed as Python code, with a vent hood, lid lugs and tie-down tabs. |

## Repository

```
firmware/ledbar/   ESP32-C3 firmware, tests in check/
app/               Android app
cad/               enclosure model (box.py), veroboard layout (wiring.py), STL files
report/            report, drawings and the scripts that generate them
images/            pictures used here
```

## Build

```sh
# firmware (arduino-cli with the esp32 core)
cp firmware/ledbar/secrets.example.h firmware/ledbar/secrets.h   # then set your own code and passwords
arduino-cli compile --fqbn esp32:esp32:esp32c3:CDCOnBoot=cdc,PartitionScheme=min_spiffs firmware/ledbar

# app (Android SDK: build-tools 36.0.0 and platform 35, JDK 21, Node, Python)
sh app/build.sh                      # -> app/build/ledbar-bt.apk

# tests
g++ -std=c++17 firmware/ledbar/check/gate_test.cpp -o /tmp/gate && /tmp/gate
g++ -std=c++17 firmware/ledbar/check/check.cpp -o /tmp/check && /tmp/check
node firmware/ledbar/check/page.mjs /tmp/check                   # needs Google Chrome
node app/check.mjs
```

The enclosure: `python cad/box.py` (numpy, manifold3d 3.5, trimesh, shapely, pillow, mapbox-earcut) rewrites the STL files.
Report: see [report/README.md](report/README.md).

## Status

The box is printed. An earlier software version switched the relays from a phone in the car. The current firmware (Bluetooth plus Wi-Fi) builds and passes its PC tests but is not yet on the box.
This is a hobby build: not water-rated and not certified for anything.
