"""Read only allowlisted fields from exactly one already-trusted USB iPhone."""
import asyncio
import json

async def main():
    from pymobiledevice3 import usbmux
    from pymobiledevice3.lockdown import create_using_usbmux
    devices = [d for d in await usbmux.list_devices() if d.is_usb]
    if len(devices) != 1:
        return {"status": "single-usb-device-required"}
    client = await create_using_usbmux(serial=devices[0].serial, connection_type="USB", autopair=False, label="HDM read-only")
    try:
        if not client.paired:
            return {"status": "not-paired"}
        if await client.get_value(key="DeviceClass") != "iPhone":
            return {"status": "not-iphone"}
        result = {"status": "paired"}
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
    try:
        result = asyncio.run(asyncio.wait_for(main(), timeout=12))
    except Exception:
        result = {"status": "unavailable"}
    print(json.dumps(result))
