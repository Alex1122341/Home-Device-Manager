# HDM Companion — native iOS client

This is the first local-only SwiftUI companion prototype. It displays device class, system version, and battery level and lets the owner explicitly share a reviewed status report. It neither contacts an HDM server nor grants system-wide control. No background collection, account data, raw identifiers, or real device reports are included in the repository.

## Build

On macOS with Xcode and XcodeGen:

```sh
cd ios
xcodegen generate
open HDMCompanion.xcodeproj
```

Choose your own Apple development team and a unique bundle identifier in Signing & Capabilities. Connect your own test iPhone, approve any required developer-mode prompt, then run. A free Personal Team is suitable for testing, but provisioning expires after seven days. The unsigned CI artifact is a build output only, NOT an installable or distributable IPA.

Apple signing instructions: https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices

## First device acceptance (pending until signed install)

- Launch on an owner-approved iPhone running iOS 17 or later.
- Verify the system version, battery status and refresh action.
- Verify the share sheet can be cancelled and no report is uploaded automatically.
- Verify that the app accurately reports "Not paired" and "Not connected."
- Verify that closing the app does not trigger background data collection.

## Next milestone

1. Secure HTTPS HDM pairing with short-lived single-use enrollment code, owner-visible identity, revocation, scoped credentials in Keychain, and a clear consent flow.
2. Explicit foreground task inbox and allowlisted actions within the app (status reporting and support requests). Record only actual user-approved acknowledgements; no arbitrary code execution or device-wide commands.
3. Optional APNs notifications with owner consent; background execution is not guaranteed.
4. Separately obtain Apple MDM authorization and enrollment to manage OS updates and App Store deployment; do not treat installing the companion as enrollment.
5. For remote screen support use Apple FaceTime's supported, consent-based flow.

Never place signing certificates, provisioning profiles, Apple credentials, device IDs, pairing data, or signed personal builds in this public repository.
