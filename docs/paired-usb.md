# Paired iPhone inventory
> HDM Apple inventory track. This guide covers a specific connection path. The [OneControl roadmap](roadmap.md) tracks cross-brand control separately. Device visibility alone does not grant control.


On Windows, install Apple Devices from Microsoft Store. Connect only the intended iPhone over USB, unlock it and approve Trust This Computer if prompted. Install Python 3.12 and uv, then from the HDM repository run:

```powershell
uv venv --python 3.12 data/usb-venv
uv pip install --python data/usb-venv/Scripts/python.exe --index-url https://pypi.org/simple -r requirements-usb.txt
npm test
npm start
```

Use the Read paired iPhone button. The bridge refuses to auto-pair or select from multiple devices. The only returned fields are hardware model, iOS version, build and battery level. Missing values are reported as unknown. No device identifiers, pairing records, phone contents or actual device responses are committed to GitHub. Preserve local pairing material and never share it.

This is a local USB-only read, not MDM enrollment, LAN discovery, OTA updating, or an app installation service. The management commands remain simulated. Real MDM remains gated on Apple authorization and secure enrollment. See docs/iphone-connection.md.
