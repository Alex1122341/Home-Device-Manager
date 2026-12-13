# Reproduce the 0.1.0 candidate

Use Node 24 and Python 3.12. Install from a clean source folder on a private machine. Setup downloads dependencies. No developer accounts or cloud credentials are required.

| Platform | Setup from repository root | Temporary demonstration |
| --- | --- | --- |
| Windows | onecontrol\deployment\setup.cmd | Double-click Demo.cmd |
| Linux | sh onecontrol/deployment/setup.sh | .venv/bin/python -m onecontrol.deployment.demo |

The demo opens a browser on an ephemeral loopback port and seeds four virtual devices. If the default browser does not open, stop the demo and use [persistent setup](../core/README.md). Stop with Ctrl+C. It does not modify the persistent household database. The temporary owner credential is valid only for this disposable instance.

For a persistent installation activate .venv, run python -m onecontrol.core.api init once in a private terminal, save the random owner credential, then run python -m onecontrol.core.api serve. Open http://127.0.0.1:8876 or set HDM_PORT to a free port beforehand. The default database is ~/.onecontrol-dual/home.sqlite. Back up the file with the service stopped before upgrading. Migration 003 adds room metadata, mappings and grant expiry, clears legacy power approvals and sets a 24-hour expiry for legacy grants. To revert, stop the process and restore the matching database backup and earlier source together.

## Acceptance commands

Activate .venv first. The focused checks start after the archived foundation, simulator and Core milestones.

```sh
node --test test/connect.test.mjs test/rc.test.mjs
python -m unittest onecontrol.core.test_discovery onecontrol.deployment.test_rc -v
python -m pip install playwright==1.62.0
python -m playwright install chromium
python -m onecontrol.deployment.browser
```

Alternatively set HDM_CHROME to the path of a compatible installed Chromium browser. The tests use loopback, temporary databases, subprocesses and simulated targets. The cloud research unit test uses a mock HTTP transport. To build the separate board modules see [firmware](../firmware/README.md). For local clients see [MCP](../integrations/README.md). For licensed, opt-in Apple inventory setup see [USB](../../docs/paired-usb.md). It uses its own Python environment. No real devices are needed for the demo.
