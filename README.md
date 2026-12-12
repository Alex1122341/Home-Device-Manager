# HDM · Home Device Manager

HDM aims to manage household equipment across brands from one local dashboard. OneControl is the gateway inside HDM. Device discovery, setup, control and maintenance come first. Remote family assistance is optional.

**Two tracks.** The existing HDM 0.4.0 package runs the Apple inventory demo. OneControl 0.0.3 provides a [local FastAPI and SQLite Core](onecontrol/core/README.md) for simulated devices. Version 0.0.2 adds an [offline household simulator](onecontrol/simulator/README.md) on top of the 0.0.1 contracts. Run `npm run test:simulator` after installing dependencies. It does not install live drivers or call an AI provider.

## Start here
- [OneControl 0.0.4 discovery and Connect](docs/discovery.md) · opt-in LAN observations and simulated onboarding
- [Product roadmap](docs/roadmap.md) and [foundation acceptance](docs/ACCEPTANCE.md)
- [Architecture, driver interface and threat model](docs/architecture.md)
- Apple inventory via [USB detection](docs/iphone-connection.md), [trusted USB](docs/paired-usb.md) or [registered Wi-Fi](docs/wifi-connection.md)

Use Node 24.24.0. From a clean checkout run `npm ci --ignore-scripts`, then `npm test`. Run just the foundation with `npm run test:contracts`. Dependency installation requires npm access or a primed cache. Node tests use synthetic records. The Python restart test uses localhost and temporary credentials.

For the existing demo run `npm start` and open http://127.0.0.1:8080. Its in-memory Apple command queue simulates dispatch. Never commit credentials, device identifiers or household telemetry.

Local core, basic drivers, local API/MCP and automation are intended to stay free without device caps, mandatory cloud accounts or proprietary hardware. Optional hosted services, hardware and external models may cost extra.
