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
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 4)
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


class LocalServices(unittest.TestCase):
    def test_protocols(self):
        from .announcements import ssdp, video, SOAP, WSA, WSD

        msg = b"HTTP/1.1 200 OK\r\nST: urn:Belkin:device:controllee:1\r\nUSN: uuid:private-id::device\r\nLOCATION: http://invalid.test\r\n\r\n"
        packet = f'<Envelope xmlns="{SOAP}" xmlns:a="{WSA}" xmlns:d="{WSD}"><Header><a:RelatesTo>our-id</a:RelatesTo></Header><Body><d:ProbeMatches><d:ProbeMatch><a:EndpointReference><a:Address>urn:uuid:camera-id</a:Address></a:EndpointReference><d:Types>dn:NetworkVideoTransmitter</d:Types></d:ProbeMatch></d:ProbeMatches></Body></Envelope>'.encode()
        self.assertFalse(list(video(packet, "other")))
        self.assertFalse(list(video(b"<!DOCTYPE xml>" + packet, "our-id")))
        self.assertFalse(list(ssdp(msg.replace(b"controllee", b"other"))))
        rows = [
            *ssdp(msg),
            *video(packet, "our-id"),
            ("_hap._tcp.local.", "private-name", {b"ci": b"7"}),
            ("_hap._tcp.local.", "cam", {b"ci": b"17"}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.sqlite"
            initialize(path)
            with transaction(path) as db:
                self.assertEqual(record(db, rows)["added"], 4)
                self.assertEqual(record(db, rows)["added"], 0)
                items = candidates(db)
                self.assertEqual(
                    {i["protocol"] for i in items}, {"SSDP", "WS-Discovery", "mDNS"}
                )
                self.assertEqual(
                    {i["service"] for i in items},
                    {"WeMo switch", "HomeKit Outlet", "HomeKit Camera", "ONVIF video"},
                )
                self.assertFalse(any(i["managed"] or i["paired"] for i in items))
            for secret in (
                b"camera-id",
                b"private-id",
                b"private-name",
                b"invalid.test",
            ):
                self.assertNotIn(secret, path.read_bytes())

    def test_no_fallback(self):
        from .discovery import observe

        with patch("onecontrol.core.discovery.announcements") as send:
            with self.assertRaises(ValueError):
                observe("0.0.0.0")
            send.assert_not_called()


class TapoTests(unittest.TestCase):
    def test_matching(self):
        from .tapo import matches, validate
        from ipaddress import IPv4Network

        host = "10.0.0.3"
        mac = "02-00-00-00-00-01"
        row = [host, "KP125M", mac]
        networks = [IPv4Network("10.0.0.0/24")]
        validate([row], networks)
        for bad in [[row, row], [["10.0.0.255", *row[1:]]], [["10.1.0.3", *row[1:]]]]:
            with self.assertRaises(ValueError):
                validate(bad, networks)
        data = {"ip": host, "mac": mac, "device_model": "KP125M(US)"}
        pkt = {"meta": {"ip": host}, "discovery_response": {"result": data}}
        self.assertTrue(matches(pkt, *row))
        for field in data:
            with patch.dict(data, {field: "wrong"}):
                self.assertFalse(matches(pkt, *row))
