"""Talks to a real box over Bluetooth from the laptop (needs `pip install bleak`). The box must be freshly erased
(esptool erase-region 0x9000 0x5000): this laptop becomes its owner, so erase again afterwards. Never run it with the
box in the car: it switches the relays."""
import asyncio, re, subprocess, glob, os, pathlib, sys
from bleak import BleakClient, BleakScanner

SVC, CHR, LIST = (f"6e40000{i}-b5a3-f393-e0a9-e50e24dcca9e" for i in (1, 2, 3))
CODE = re.search(r'"(\d{4})"', (pathlib.Path(__file__).parent.parent / "secrets.h").read_text()).group(1)
PORT = sys.argv[1]   # the ESP32 (USB ID 303a); a plugged-in phone is a ttyACM too
BAD = "9999" if CODE != "9999" else "0000"

async def connect():
    d = await BleakScanner.find_device_by_filter(lambda d, a: SVC in a.service_uuids, timeout=20)
    assert d, "box not found"
    c = BleakClient(d)
    await c.connect()
    try:
        await c.pair()
    except Exception as e:
        print("pair:", e)
    return c

async def main():
    c = await connect()
    read = lambda u=CHR: c.read_gatt_char(u)
    async def say(text):
        await c.write_gatt_char(CHR, text.encode(), response=True)
        return (await read()).decode()
    assert (await read()).decode() == "code"
    assert await say("d 2") == "code" and (await read(LIST)) == b""     # nothing without the code
    for i in range(4):
        assert await say(f"p {BAD} test") == "code"
    r = await say(f"p {BAD} test")
    assert r.startswith("wait "), r
    assert (await say(f"p {CODE} test")).startswith("wait ")             # locked: the right code waits too
    print("wrong codes refused, then locked:", r)
    await asyncio.sleep(61)
    r = await say(f"p {CODE} laptop")
    assert re.fullmatch(r"[0-9a-f]{8} 0 \d+ 1 0", r), r                    # in, off, owner ("d 2" was ignored)
    assert (await read(LIST)).decode() .split("\n", 1)[1] == "0|laptop|0|1|0\n", await read(LIST)
    boot, _, n, _ = r.split()
    await asyncio.sleep(.6)
    r = await say(f"1 {boot} {n}")
    assert r.split()[1] == "1", r
    r = await say("0 0 0")
    assert r.split()[1] == "0", r
    await say("d 1")
    assert (await read(LIST)).startswith(b"1 0 0 1500 ")
    await c.disconnect()
    print("switching and power-on setting saved")

    tool = glob.glob(os.path.expanduser("~/.arduino15/packages/esp32/tools/esptool_py/*/esptool"))[0]
    subprocess.run([tool, "--chip", "esp32c3", "-p", PORT, "chip-id"], check=True, capture_output=True)
    await asyncio.sleep(4)
    c = await connect()
    r = await say(f"p {CODE} laptop")
    assert r.split()[1] == "1", r                                        # started in Normal by itself
    print("after a restart the box starts in Normal")
    await say("d 0")
    new = "4321" if CODE != "4321" else "1234"
    await say(f"c {new}")
    await c.disconnect()
    c = await connect()
    assert await say(f"p {CODE} laptop") == "code"
    assert re.fullmatch(r"[0-9a-f]{8} \d \d+ 1 [01]", await say(f"p {new} laptop"))
    print("changed code works, old one refused")
    await c.disconnect()
    print("ble ok")

asyncio.run(main())
