"""Session-scoped, owner-only hardware. No arbitrary device addresses from HTTP."""

import asyncio
import secrets
import time
import math
import re
import json
from .tapo import matches
from .store import transaction, digest


def measure(device):
    energy = device.modules.get("Energy")
    result = {"power": device.is_on}
    for key, attr in (
        ("watts", "current_consumption"),
        ("today", "consumption_today"),
        ("month", "consumption_this_month"),
    ):
        try:
            value = getattr(energy, attr, None)
        except (ValueError, KeyError, NotImplementedError):
            value = None
        result[key] = (
            value if type(value) in (float, int) and math.isfinite(value) else None
        )
    return result


async def plug(row, login, desired):
    from kasa import Discover

    host, model, mac, blocked = row
    if model != "KP125M" or blocked or not login:
        raise ValueError()
    matched = False

    def seen(packet):
        nonlocal matched
        matched = matches(packet, host, model, mac)

    d = await Discover.discover_single(
        host,
        username=login[0],
        password=login[1],
        on_discovered_raw=seen,
        discovery_timeout=2,
    )
    if not d:
        raise ValueError()
    try:
        if not matched:
            raise ValueError()
        await d.update()
        if d.mac.replace(":", "-").upper() != mac or d.model.split("(")[0] != model:
            raise ValueError()
        return await operate(d, desired)
    finally:
        await d.disconnect()


async def operate(d, desired):
    if desired is not None and d.is_on is not desired:
        if desired:
            await d.turn_on()
        else:
            await d.turn_off()
        await asyncio.sleep(1)
        await d.update()
    return measure(d)


class Session:
    def __init__(self, rows, known, login=None, reader=plug, versions=None):
        self.versions = versions or {}
        self.rows = {secrets.token_hex(8): row for row in rows}
        self.known = known
        self.login = login
        self.reader = reader
        self.seen = {}
        self.tickets = {}
        self.samples = {}
        self.until = time.monotonic() + 3600

    def reason(self, row):
        host, m, mac, blocked = row
        if (m, mac) not in self.known:
            return "新发现 · 尚未登记"
        if m != "KP125M":
            return "摄像头 · " + self.versions.get(mac, "版本未知") + " · 未读取视频"
        if blocked:
            return "TPAP · 暂不兼容"
        if not self.login:
            return "未登录 · 只读发现"
        if time.monotonic() > self.until:
            return "会话已到期"
        return ""

    def inventory(self):
        return [
            dict(
                id=k,
                model=m,
                suffix=mac[-5:],
                reason=self.reason(r),
                history=self.samples.get(k, []),
            )
            for k, r in self.rows.items()
            for _, m, mac, _ in [r]
        ]

    def execute(self, b):
        k = b.get("id")
        if not isinstance(k, str) or k not in self.rows or self.reason(self.rows[k]):
            return {"status": "denied"}
        cid = b.get("request")
        if not isinstance(cid, str) or not re.fullmatch("[a-zA-Z0-9-]{1,64}", cid):
            return {"status": "invalid"}
        write = "power" in b
        if set(b) != (
            {"id", "request", "power", "ticket"} if write else {"id", "request"}
        ) or (write and type(b["power"]) is not bool):
            return {"status": "invalid"}
        if cid in self.seen:
            old, result = self.seen[cid]
            return {
                "status": "duplicate" if old == b else "conflict",
                "previous": result["status"] if old == b else None,
            }
        if write:
            ticket = self.tickets.get(k)
            if (
                not ticket
                or ticket[0] != b["ticket"]
                or ticket[1] < time.monotonic()
                or ticket[2] is not b["power"]
            ):
                return {"status": "denied"}
        self.tickets.pop(k, None)
        result = {"status": "unconfirmed"}
        self.seen[cid] = (b, result)
        try:
            values = asyncio.run(
                asyncio.wait_for(
                    self.reader(self.rows[k], self.login, b.get("power")), 15
                )
            )
            if type(values["power"]) is not bool:
                return result
            values["at"] = int(time.time())
            self.samples[k] = (self.samples.get(k, []) + [values])[-120:]
            result.update(values)
            if not write or values["power"] is b["power"]:
                result["status"] = "verified"
            if not write:
                token = secrets.token_urlsafe(24)
                self.tickets[k] = (token, time.monotonic() + 30, not values["power"])
                result["ticket"] = token
        except TimeoutError:
            result["status"] = "timeout"
        except Exception:
            pass
        return result


def install(app, path, session):
    from fastapi import Request
    from fastapi.responses import JSONResponse

    @app.post("/physical")
    def physical(request: Request, body: dict):
        auth = request.headers.get("authorization", "")
        with transaction(path) as db:
            if (
                not auth.startswith("Bearer ")
                or request.headers.get("X-OneControl-Client") == "agent"
                or not db.execute(
                    "SELECT 1 FROM identities WHERE name='owner' AND digest=?",
                    (digest(auth[7:]),),
                ).fetchone()
            ):
                return JSONResponse({"status": "denied"}, 403)
            if not body:
                result = {"items": session.inventory()}
            else:
                result = session.execute(body)
                if isinstance(body.get("id"), str) and body["id"] in session.rows:
                    detail = {
                        "capability": "physical power",
                        "action": "set" if "power" in body else "get",
                    }
                    if type(body.get("power")) is bool:
                        detail["value"] = body["power"]
                    if "power" in result:
                        detail["observed"] = result["power"]
                    db.execute(
                        "INSERT INTO events(actor,operation,outcome,detail) VALUES('owner',?,?,?)",
                        (
                            "KP125M " + session.rows[body["id"]][2][-5:],
                            result["status"],
                            json.dumps(detail),
                        ),
                    )
        return JSONResponse(
            dict(result, simulation=False), headers={"Cache-Control": "no-store"}
        )
