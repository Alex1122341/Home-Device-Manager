# OneControl acceptance

## 0.0.1 Foundation

Run `npm ci --ignore-scripts` once using Node 24.24.0, then `npm run test:contracts`. Full regression uses `npm test`. Record exact commit, totals and CI separately from version promotion.

| ID | Check |
| --- | --- |
| 001-A | onecontrol/contracts, drivers, fixtures and root test run. web, firmware, integrations and deployment are placeholders. |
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

## 0.0.3 Core

See [setup and HTTP example](../onecontrol/core/README.md). Run `python -m unittest onecontrol.core.test_api onecontrol.core.test_restart -v` after installing locked dependencies.

- 003-A Initialize SQLite, verify single-owner setup, register TV and read capabilities and events.
- 003-B Grant helper TV volume set, verify 20 to 42 and check persisted status.
- 003-C Reject missing identity, wrong scope, revoked grants, invalid commands and unapproved power writes.
- 003-D Verify concurrent deduplication, conflicts, simulated timeouts, offline state and a second server process.
- 003-E Confirm loopback listener, host filtering and absence of raw credentials in database and events.

## 0.0.4 Discovery and Connect

See [protocol choices and checks](discovery.md). 004-A requires a real authorized observation and repeat run. CI covers synthetic deduplication and unmanaged state (004-B), simulated onboarding (004-C), cancellation and denial (004-D). Protocol feasibility notes cover 004-E. Passing CI alone does not certify 004-A.

## OneControl prototype gates

The historical sections above define the earlier milestones. The [candidate matrix](../STATUS.md) records evidence and gaps. Automated success does not replace physical verification.

| Stage | Required evidence |
| --- | --- |
| 005 | Eligible driver, exact/candidate/unsupported distinction, two real categories with before/after evidence, fresh authorized network join, mismatch rejection and compatibility notes |
| 006 | Owner UI, real and simulated controls, cancel and fallback, scoped permissions and audit, responsive keyboard and stale-state handling |
| 007 | Both actual clients using separate stdio identities, bounded tool access, real readback, revocation, spoof and error tests |
| 008 | Board build/flash, authenticated peer, radio target, reconnect and replay behavior, power, RAM and update evidence |
| 009 | Three controlled categories including MCU, same Core across clients, recovery, license and trust review, network-independent operation |
| 010 | Clean install, real repeat discovery, onboarding, three physical controls, both real clients, reliability, reproducible package and sign-off |

Hardware gaps remain open until physical evidence is available. A release tag represents verification of the complete set. This branch delivers an untagged software candidate.
