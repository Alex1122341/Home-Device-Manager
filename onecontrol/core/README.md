# OneControl dual candidate · local Core

From the checkout root install Node 24.24.0 and Python 3.12. Use a private local account and terminal.

```sh
npm ci --ignore-scripts
python -m venv .venv
# POSIX
. .venv/bin/activate
# On Windows PowerShell use .venv\Scripts\Activate.ps1 instead
python -m pip install -r onecontrol/core/requirements.txt
python -m onecontrol.core.api init
python -m onecontrol.core.api serve
```

Init is a one-time local CLI operation. Save the randomly generated owner token in a password manager. The database at ~/.onecontrol-dual/home.sqlite stores only credential hashes. Init refuses a second owner. Keep the directory private. There is no token recovery. Never forward the listener, record terminal secrets or put tokens in URLs.

Use http://127.0.0.1:8876 and the Authorization header with Bearer followed by a space and the token. All responses describe simulations. The same origin serves the owner dashboard. From another terminal, run this Python example using the same virtual environment. It assumes a fresh database.

```python
from getpass import getpass
import httpx

owner = {"Authorization": "Bearer " + getpass("Owner token: ")}
with httpx.Client(base_url="http://127.0.0.1:8876", trust_env=False, timeout=10) as c:
    tv = {"deviceId": "tv-1"}
    scope = dict(tv, agent="helper", capability="volume", action="set")
    cmd = dict(
        tv, version=1, commandId="demo-1", capability="volume", action="set", value=42
    )
    c.post("/register", json=tv, headers=owner).raise_for_status()
    token = (
        c.post("/agents", json={"agent": "helper"}, headers=owner)
        .raise_for_status()
        .json()["token"]
    )
    helper = {"Authorization": "Bearer " + token}
    c.post("/grant", json=scope, headers=owner).raise_for_status()
    print(
        c.post("/commands", json=cmd, headers=helper).json()
    )  # verified, observed.value 42
    print(c.get("/devices/tv-1/status", headers=owner).json())
    c.post("/revoke", json=scope, headers=owner).raise_for_status()
    print(c.post("/commands", json=cmd, headers=helper).status_code)  # 403
```

Owner GET routes include /devices, /devices/{id}/capabilities, /devices/{id}/status and /events (latest 100). Register tv-1, light-1, computer-1 or buds-1. POST /connectivity with deviceId and boolean online to simulate a disconnect.

Agents can query GET /catalog and invoke POST /commands. New grants last up to 24 hours. A get grant and a set grant are independent. Agent power writes require the owner to POST /approve with the exact command plus agent. Each approval covers one fingerprint. Revoking any scope clears that agent's outstanding approvals. Authorization precedes receipt lookup. Reusing a command ID with a different payload returns 409. A timeout receipt remains a failure on retry. Use a new ID after checking state. Offline requests never dispatch.

## Reproduce

The restart test selects an ephemeral loopback port. Set HDM_PORT to run the CLI on an alternate port. Run `npm test`, then:

```sh
python -m unittest onecontrol.core.test_api onecontrol.core.test_restart -v
```

The restart test uses a temporary home, two Uvicorn processes and loopback HTTP. Other API tests inject timeout and incorrect readback. The SQL migration uses user_version 4. The worker runs only bundled simulator code in a short-lived Node child without HTTP credentials. This process boundary is not an OS sandbox for third-party drivers. SQLite serializes writes through dispatch for this small simulator. Real devices require durable in-flight recovery and reconciliation before external side effects.
