# Owner iPhone connection — v0.2
> HDM Apple inventory track. This guide covers a specific connection path. The [OneControl roadmap](roadmap.md) tracks cross-brand control separately. Device visibility alone does not grant control.


## Physical connection
On Windows the dashboard scans for the Apple iPhone portable device using a fixed PowerShell query. It exposes only detected/absent/unavailable, Apple Devices package availability, and unknown trust status. It never reads identifiers, photos, files, backups, messages or pairing records. Apple Devices is the official Windows utility for USB/Wi-Fi sync and software updates; owner must approve Trust This Computer on the phone if prompted. USB detection is not proof of pairing or enrollment.

## Wireless MDM acceptance gate
1. Ask Apple Developer support whether your personal-use project can receive an MDM Vendor CSR signing certificate. Obtain a valid Apple MDM Push Certificate using Apple's supported procedure or select a legitimate service that supports your use case.
2. Deploy NanoMDM and SCEP/ACME with a trusted HTTPS endpoint and authenticated device identities, separate its management API on loopback, and protect private keys outside source control. Use dedicated storage and a short-lived single-use enrollment flow. Do not expose the HDM dashboard or NanoMDM admin API.
3. Enroll only the owner's test phone via a removable, owner-approved enrollment profile. Validate removal before enabling any modification command.
4. Verify actual TokenUpdate, APNs push, device check-in and command response independently. The standalone read-only probe is optional, not wired to the dashboard. After enrollment, set the local environment variables HDM_MDM_API_KEY and HDM_ENROLLMENT_ID without logging their values, then run `npm run mdm:probe -- --confirm-owner-device`. Only a non-sensitive DeviceInformation query can be queued. A push acceptance is not a device acknowledgement. Check real server and device records.
5. Add authenticated, authorized dashboard access, durable audit/command status, device response processing and revocation before enabling actual app or update requests. For managed App Store distribution, follow Apple licensing rules and obtain required approvals. Supervision may be needed for silent install and enforced updates. Do not reset the primary phone just to obtain supervision without explicit approval and backup.
6. Screen assistance remains a separate owner-approved Apple FaceTime workflow; MDM cannot silently control touch events or view the screen.

## References
- https://developer.apple.com/help/account/certificates/mdm-vendor-csr-signing-certificate
- https://support.apple.com/guide/deployment/intro-to-device-management-depc0aadd3fe/web
- https://github.com/micromdm/nanomdm/blob/main/docs/operations-guide.md
- https://developer.apple.com/documentation/devicemanagement/device-information-command
- https://support.apple.com/guide/devices-windows/update-the-software-on-your-apple-device-mchl0e5e3d56/windows
- https://support.apple.com/guide/deployment/distribute-managed-apps-dep575bfed86/web
- https://support.apple.com/guide/deployment/install-and-enforce-software-updates-depd30715cbb/web
