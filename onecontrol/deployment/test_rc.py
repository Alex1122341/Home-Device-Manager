import asyncio, hashlib, hmac, json, os, secrets, socket, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from onecontrol.core.store import initialize, transaction
from onecontrol.core.api import create_app
from onecontrol.core.test_restart import serve
from onecontrol.core.profiles import LIGHT
from onecontrol.firmware.host import Bridge
from onecontrol.firmware.wire import Receiver, pack, mac
from onecontrol.integrations.agent import request


class Radio(unittest.TestCase):
    def setUp(self):
        self.key = secrets.token_bytes(32)
        self.effects = []
        self.rx = Receiver(self.key, "light", "0" * 32, self.apply)
        self.host = Bridge(self, self.key)

    def apply(self, op):
        if op != "get":
            self.effects.append(op)
        return self.effects[-1] if self.effects else "off"

    def write(self, raw):
        self.reply = self.rx.receive(raw.strip())

    def readline(self):
        return self.reply

    def test_wire(self):
        self.assertEqual(
            mac(self.key, b"x"),
            hmac.new(self.key, b"x", hashlib.sha256).hexdigest().encode(),
        )
        self.assertEqual(self.host.exchange("hello"), "alive")
        self.assertEqual(self.host.exchange("on"), "on")
        self.rx.receive(self.rx.cached[0])
        self.assertEqual(self.effects, ["on"])
        self.assertEqual(self.host.exchange("get"), "on")
        self.assertEqual(self.host.exchange("hello"), "alive")
        with self.assertRaises(ValueError):
            self.rx.receive(pack(self.key, "light", "0" * 32, 1, "off"))

    def test_loss_and_reboot(self):
        self.host.exchange("hello")
        with patch.object(self, "readline", return_value=b""):
            with self.assertRaises(TimeoutError):
                self.host.exchange("on")
        self.rx = Receiver(self.key, "light", "1" * 32, self.apply)
        with self.assertRaises(ValueError):
            self.host.exchange("on")
        self.host.exchange("hello")
        self.assertEqual(self.host.exchange("get"), "on")
        self.assertEqual(self.effects, ["on"])

    def test_wrong_peer(self):
        for frame in [
            b"bad",
            pack(bytes(32), "light", "0" * 32, 1, "on"),
            pack(self.key, "x", "0" * 32, 1, "on"),
            pack(self.key, "light", "1" * 32, 1, "on"),
            b"2" + pack(self.key, "light", "0" * 32, 1, "on")[1:],
        ]:
            with self.assertRaises(ValueError):
                self.rx.receive(frame)
        self.assertFalse(self.effects)


class RC(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name
        self.path = Path(self.home) / ".onecontrol-dual" / "home.sqlite"
        self.auth = {"Authorization": "Bearer " + initialize(self.path)}
        self.c = TestClient(
            create_app(self.path), base_url="http://localhost", headers=self.auth
        )
        self.addCleanup(self.c.close)
        self.target = {"deviceId": "light-1"}
        self.assertEqual(self.c.post("/register", json=self.target).status_code, 201)
        self.cmd = dict(
            self.target,
            version=1,
            commandId="one",
            action="set",
            capability="brightness",
            value=64,
        )

    def test_mapping_restart(self):
        mapping = dict(LIGHT, fields=["dimmerPercent", "switch"])
        self.assertEqual(
            self.c.post(
                "/install", json=dict(self.target, mapping=mapping)
            ).status_code,
            200,
        )
        with TestClient(
            create_app(self.path), base_url="http://localhost", headers=self.auth
        ) as c:
            self.assertEqual(
                c.get("/devices/light-1/status").json()["profile"], mapping
            )
            self.assertEqual(
                c.post("/commands", json=self.cmd).json()["result"]["observed"][
                    "value"
                ],
                64,
            )
            self.assertEqual(c.post("/rollback", json=self.target).status_code, 200)
            self.assertEqual(c.get("/devices/light-1/status").json()["profile"], LIGHT)
            self.assertEqual(
                c.post(
                    "/install",
                    json=dict(self.target, mapping=dict(mapping, script="x")),
                ).status_code,
                422,
            )

    def test_passport_offline_recovery(self):
        self.c.post(
            "/passport", json=dict(self.target, room="Room", maintenance="clean")
        )
        self.c.post("/connectivity", json=dict(self.target, online=False))
        self.assertEqual(self.c.post("/commands", json=self.cmd).status_code, 503)
        self.c.post("/connectivity", json=dict(self.target, online=True))
        self.assertEqual(self.c.post("/commands", json=self.cmd).status_code, 200)
        self.assertEqual(
            self.c.post("/commands", json=self.cmd).json()["status"], "replayed"
        )
        self.assertEqual(self.c.get("/devices/light-1/status").json()["room"], "Room")

    def test_expiry(self):
        token = self.c.post("/agents", json={"agent": "helper"}).json()["token"]
        self.c.post(
            "/grant",
            json=dict(
                self.target, agent="helper", action="set", capability="brightness"
            ),
        )
        with transaction(self.path) as db:
            db.execute("UPDATE grants SET expires=0")
        self.assertEqual(
            self.c.post(
                "/commands", headers={"Authorization": "Bearer " + token}, json=self.cmd
            ).status_code,
            403,
        )

    def test_timeout(self):
        with (
            patch.dict(os.environ, HDM_AGENT_TOKEN="test"),
            patch("httpx.Client.get", side_effect=httpx.ReadTimeout("timeout")),
        ):
            self.assertEqual(request("/catalog")["status"], "unavailable")

    def test_stdio(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with (
            httpx.Client(
                base_url="http://127.0.0.1:" + str(port), trust_env=False
            ) as c,
            serve(self.home, c),
        ):
            asyncio.run(self.exercise(port))

    async def exercise(self, port):
        for i, name in enumerate(["fixture-a", "fixture-b"]):
            token = self.c.post("/agents", json={"agent": name}).json()["token"]
            scope = dict(self.target, agent=name, action="set", capability="brightness")
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "onecontrol.integrations.agent"],
                env={"HDM_PORT": str(port), "HDM_AGENT_TOKEN": token},
            )
            async with (
                stdio_client(params) as streams,
                ClientSession(*streams) as client,
            ):
                await client.initialize()

                async def call(tool, args):
                    reply = await client.call_tool(tool, args)
                    self.assertNotIn(token, str(reply))
                    return reply.structuredContent or json.loads(reply.content[0].text)

                self.assertEqual((await call("list_devices", {}))["scopes"], [])
                self.c.post("/grant", json=scope)
                self.assertEqual(len((await call("list_devices", {}))["scopes"]), 1)
                cmd = dict(
                    device="light-1",
                    capability="brightness",
                    value=70 + i,
                    request_id="cmd",
                )
                self.assertEqual((await call("set_value", cmd))["status"], "verified")
                self.assertEqual(
                    self.c.get("/devices/light-1/status").json()["capabilities"][0][
                        "value"
                    ],
                    70 + i,
                )
                self.c.post("/revoke", json=scope)
                self.assertEqual((await call("set_value", cmd))["status"], "denied")
                forged = await client.call_tool(
                    "set_value", dict(cmd, actor="owner", request_id="spoof")
                )
                self.assertTrue(
                    forged.isError
                    or (forged.structuredContent or json.loads(forged.content[0].text))[
                        "status"
                    ]
                    == "denied"
                )
                self.assertTrue(
                    (
                        await client.call_tool(
                            "set_value", dict(cmd, actor="owner", value="bad")
                        )
                    ).isError
                )

    def test_scope_and_approval_reliability(self):
        auth = {
            "Authorization": "Bearer "
            + self.c.post("/agents", json={"agent": "test"}).json()["token"]
        }
        grant = dict(self.target, agent="test", action="set", capability="power")
        cmd = dict(self.cmd, capability="power", value=False)
        self.c.post("/grant", json=grant)
        for body in [
            cmd,
            dict(cmd, agent="owner"),
            dict(cmd, capability="invalid"),
            dict(cmd, value=2),
        ]:
            self.assertIn(
                self.c.post("/commands", headers=auth, json=body).status_code,
                (403, 422),
            )
        self.c.post("/approve", json=dict(cmd, agent="test"))
        self.assertEqual(
            self.c.post("/commands", headers=auth, json=cmd).status_code, 200
        )
        self.c.post("/revoke", json=grant)
        self.assertEqual(
            self.c.post("/commands", headers=auth, json=cmd).status_code, 403
        )
        self.assertNotIn(auth["Authorization"][7:], self.c.get("/events").text)
