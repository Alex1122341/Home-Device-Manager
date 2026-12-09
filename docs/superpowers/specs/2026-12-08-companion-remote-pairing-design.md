# HDM Companion remote pairing

## Outcome

An owner can pair HDM Companion on an iPhone with HDM Server on ZJ over cellular data or another Wi-Fi network. The phone connects to a trusted HTTPS address without a VPN. GitHub Actions compiles the unsigned iOS build for the existing signing and installation workflow.

## Approaches

- **A trusted HTTPS reverse proxy.** The selected client connection works without requiring a VPN. Use a temporary endpoint for external acceptance or a configured domain for a lasting endpoint. The hosting decision is independent of the pairing protocol.
- **Tailscale Serve with GitHub sign-in.** A private network adds access controls and requires enrolling the phone. The owner later requested a direct connection without mandatory VPN use.
- **GitHub Codespaces.** A forwarded development port can host a temporary demonstration. Keeping ZJ as the server requires a separate network path, and an idle Codespace can stop.

## Pairing flow

1. On ZJ, the owner creates a short-lived, single-use pairing code for the device. The local operator can view pairings and revoke a device from ZJ.
2. In HDM Companion, the owner enters the server's HTTPS address and the pairing code, then taps Pair. The service atomically exchanges the valid code for a scoped device credential. The phone stores the credential in Keychain, and the service persists only its hash and the minimal pairing record.
3. Companion displays and can manually verify connection status. Revocation makes the prior credential unusable. The owner can initiate revocation from the phone or from ZJ.

## Service boundaries

The HTTPS reverse proxy forwards only the Companion API on a separate loopback port. The existing dashboard, USB and Wi-Fi inventory, and command simulation stay bound to the current local dashboard. Enrollment requires a short-lived high-entropy code generated on ZJ. A paired device uses its own credential for every authenticated request.

The first milestone handles pairing, verification, and revocation. Device reports, notifications, background collection, and system-level commands are outside its scope. Use the current public repository for application source and unsigned CI artifacts. Keep runtime credentials, pairing codes, deployment addresses, and real device records out of the repository.

## Acceptance

- An expired, redeemed, or invalid code cannot create a pairing. Simultaneous redemption can succeed once.
- A paired phone can authenticate against its pairing. A revoked credential remains invalid across server restarts.
- The Companion listener has no route to the dashboard or device inventory. Existing tests continue to pass.
- GitHub Actions compiles the updated app. After installing it through the existing signing flow, the owner verifies pairing and status on the iPhone with Wi-Fi off and without a VPN.
