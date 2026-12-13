# Architecture decisions and trust boundaries

1. From 0.0.3 FastAPI on Python 3.12 owns Core HTTP and SQLite. Keep the existing Node 24.24.0 SDK, Ajv validation and simulator in a fixed subprocess to avoid rewriting device semantics. See onecontrol/core/requirements.txt for pinned packages. JSON Schema draft 7 contracts version independently of the Apple package. A breaking change gets a new version. Validate the named definition at each boundary.
2. Core owns identity, device registry, command policy and audit. Web and MCP are clients. Drivers translate capabilities. An optional Home Assistant adapter can supply integrations. Network join, pairing, authorization and verified effects are separate events.
3. Fixtures use memory and JSON. Use SQLite for single-host persistence and transactional migrations. Store secrets in platform credential storage. Keep household data local by default.
4. Use supported platform APIs. Record source, version and license before redistributing any driver. Public availability alone does not permit redistribution. Unknown licenses block distribution. No project license is granted by these plans.

## SDK v1
A driver exposes manifest, async execute(command) and async read(capability). Get reads state. Set dispatches a typed value then reads independently. Power is boolean, volume and brightness are integers 0–100, uptime is nonnegative seconds and read-only. Match device, command, capability and observed value. Only matched readback is verified. Failed results carry unsupported, denied, timeout, mismatch or unavailable. Invalid contracts throw before dispatch. The SDK describes authorization. Core enforces grants before dispatch and cached replies.

Host sends Envelope v1 with nodeId, messageId, direction host-to-mcu and Command. A reply carries mcu-to-host and Result with the same correlation IDs. Future transport must authenticate nodes, expire requests and reject replay.

## Threat model
LAN announcements can lie. Driver manifests and model output are untrusted data. The offline mapper accepts a fixed vocabulary and emits candidate controls only. Never execute generated text. Later isolate code, restrict network and filesystem scope, verify signatures and retain last-known-good packages. Redact logs and keep credentials away from AI. Require explicit grants for real actions. A queued command or stale state cannot establish success.

## 0.1.0 candidate review

The local dashboard and stdio clients call the same loopback Core. Identities are derived from random bearer tokens, not tool arguments. Active grants bind identity, device, action and capability. Expiry and revocation are evaluated before cached replies. The prototype serializes simulated writes. A bearer credential or local filesystem compromise remains a risk. There is no production secret manager, browser auto-lock, full request rate limiting, tamper-evident event store or general driver sandbox. Keep the machine and listener private. The firmware harness is separate and not a general agent tool.

Only fixed simulator code and the explicit paired-USB helper run. Driver trials use allowlisted data fields. No network-fetched code runs. Model responses can suggest a curated document and cannot authorize actions. Do not equate cached inventory with a fresh observation. A real timeout requires reconciliation.

Direct package metadata reviewed locally includes FastAPI, Pydantic and MCP (MIT), Uvicorn (BSD-3-Clause), HTTPX and pySerial (BSD), Ajv (MIT) and zeroconf (LGPL-2.1-or-later). Install dependencies separately from the linked manifests. Review transitive packages, optional pymobiledevice3, firmware and redistribution terms before shipping. This is not a full dependency or security audit.
