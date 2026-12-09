# HDM Companion — native iOS client

HDM Companion is a SwiftUI app for viewing device status and pairing with an HDM server. The user initiates pairing, connection checks, and manual report sharing.

## FaceTime family assistance

Open **FaceTime 家庭协助**. Pick a family member's number or email using the iOS contact picker, or enter the FaceTime address manually. **拨打 FaceTime 视频** starts a regular FaceTime video call. The contact selection is used for the call on the device.

Both people need iOS or iPadOS 18 or later for remote control. The person receiving help shares their screen, approves the request in FaceTime, and can stop at any time. The support page contains steps for switching Dual SIM lines, downloading apps, and helping someone sign in or check iCloud Notes sync. Pause screen sharing while the account holder enters a password or verification code.

## Build

On macOS with Xcode and XcodeGen:

```sh
cd ios
xcodegen generate
open HDMCompanion.xcodeproj
```

Choose your own Apple development team and a unique bundle identifier in Signing & Capabilities. Connect your own test iPhone, approve any required developer-mode prompt, then run. A free Personal Team is suitable for testing, but provisioning expires after seven days. The unsigned CI artifact is a build output only, NOT an installable or distributable IPA.

Apple signing instructions: https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices

## Pair with HDM

Run these commands from the repository on the server with Node.js 22.13 or later.

```sh
node companion.mjs serve
```

For access away from home, point a trusted HTTPS reverse proxy at `http://127.0.0.1:8787`. This port serves the Companion pairing API. The dashboard and USB and Wi-Fi inventory stay on the local port 8080.

In a separate terminal, create a pairing code with the label you want to see on the iPhone.

```sh
node companion.mjs code "My iPhone"
```

In the app, open **HDM server**, enter the HTTPS origin and the code, and tap **Pair with HDM**. The code expires after 15 minutes or one use. Tap **Check connection** to verify that the server still recognizes the device. **Disconnect** revokes the phone's credential. If the endpoint is offline, **Forget on this iPhone** clears the phone's saved pairing. Use the server to revoke that credential. To inspect or revoke a pairing from the server, run:

```sh
node companion.mjs list
node companion.mjs revoke DEVICE_ID
```

The server stores hashes in the user's local `.hdm` directory (in Local AppData on Windows). Use `HDM_COMPANION_DB` to choose a different database path. The iPhone stores the credential in its device-only Keychain.

## First device acceptance

- Launch on an owner-approved iPhone running iOS 17 or later.
- Verify the system version, battery status and refresh action.
- Verify the share sheet can be cancelled and no report is uploaded automatically.
- Pair and verify the connection using cellular data through the HTTPS endpoint.
- Revoke the pairing from the server and verify that the phone prompts for a fresh code on its next check.
- Verify that closing the app does not trigger background data collection.

## Next milestone

1. Add a foreground inbox for status and support requests, with acknowledgements after the user acts.
2. Consider optional APNs notifications with owner consent.
3. Obtain Apple MDM authorization and enroll devices for system updates and App Store deployment.
4. Use the consent-based FaceTime workflow for screen assistance.

Never place signing certificates, provisioning profiles, Apple credentials, device IDs, pairing data, or signed personal builds in this public repository.
