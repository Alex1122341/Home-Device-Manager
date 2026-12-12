# 0.0.4 · discovery and simulated Connect

Install [Core dependencies](../onecontrol/core/README.md). Network browsing is off by default. No listener is exposed to the LAN. On an authorized household network only, pass the IPv4 address assigned to the local home adapter to the following command. Do not pass a remote host.

```sh
python -m onecontrol.core.discovery --interface LOCAL_HOME_ADAPTER_IPV4 --repeat
```

The command browses a small allowlist of DNS-SD service types on that adapter and saves observations in Core SQLite. An optional --db selects a separate test file. A second pass should add zero rows for identical advertisements. Owner GET /candidates reads the default database. Names, addresses and raw TXT data are excluded. Model labels are untrusted and may be user-defined. Review before sharing. Candidate IDs use database-specific HMAC over service type plus advertised identifier or instance name. A renamed instance without a stable ID may appear new. Several services can belong to the same device. Last seen is not proof of presence, pairing or authorization. No SSDP, real commissioning or driver installation is included.

## Protocol triage

```sh
python -m onecontrol.core.research AndroidTV
python -m onecontrol.core.research AndroidTV --provider local --model qwen3.5:9b
```

Offline lookup is the default. A local Ollama model can match a standard service type against the curated document index. Optional cloud matching requires --provider cloud, --model, --allow-cloud and OPENAI_API_KEY. Only fixed protocol strings and reference URLs go into the prompt. Output is accepted only if it matches the known reference label. This is a document suggestion, no live web search, code generation or control.

## Connection options

- [BLE and SoftAP](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32/api-reference/provisioning/wifi_provisioning.html) need compatible device firmware. BLE needs a nearby radio. Joining a temporary access point can interrupt remote desktop access.
- [Matter](https://www.home-assistant.io/integrations/matter/) uses commissioning codes and a controller. Prefer an owned, resettable Matter over Wi-Fi test light for the first physical trial with phone-assisted commissioning. Thread adds a border router requirement.
- [DPP](https://source.android.com/docs/core/connect/wifi-easy-connect) uses bootstrapping information such as a QR code. Both the configurator and enrollee must support the required roles.

## Verification

Run npm test and python -m unittest onecontrol.core.test_api onecontrol.core.test_restart onecontrol.core.test_discovery -v. No default test browses physical devices. test/connect.test.mjs traces the virtual light through confirmation, provisioning, network verification, pairing and read-only authorization. Wrong credentials, identity changes, cancellation and timeouts discard the session. Record real service observations separately without hostnames, IP addresses or identifiers.
