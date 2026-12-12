# OneControl 0.0.1 acceptance

Run `npm ci --ignore-scripts` once using Node 24.24.0, then `npm run test:contracts`. Full regression uses `npm test`. Record exact commit, totals and CI separately from version promotion.

| ID | Check |
| --- | --- |
| 001-A | onecontrol/contracts, drivers, fixtures and root test run. core, web, firmware, integrations and deployment are placeholders. |
| 001-B | contracts/v1/schema.json describes Device, Capability, Command, Result, DiscoveryCandidate, ConnectSession, Authorization, DriverManifest and HardwareNode. Validate TV, light, computer and onboarding fixtures. |
| 001-C | Exercise driver interface, command errors, matched readback and versioned Host/MCU envelopes. |
| 001-D | Reject malformed, missing, incompatible, out-of-range, unsupported and mismatched messages. |
| 001-E | Clean checkout and CI pass. See [ADRs and threats](architecture.md). |
| 001-F | Unknown model with documented standard fields yields a restricted candidate and control descriptors. Reject unsupported fields and executable payloads. Revalidate serialized candidate without AI. |

Only offline adaptation is in scope. No provider calls, real discovery, pairing, runtime permission enforcement, live installation, UI or release is implied.

## 0.0.2 simulator

Run `npm run test:simulator` after setup. [Scenario evidence and limits](../onecontrol/simulator/README.md).

- 002-A Five distinct profiles and a correlated mock MCU exchange.
- 002-B Discover, identify, provision, pair, grant, execute and verify state.
- 002-C Reject duplicates, identity conflicts, invalid operations and credentials. Exercise cancellation, lost packets, stale writes, timeout, offline recovery, revocation and profile replay.
- 002-D Repeat offline with synthetic inputs and no physical transport. Compare results excluding timing.
