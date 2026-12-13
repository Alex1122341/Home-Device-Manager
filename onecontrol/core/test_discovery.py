import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from .api import create_app
from .discovery import browse, record, candidates
from .store import initialize, migrate, transaction
from .research import advise

ROW = (
    "_googlecast._tcp.local.",
    "private-name",
    {b"id": b"private-id", b"md": b"Lab TV", b"other": b"secret"},
)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "home.sqlite"
        self.owner = {"Authorization": "Bearer " + initialize(self.path)}

    def test_repeat_and_restart(self):
        with transaction(self.path) as db:
            self.assertEqual(record(db, [ROW, ROW])["added"], 1)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)
        migrate(self.path)
        with transaction(self.path) as db:
            self.assertEqual(record(db, [(ROW[0], "renamed", ROW[2])])["added"], 0)
            self.assertEqual(len(candidates(db)), 1)
        for secret in (b"private-name", b"private-id", b"secret"):
            self.assertNotIn(secret, self.path.read_bytes())

    def test_unmanaged(self):
        with transaction(self.path) as db:
            record(db, [(ROW[0], "opaque", {})])
        with TestClient(create_app(self.path), base_url="http://localhost") as c:
            self.assertEqual(c.get("/candidates").status_code, 401)
            item = c.get("/candidates", headers=self.owner).json()["candidates"][0]
            self.assertFalse(item["managed"] or item["paired"])
            self.assertEqual(item["model"], "unreported")
            self.assertEqual(
                c.get("/devices", headers=self.owner).json()["devices"], []
            )
            self.assertEqual(
                c.post(
                    "/register",
                    headers=self.owner,
                    json={"deviceId": item["candidateId"]},
                ).status_code,
                422,
            )

    def test_bad_model_and_unknown_service(self):
        with transaction(self.path) as db:
            report = record(
                db,
                [("_other._tcp.local.", "x", {}), (ROW[0], "abc", {b"md": b"bad\r\n"})],
            )
            self.assertEqual(report["profiles"], [("Cast", "unreported")])

    def test_no_unscoped_browse(self):
        for ip in ["0.0.0.0", "127.0.0.1", "8.8.8.8"]:
            with self.assertRaises(ValueError):
                list(browse(ip))

    def test_local_advice_and_untrusted_output(self):
        def fake(label):
            def handler(req):
                self.assertEqual(req.url.host, "127.0.0.1")
                self.assertNotIn("authorization", req.headers)
                return httpx.Response(200, json={"message": {"content": label}})

            return httpx.MockTransport(handler)

        self.assertEqual(
            advise("Cast", "local", "demo", transport=fake("Cast"))["status"],
            "suggested",
        )
        self.assertEqual(
            advise("Cast", "local", "demo", transport=fake("run code"))["status"],
            "unconfirmed",
        )
        self.assertEqual(advise("unknown")["status"], "unsupported")

    def test_cloud_is_opt_in(self):
        with self.assertRaises(PermissionError):
            advise("Matter", "cloud", "demo")

        def handler(req):
            self.assertEqual(req.url.host, "api.openai.com")
            return httpx.Response(
                200, json={"choices": [{"message": {"content": "Matter"}}]}
            )

        with patch.dict("os.environ", OPENAI_API_KEY="fixture"):
            self.assertEqual(
                advise(
                    "Matter",
                    "cloud",
                    "demo",
                    consent=True,
                    transport=httpx.MockTransport(handler),
                )["status"],
                "suggested",
            )
