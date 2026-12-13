import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from onecontrol.core.api import create_app
from onecontrol.core.store import initialize, transaction
from onecontrol.core import diagnostics
from onecontrol.core.windows_check import standard_user
import subprocess


class Lab(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "local.sqlite"
        self.owner = {"Authorization": "Bearer " + initialize(self.path)}
        self.client = TestClient(create_app(self.path), base_url="http://localhost")
        self.addCleanup(self.client.close)
        self.token = self.post("agents", {"agent": "guest"})["token"]
        self.guest = {"Authorization": "Bearer " + self.token}
        self.access = {"task": "core", "allow": True, "agent": "guest", "ttl": 900}

    def post(self, route, data, status=None, guest=False):
        response = self.client.post(
            "/" + route, json=data, headers=self.guest if guest else self.owner
        )
        if status:
            self.assertEqual(response.status_code, status)
        return response.json()

    def events(self):
        return self.client.get("/events", headers=self.owner).text

    def test_reject_task_injection(self):
        with patch.object(diagnostics, "run") as run:
            self.post("diagnostic", {"task": "core"}, 403, True)
            self.post("diagnostic-access", self.access, 403, True)
            self.post("diagnostic-access", self.access, 200)
            for data in [
                {"task": "core", "path": "secret-test"},
                {"task": "core", "host": "other"},
                {"task": "unknown"},
                {"task": ["core"]},
                {"task": "core", "command": "extra"},
            ]:
                self.post("diagnostic", data, 422, True)
            self.post("diagnostic", {"task": "storage"}, 403, True)
            self.post("diagnostic-access", dict(self.access, allow=False), 200)
            self.post("diagnostic", {"task": "core"}, 403, True)
            run.assert_not_called()
        self.assertNotIn("secret-test", self.events())

    def test_deadline_and_privilege(self):
        self.post("diagnostic-access", self.access)
        with patch.object(diagnostics, "standard_user", return_value=False):
            self.post("diagnostic", {"task": "core"}, 403, True)
        with (
            patch.object(diagnostics, "standard_user", return_value=True),
            patch.object(
                subprocess, "run", side_effect=subprocess.TimeoutExpired("test", 4)
            ) as proc,
        ):
            self.post("diagnostic", {"task": "core"}, 504, True)
            self.assertFalse(proc.call_args.kwargs["shell"])
            self.assertEqual(proc.call_args.kwargs["timeout"], 4)
        self.assertNotIn(self.token, self.events())

    def test_pause_cancels_and_expiry(self):
        target = {"deviceId": "light-1"}
        self.post("register", target, 201)
        scope = dict(target, capability="power", action="set")
        cmd = dict(scope, version=1, commandId="p1", value=False)
        self.post("grant", dict(scope, agent="guest", ttl=900), 200)
        self.post("commands", cmd, 403, True)
        self.post("pause", {"paused": True}, 200)
        self.post("pause", {"paused": False}, 200)
        self.post("decision", {"agent": "guest", "id": "p1", "allow": True}, 409)
        self.post("commands", cmd, 403, True)
        with transaction(self.path) as db:
            db.execute("UPDATE pending SET until=0")
        self.post("decision", {"agent": "guest", "id": "p1", "allow": True}, 409)
        self.post("disable", {"agent": "guest"}, 200)
        self.assertEqual(self.post("commands", cmd, 403, True)["status"], "disabled")

    def test_session_reconnect(self):
        self.post("diagnostic-access", self.access)
        with transaction(self.path) as db:
            db.execute("UPDATE identities SET expires=0 WHERE name='guest'")
        self.post("diagnostic", {"task": "core"}, 403, True)

    @unittest.skipUnless(
        sys.platform == "win32" and os.getenv("HDM_WINDOWS_LAB") == "1",
        "isolated standard Windows bench only",
    )
    def test_windows_user(self):
        self.assertTrue(standard_user(), "Refuse elevated or unknown token")
        for task in ("core", "storage"):
            access = dict(self.access, task=task)
            self.post("diagnostic-access", access, 200)
            r = self.post("diagnostic", {"task": task}, 200, True)
            self.assertFalse(r["simulation"])
            self.assertIn("core" if task == "core" else "freeGiB", r["observation"])
            self.post("diagnostic-access", dict(access, allow=False), 200)
            self.post("diagnostic", {"task": task}, 403, True)
        self.assertNotIn("freeGiB", self.events())
        self.assertNotIn(self.token, self.events())


if __name__ == "__main__":
    unittest.main()
