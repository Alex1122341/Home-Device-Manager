# Local Wi-Fi connection
> HDM Apple inventory track. This guide covers a specific connection path. The [OneControl roadmap](roadmap.md) tracks cross-brand control separately. Device visibility alone does not grant control.


This feature reads only the previously trusted and explicitly registered owner iPhone. It is independent of Internet MDM and never falls back to USB.

1. With the owner's iPhone connected via USB and trusted, install the USB bridge according to docs/paired-usb.md.
2. Run `npm run wifi:register` locally. It accepts exactly one USB iPhone, verifies existing trust and stores a SHA-256 fingerprint under ignored data/. It never replaces an existing registration. To revoke, remove that local fingerprint and disable Wi-Fi sync in Apple Devices.
3. In Apple Devices, select the phone, General, enable "Show this iPhone when on Wi-Fi", review sync settings (leave automatic content syncing off unless desired) and Apply. Follow Apple's instructions at https://support.apple.com/guide/devices-windows/sync-content-over-wi-fi-mchl388b22c3/windows.
4. With the phone and computer on the same local network, disconnect the USB cable and select Read iPhone over Wi-Fi in HDM. Only a network transport with the registered fingerprint and existing pairing can return data.
5. Acceptance requires a successful actual Wi-Fi query with USB physically disconnected. Synthetic tests, USB pairing and a registered fingerprint do not establish Wi-Fi connectivity.

Do not expose the Apple device service, dashboard, or pairing records publicly. No polling, automatic pairing, new trust grants, app installation or device modifications are performed. Internet MDM remains a separate milestone.
