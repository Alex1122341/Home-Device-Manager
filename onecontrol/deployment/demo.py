"""Temporary simulation with optional, explicit, read-only LAN discovery."""

import os, socket, tempfile, threading, webbrowser
from pathlib import Path
import uvicorn
from onecontrol.core.api import create_app, dispatch
from onecontrol.core.store import initialize, transaction
import json

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--lan", help="Private IPv4 address of an approved local interface"
    )
    parser.add_argument("--tapo", action="store_true")
    args = parser.parse_args()
    os.environ["HDM_DEMO"] = "1"
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        path = Path(tmp) / "demo.sqlite"
        owner = initialize(path)
        with transaction(path) as db:
            for device, room in [
                ("tv-1", "客厅"),
                ("light-1", "客厅"),
                ("computer-1", "书房"),
                ("buds-1", "随身"),
            ]:
                initial = dispatch(device)
                db.execute(
                    "INSERT INTO devices(id,room,state,last_seen) VALUES(?,?,?,CURRENT_TIMESTAMP)",
                    (device, room, json.dumps(initial["capabilities"])),
                )
            from onecontrol.core.profiles import LIGHT

            db.execute(
                "UPDATE devices SET profile=? WHERE id='light-1'", (json.dumps(LIGHT),)
            )
        if args.tapo:
            import asyncio
            from onecontrol.core.tapo import enrolled
            from onecontrol.core.discovery import record

            rows = asyncio.run(enrolled())
            with transaction(path) as db:
                record(db, rows)
        if args.lan:
            from onecontrol.core.discovery import observe, record

            print("Read-only local discovery in progress...", flush=True)
            rows = observe(args.lan)
            with transaction(path) as db:
                print(record(db, rows), flush=True)
        sock.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:" + str(sock.getsockname()[1])
        print("Temporary simulation", url, flush=True)
        threading.Timer(1, webbrowser.open, args=(url + "/#demo=" + owner,)).start()
        uvicorn.Server(
            uvicorn.Config(create_app(path), access_log=False, proxy_headers=False)
        ).run(sockets=[sock])
