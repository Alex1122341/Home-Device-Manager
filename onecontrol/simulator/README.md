# OneControl 0.0.2 · offline household

From the repository root use Node 24.24.0 and install locked dependencies with
`npm ci --ignore-scripts` (add `--offline` with a populated cache).
Run `npm run test:simulator`. All SIM cases are synthetic. No radios, discovery packets,
cloud lookups, household secrets or AI providers are involved.

| Endpoint | Source | Expected evidence |
| --- | --- | --- |
| tv-1 | devices.json | volume 20 → 40, power unchanged |
| light-1 | devices.json + unknown.json | match Unknown-L42, brightness 30 → 80, restart → 80, reauthorize → 0 |
| computer-1 | devices.json | read-only uptime 111 seconds |
| buds-1 | volume-only profile in home.mjs + onboarding.json | BLE bridge echoes message and command IDs, volume 20 → 40 |
| opaque-1 | unsupported profile in home.mjs | discoverable, cannot join or dispatch |

Fixtures live in ../fixtures. The sensor-free BLE example uses earbuds and the
existing volume contract. Endpoint.state returns a copy. Discovery represents a
setup advertisement before joining the simulated target network. The demo PIN
is a constant test input. Each endpoint has one replaceable action grant.

The harness stages writes until independent readback and rejects stale commits.
Injected faults use immediate outcomes instead of timers. A simulated lost reply
discards the staged write. Real devices could already have changed and would
need reconciliation. Restart rebuilds a new endpoint from a serialized snapshot
in memory, retaining pairing and rechecking the saved mapping, dropping grants.
No persistent database or actual process restart is claimed.

See ../../test/simulator.test.mjs for lifecycle, negative cases and before/after
assertions. No result establishes compatibility with a physical product.
