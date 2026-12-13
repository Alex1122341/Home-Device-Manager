"""Temporary simulation only. No persistent credentials or discovery."""

import os, socket, tempfile, threading, webbrowser
from pathlib import Path
import uvicorn
from onecontrol.core.api import create_app, dispatch
from onecontrol.core.store import initialize, transaction
import json

if __name__ == "__main__":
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
        sock.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:" + str(sock.getsockname()[1])
        print("Temporary simulation", url, flush=True)
        threading.Timer(1, webbrowser.open, args=(url + "/#demo=" + owner,)).start()
        uvicorn.Server(
            uvicorn.Config(create_app(path), access_log=False, proxy_headers=False)
        ).run(sockets=[sock])
