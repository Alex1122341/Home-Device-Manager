import tempfile
import unittest
import asyncio
from ipaddress import IPv4Network
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from .physical import Session, operate
from .tapo import select, versions
from .api import create_app
from .store import initialize

MAC = "02-00-00-00-00-01"
ROW = ("10.0.0.2", "KP125M", MAC, False)


class TestLive(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        path = Path(t.name) / "local.sqlite"
        self.h = {"Authorization": "Bearer " + initialize(path)}
        self.reader = AsyncMock(
            return_value={"watts": 2.5, "power": False, "today": 0.1, "month": 3}
        )
        self.session = Session(
            [ROW], {("KP125M", MAC)}, ("fixture", "fixture"), self.reader
        )
        self.c = TestClient(
            create_app(path, physical=self.session), base_url="http://localhost"
        )
        self.addCleanup(self.c.close)
        self.b = {"id": next(iter(self.session.rows)), "request": "r1"}

    def post(self, b):
        return self.c.post("/physical", headers=self.h, json=b).json()

    def test_write(self):
        self.assertEqual(self.c.post("/physical", json={}).status_code, 403)
        self.assertEqual(
            self.c.post(
                "/physical", headers={**self.h, "X-OneControl-Client": "agent"}, json={}
            ).status_code,
            403,
        )
        a = self.post(self.b)
        self.assertFalse(a["simulation"])
        self.assertEqual(a["watts"], 2.5)
        w = dict(self.b, request="w", ticket=a["ticket"], power=True)
        self.assertEqual(self.post(dict(w, power=False))["status"], "denied")
        self.reader.return_value = {"power": True}
        self.assertEqual(self.post(w)["status"], "verified")
        self.assertEqual(self.post(w)["status"], "duplicate")
        self.assertEqual(self.post(dict(w, request="second"))["status"], "denied")
        self.assertEqual(self.reader.await_count, 2)
        events = self.c.get("/events", headers=self.h).text
        for s in [MAC, a["ticket"], "fixture"]:
            self.assertNotIn(s, events)

    def test_timeout(self):
        self.reader.side_effect = TimeoutError
        self.assertEqual(self.post(self.b)["status"], "timeout")
        self.assertEqual(self.post(self.b)["status"], "duplicate")
        self.assertEqual(self.reader.await_count, 1)

    def test_blocked(self):
        for row in [
            (*ROW[:3], True),
            (ROW[0], "C200", MAC, False),
            (ROW[0], "KP125M", "new", False),
        ]:
            self.session.rows[self.b["id"]] = row
            self.assertEqual(self.post(self.b)["status"], "denied")
        self.reader.assert_not_awaited()

    def test_adapter(self):
        d = SimpleNamespace(
            is_on=False,
            modules={
                "Energy": SimpleNamespace(current_consumption=0, consumption_today=0.34)
            },
            turn_on=AsyncMock(),
            update=AsyncMock(),
        )
        d.update.side_effect = lambda: setattr(d, "is_on", True)
        with patch("asyncio.sleep", new_callable=AsyncMock):
            r = asyncio.run(operate(d, True))
        self.assertEqual(r, dict(power=True, watts=0, today=0.34, month=None))
        d.turn_on.assert_awaited_once()
        d.update.assert_awaited_once()

    def test_discovery(self):
        n = IPv4Network("10.0.0.0/24")

        def camera(ip):
            return {
                "meta": {"ip": ip},
                "discovery_response": {
                    "result": dict(
                        ip=ip,
                        device_model="C200",
                        mac=MAC,
                        hardware_version="3.0",
                        firmware_version="1.9.2 Build",
                    )
                },
            }

        a, b = camera("10.0.0.3"), camera("10.0.0.4")
        self.assertEqual(select([a, b], n), [])
        self.assertEqual(select([b, b], n)[0][0], "10.0.0.4")
        self.assertEqual(versions([b], n)[MAC], "硬件 3.0 · 固件 1.9.2")
        self.assertEqual(select([camera("10.1.1.5")], n), [])
