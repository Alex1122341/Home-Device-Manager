"""Owner-only Windows session on loopback. No demo token or simulated seed."""

import asyncio
import os
import json
import socket
import sys
import tempfile
import threading
import webbrowser
from getpass import getpass
from pathlib import Path
import uvicorn
from onecontrol.core.api import create_app
from onecontrol.core.store import initialize
from onecontrol.core.tapo import automatic, known
from onecontrol.core.physical import Session
from .lan_demo import choose


def main():
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit("Use a private local terminal")
    interface = choose()
    if not interface:
        return
    rows, versions = asyncio.run(automatic(interface))
    allowed = known()
    registry = Path(os.environ["LOCALAPPDATA"]) / "HDM-Lab" / "enrolled.json"
    if registry.exists():
        allowed.update((m, mac) for m, mac in json.loads(registry.read_text()))
    login = None
    for _, m, mac, blocked in rows:
        print(m, mac[-5:], "TPAP" if blocked else "discovered")
        if (m, mac) not in allowed:
            confirm = input(
                "New device. Verify in Tapo and type full MAC to enroll locally, or Enter to skip: "
            )
            if confirm.strip().upper().replace(":", "-") == mac:
                allowed.add((m, mac))
                registry.parent.mkdir(parents=True, exist_ok=True)
                tmpfile = registry.with_suffix(".new")
                tmpfile.write_text(json.dumps(sorted(allowed)))
                tmpfile.replace(registry)
    if any(
        m == "KP125M" and (m, mac) in allowed and not blocked
        for _, m, mac, blocked in rows
    ):
        email = input(
            "TP-Link email for enrolled plugs only (Enter skips login): "
        ).strip()
        if email:
            password = getpass("TP-Link password (memory only): ")
            if password:
                login = (email, password)
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        path = Path(tmp) / "session.sqlite"
        token = initialize(path)
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/?live"
        print(
            "One-hour hardware session. Enter local Owner token in browser:",
            token,
            flush=True,
        )
        threading.Timer(1, webbrowser.open, args=(url,)).start()
        app = create_app(
            path, physical=Session(rows, allowed, login, versions=versions)
        )
        uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False)).run(
            sockets=[sock]
        )


if __name__ == "__main__":
    main()
