# MVP roadmap

## Phase 0 — local synthetic demo
Run with Node.js 22+: `npm test`, then `npm start`; open http://127.0.0.1:8080. No dependencies or device credentials. The queue is in memory and does not dispatch commands.

## Phase 1 — owner iPhone enrollment
Verify eligibility for Apple MDM push certificates and supported enrollment. Evaluate NanoMDM, TLS, APNs, certificate lifecycle and revocation. Add authentication, durable storage, authorization, and an audit trail before exposing any endpoint. Use a test device and validate removal of its management profile.

## Phase 2 — actual device information and command acknowledgements
Start with DeviceInformation. Verify APNs wake-up, device check-in and command response separately. Never label queued requests as successful.

## Phase 3 — updates and application management
Check supervision, app licensing and supported update management mechanisms. No remote erase or arbitrary IPA installation. Require explicit confirmation for update and application changes.

## Phase 4 — family and deployment
Obtain informed consent for each device. Separate household roles, keep data private, support revocation, and migrate to a dedicated server only after security testing. Screen assistance is via Apple-supported consent-based workflows, not unattended control.
