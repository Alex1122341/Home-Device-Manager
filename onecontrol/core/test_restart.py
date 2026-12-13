"""Exercise real HTTP on loopback with two distinct Uvicorn processes."""

import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from pathlib import Path

import httpx

from .store import initialize
from .test_api import TV, SCOPE, CMD, headers


@contextmanager
def serve(home, client):
    process = subprocess.Popen(
        [sys.executable, "-m", "onecontrol.core.api", "serve"],
        env={
            **os.environ,
            "HOME": home,
            "USERPROFILE": home,
            "HDM_PORT": str(client.base_url.port),
        },
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Start failed. Check test listener.")
            try:
                if client.get("/devices").status_code == 401:
                    yield
                    return
            except httpx.ConnectError:
                pass
            time.sleep(0.05)
        raise RuntimeError("Server startup timeout")
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)


class RestartTest(unittest.TestCase):
    def test_loopback_restart(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with (
            tempfile.TemporaryDirectory() as home,
            httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=10, trust_env=False
            ) as client,
        ):
            owner = headers(initialize(Path(home) / ".onecontrol-dual" / "home.sqlite"))
            with serve(home, client):
                self.assertEqual(
                    client.post("/register", headers=owner, json=TV).status_code, 201
                )
                agent = headers(
                    client.post(
                        "/agents", headers=owner, json={"agent": "helper"}
                    ).json()["token"]
                )
                self.assertEqual(
                    client.post("/grant", headers=owner, json=SCOPE).status_code, 200
                )
                self.assertEqual(
                    client.post("/commands", headers=agent, json=CMD).json()["status"],
                    "verified",
                )
            with serve(home, client):
                state = client.get("/devices/tv-1/status", headers=owner).json()
                self.assertEqual(state["capabilities"][0]["value"], 42)
                self.assertEqual(
                    client.post("/commands", headers=agent, json=CMD).json()["status"],
                    "replayed",
                )
                self.assertEqual(
                    client.post("/revoke", headers=owner, json=SCOPE).status_code, 200
                )
                self.assertEqual(
                    client.post("/commands", headers=agent, json=CMD).status_code, 403
                )
