# Home Device Manager (HDM)

A local-first personal Apple device management project. The first milestone is a safe, synthetic-device demo; the next is enrollment of a personally owned iPhone through Apple's supported MDM mechanisms.

No actual Apple device is managed by this initial commit. No personal information, device identifiers, credentials, or certificates belong in this public repository.

## Development principles

- Explicit, revocable device-owner consent.
- Local-only development; no public admin endpoint.
- Official Apple MDM enrollment and APNs; no bypassing enrollment, signing, or user consent.
- Separate command request, delivery, and device-reported result.
- No remote erase, hidden monitoring, or unattended screen control in the initial scope.
- Real device integration is gated on Apple MDM certificate eligibility, valid TLS, authentication, and tested unenrollment.

Official references:
- [Apple MDM overview](https://support.apple.com/guide/deployment/intro-to-device-management-depc0aadd3fe/web)
- [MDM Vendor CSR certificate](https://developer.apple.com/help/account/certificates/mdm-vendor-csr-signing-certificate)
- [FaceTime remote control](https://support.apple.com/guide/iphone/request-give-remote-control-a-facetime-call-iph5d70f34a3/ios)

## v0.2 candidate
On Windows, the dashboard reports physical iPhone detection without collecting serial numbers, UDIDs, phone names, or personal content. It does not claim pairing or enrollment. See [connection setup](docs/iphone-connection.md) for the separately gated NanoMDM read-only probe.
