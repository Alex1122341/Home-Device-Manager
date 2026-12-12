# OneControl product roadmap

A household registers devices once, assigns rooms and owners, sees the latest observation and local/cloud dependency, and gets controls derived from verified capabilities. Later add purchase, warranty, update and repair history. A replacement device may reuse a rule only after checking its capabilities.

| Target | Evidence required |
| --- | --- |
| 0.0.1 Foundation | [Contracts, SDK and offline unknown-model adaptation](ACCEPTANCE.md) |
| 0.0.2 Simulator | Model timeouts, loss, rollback, onboarding, stale readings and restart. Replay generated mappings against simulated devices. |
| 0.0.3 Core | Local identity, SQLite, revocable per-action grants, audit, isolated adapter workers and immutable versions |
| 0.0.4 Discovery | Match authorized discovery records and guide simulated commissioning. Add local model research and opt-in cloud research against public sources. |
| 0.0.5 Drivers | Verify two real categories and one new network join. For a previously unseen model, find a licensed driver or generate a mapping from public documentation, test, install, verify readback and reuse after restart. |
| 0.0.6 Dashboard | Rooms, device passport, controls, connection guidance, last seen, maintenance and driver rollback |
| 0.0.7 Agents | Local MCP, separate Codex and Claude grants, verified actions and revocation |
| 0.0.8 Bridge | Test a paired ESP32 and real peripheral |
| 0.0.9 Integration | Recovery, security and cross-platform regression |
| 0.1.0 Prototype | Reproducible private installation, compatibility matrix and evidence |

## Adaptive driver strategy
Try installed drivers, then trusted registry packages, then standard protocol mappings. For unfamiliar models, research public specifications and licensed implementations. Prefer data mappings. Treat generated code as untrusted until isolated tests, review and signing. Report missing interfaces or hardware. Never infer authorization from a model match. Keep a rollback version. Cloud research receives only approved model metadata.

## Apple track
Keep the existing synthetic queue and trusted inventory readers separate. Evaluate [MDM eligibility](iphone-connection.md) independently. Verify enrollment, removal, push, check-in and results before managed updates or app deployment. Family screen assistance uses consent-based FaceTime.
