import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock
from fastapi.testclient import TestClient
from .api import create_app, dispatch
from .store import initialize, migrate

TV = {"deviceId": "tv-1"}
SCOPE = {**TV, "agent": "helper", "capability": "volume", "action": "set"}
CMD = {
    **TV,
    "version": 1,
    "commandId": "demo-1",
    "capability": "volume",
    "action": "set",
    "value": 42,
}


def headers(token):
    return {"Authorization": "Bearer " + token} if token else {}


class CoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "home.sqlite"
        self.owner = initialize(self.path)
        self.worker = Mock(side_effect=dispatch)
        self.restart()
        self.agent = self.post("agents", {"agent": "helper"}, 201)["token"]
        self.post("register", TV, 201)
        self.worker.reset_mock()

    def restart(self):
        self.client = TestClient(
            create_app(self.path, self.worker), base_url="http://127.0.0.1"
        )
        self.addCleanup(self.client.close)

    def post(self, op, data, code=200, token=None):
        response = self.client.post(
            "/" + op, json=data, headers=headers(self.owner if token is None else token)
        )
        self.assertEqual(response.status_code, code)
        self.assertTrue(response.json()["simulation"])
        return response.json()

    def get(self, path):
        response = self.client.get("/" + path, headers=headers(self.owner))
        self.assertEqual(response.status_code, 200)
        return response.json()

    def volume(self):
        return self.get("devices/tv-1/status")["capabilities"][0]["value"]

    def test_migration_registry(self):
        migrate(self.path)
        with self.assertRaises(RuntimeError):
            initialize(self.path)
        self.assertEqual(self.get("devices")["devices"], ["tv-1"])
        self.assertEqual(
            self.get("devices/tv-1/capabilities")["capabilities"][0]["name"], "volume"
        )
        self.post("register", TV, 409)
        self.post("register", {"deviceId": "opaque-1"}, 422)
        self.assertEqual(self.get("devices")["devices"], ["tv-1"])

    def test_grant_restart_readback_revoke(self):
        self.post("commands", CMD, 403, self.agent)
        self.post("grant", SCOPE)
        self.restart()
        result = self.post("commands", CMD, 200, self.agent)["result"]
        self.assertEqual(result["observed"]["value"], 42)
        self.restart()
        self.assertEqual(self.volume(), 42)
        self.assertEqual(
            self.post("commands", CMD, 200, self.agent)["status"], "replayed"
        )
        self.post("revoke", SCOPE)
        self.restart()
        self.post("commands", CMD, 403, self.agent)
        self.assertEqual(self.worker.call_count, 1)

    def test_scope_and_validation(self):
        self.post("grant", SCOPE)
        for token in ("", "bad"):
            self.post("commands", CMD, 401, token)
        for op in ("agents", "register", "connectivity", "grant", "approve", "revoke"):
            self.post(op, SCOPE, 403, self.agent)
        self.assertEqual(
            self.client.get("/events", headers=headers(self.agent)).status_code, 403
        )
        for patch in [
            {"value": 101},
            {"value": True},
            {"value": -1},
            {"value": "10"},
            {"version": 2},
            {"capability": "brightness"},
            {"action": "erase"},
            {"principal": "owner"},
        ]:
            self.post("commands", CMD | patch, 422, self.agent)
        self.post(
            "commands", CMD | {"capability": "power", "value": False}, 403, self.agent
        )
        self.assertEqual(self.volume(), 20)
        self.worker.assert_not_called()

    def test_exact_power_approval(self):
        scope = SCOPE | {"capability": "power"}
        cmd = CMD | {"capability": "power", "value": False}
        self.post("grant", scope)
        self.post("commands", cmd, 403, self.agent)
        self.post("approve", cmd | {"agent": "helper"})
        self.post("commands", cmd | {"value": True}, 403, self.agent)
        self.post("commands", cmd, 200, self.agent)
        self.post("commands", cmd | {"commandId": "next"}, 403, self.agent)
        self.assertEqual(self.worker.call_count, 1)

    def test_concurrent_retries(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(
                pool.map(lambda _: self.post("commands", CMD)["status"], range(3))
            )
        self.assertCountEqual(results, ["verified", "replayed", "replayed"])
        self.post("commands", CMD | {"value": 33}, 409)
        self.assertEqual(self.worker.call_count, 1)

    def test_timeout_and_offline(self):
        self.post("connectivity", TV | {"online": False})
        self.restart()
        self.post("commands", CMD, 503)
        self.worker.assert_not_called()
        self.post("connectivity", TV | {"online": True})
        self.worker.side_effect = lambda *args: {"status": "timeout"}
        self.post("commands", CMD, 504)
        self.post("commands", CMD, 504)
        self.assertEqual(self.worker.call_count, 1)
        self.assertEqual(self.volume(), 20)

    def test_no_false_success(self):
        self.worker.side_effect = lambda *args: {
            "status": "verified",
            "simulation": True,
        }
        self.post("commands", CMD, 502)
        self.assertEqual(self.volume(), 20)

    def test_audit_redaction_and_host(self):
        self.post("commands", CMD, 403, self.agent)
        self.post("commands", CMD)
        events = self.get("events")["events"]
        self.assertEqual([e["outcome"] for e in events[:2]], ["verified", "denied"])
        for token in (self.owner, self.agent):
            self.assertNotIn(token, str(events))
            self.assertNotIn(token.encode(), self.path.read_bytes())
        self.assertEqual(
            self.client.get("/devices", headers={"host": "other.example"}).status_code,
            400,
        )

    def test_read_only_computer(self):
        target = {"deviceId": "computer-1"}
        self.post("register", target, 201)
        self.post("grant", SCOPE | target | {"capability": "uptime"}, 422)
        cmd = CMD | target | {"action": "get", "capability": "uptime"}
        del cmd["value"]
        self.assertEqual(self.post("commands", cmd)["result"]["observed"]["value"], 111)
