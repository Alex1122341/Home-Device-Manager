"""Only the locally registered, already-trusted owner iPhone may be queried over Wi-Fi."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path

OWNER = Path(__file__).resolve().parents[1] / "data" / "wifi-owner.sha256"

def fingerprint(device):
    return hashlib.sha256(device.serial.encode("utf-8")).hexdigest()

async def main(register=False):
    from pymobiledevice3 import usbmux
    from pymobiledevice3.lockdown import create_using_usbmux
    if not register:
        try:
            owner = OWNER.read_text(encoding="ascii").strip()
            if len(owner) != 64 or any(c not in "0123456789abcdef" for c in owner):
                return {"status": "not-registered"}
        except (OSError, UnicodeError):
            return {"status": "not-registered"}
    devices = await usbmux.list_devices()
    if register:
        if OWNER.exists():
            return {"status": "already-registered"}
        candidates = [d for d in devices if d.is_usb]
        if len(candidates) != 1:
            return {"status": "single-usb-device-required"}
        transport = "USB"
    else:
        candidates = [d for d in devices if d.is_network and fingerprint(d) == owner]
        if len(candidates) != 1:
            return {"status": "wifi-owner-not-visible"}
        transport = "Network"
    device = candidates[0]
    client = await create_using_usbmux(serial=device.serial, connection_type=transport, autopair=False, label="HDM read-only")
    try:
        if not client.paired:
            return {"status": "not-paired"}
        if await client.get_value(key="DeviceClass") != "iPhone":
            return {"status": "not-iphone"}
        if register:
            OWNER.parent.mkdir(parents=True, exist_ok=True)
            with OWNER.open("x", encoding="ascii") as file:
                file.write(fingerprint(device) + "\n")
            return {"status": "registered"}
        result = {"status": "paired", "transport": "wifi"}
        for field, key in [("model", "ProductType"), ("osVersion", "ProductVersion"), ("build", "BuildVersion")]:
            try:
                result[field] = await client.get_value(key=key)
            except Exception:
                result[field] = None
        try:
            result["battery"] = await client.get_value(domain="com.apple.mobile.battery", key="BatteryCurrentCapacity")
        except Exception:
            result["battery"] = None
        return result
    finally:
        await client.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--register-owner", action="store_true")
    args = parser.parse_args()
    try:
        result = asyncio.run(asyncio.wait_for(main(args.register_owner), timeout=12))
    except Exception:
        result = {"status": "unavailable"}
    print(json.dumps(result))
