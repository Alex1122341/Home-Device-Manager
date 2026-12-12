"""Loopback-only OneControl simulated device API."""

import os
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .store import HERE, digest, initialize, issue, migrate, transaction


def dispatch(id, state=None, command=None):
    data = json.dumps(dict(id=id, state=state, command=command))
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in ("PATH", "SYSTEMROOT", "WINDIR")
    }
    try:
        proc = subprocess.run(
            ["node", str(HERE / "worker.mjs")],
            input=data,
            text=True,
            capture_output=True,
            check=True,
            timeout=5,
            env=env,
        )
        return json.loads(proc.stdout)
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except (OSError, subprocess.CalledProcessError, ValueError):
        return {"status": "unavailable"}


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", value
    )


def supported(fields, name, action):
    return any(
        c["name"] == name
        and (action == "get" or (action == "set" and c["access"] == "read-write"))
        for c in fields
    )


def fingerprint(cmd):
    return digest(json.dumps(cmd, sort_keys=True, allow_nan=False))


def valid_command(cmd):
    keys = {"version", "commandId", "deviceId", "action", "capability"}
    if (
        type(cmd.get("version")) is not int
        or cmd["version"] != 1
        or not valid_id(cmd.get("commandId"))
    ):
        return False
    if cmd.get("action") == "get":
        return set(cmd) == keys
    if cmd.get("action") != "set" or set(cmd) != keys | {"value"}:
        return False
    v = cmd["value"]
    return (
        type(v) is bool
        if cmd["capability"] == "power"
        else type(v) is int and 0 <= v <= 100
    )


def handle(db, actor, op, body, worker):
    target = body.get("deviceId")

    def finish(code, status, **extra):
        db.execute(
            "INSERT INTO events(actor,operation,device,outcome) VALUES(?,?,?,?)",
            (
                actor,
                op,
                target
                if valid_id(target)
                and db.execute("SELECT 1 FROM devices WHERE id=?", (target,)).fetchone()
                else None,
                status,
            ),
        )
        return JSONResponse(
            dict(simulation=True, status=status, **extra),
            status_code=code,
            headers={"Cache-Control": "no-store"},
        )

    if not actor:
        return finish(401, "unauthenticated")
    if actor != "owner" and op != "commands":
        return finish(403, "denied")
    if op == "candidates":
        from .discovery import candidates

        return JSONResponse(
            {"candidates": candidates(db)}, headers={"Cache-Control": "no-store"}
        )
    if op == "events":
        events = db.execute("SELECT * FROM events ORDER BY seq DESC LIMIT 100")
        return finish(
            200,
            "ok",
            events=[dict(zip([d[0] for d in events.description], r)) for r in events],
        )
    if op == "devices":
        return finish(
            200,
            "ok",
            devices=[r[0] for r in db.execute("SELECT id FROM devices ORDER BY id")],
        )
    if op == "agents":
        name = body.get("agent")
        if set(body) != {"agent"} or not valid_id(name):
            return finish(422, "invalid")
        if db.execute("SELECT 1 FROM identities WHERE name=?", (name,)).fetchone():
            return finish(409, "duplicate")
        return finish(201, "issued", token=issue(db, name))
    if not valid_id(target):
        return finish(422, "invalid")
    row = db.execute(
        "SELECT state,online FROM devices WHERE id=?", (target,)
    ).fetchone()
    if op == "register":
        if row:
            return finish(409, "duplicate")
        if set(body) != {"deviceId"}:
            return finish(422, "invalid")
        initial = worker(target)
        if initial["status"] != "paired":
            return finish(
                422 if initial["status"] == "unsupported" else 503, initial["status"]
            )
        db.execute(
            "INSERT INTO devices(id,state) VALUES(?,?)",
            (target, json.dumps(initial["capabilities"])),
        )
        return finish(201, "registered", capabilities=initial["capabilities"])
    if not row:
        return finish(404, "unknown-device")
    fields, online = json.loads(row[0]), bool(row[1])
    if op in ("status", "capabilities"):
        return finish(200, "ok", deviceId=target, online=online, capabilities=fields)
    if op == "connectivity":
        if set(body) != {"deviceId", "online"} or type(body["online"]) is not bool:
            return finish(422, "invalid")
        db.execute("UPDATE devices SET online=? WHERE id=?", (body["online"], target))
        return finish(200, "updated")

    agent = actor if op == "commands" else body.get("agent")
    if (
        not valid_id(agent)
        or not db.execute("SELECT 1 FROM identities WHERE name=?", (agent,)).fetchone()
    ):
        return finish(422, "unknown-agent")
    cap, action = body.get("capability"), body.get("action")
    if not supported(fields, cap, action):
        return finish(422, "unsupported")
    scope = (agent, target, cap, action)
    where = " WHERE agent=? AND device=? AND capability=? AND action=?"
    if op in ("grant", "revoke"):
        if agent == "owner" or set(body) != {
            "agent",
            "deviceId",
            "capability",
            "action",
        }:
            return finish(422, "invalid")
        if op == "grant":
            db.execute("INSERT OR IGNORE INTO grants VALUES(?,?,?,?)", scope)
            return finish(200, "granted")
        db.execute("DELETE FROM grants" + where, scope)
        db.execute("DELETE FROM approvals WHERE agent=?", (agent,))
        return finish(200, "revoked")

    cmd = dict(body)
    if op == "approve":
        cmd.pop("agent", None)
    if not valid_command(cmd):
        return finish(422, "invalid")
    if (
        agent != "owner"
        and not db.execute("SELECT 1 FROM grants" + where, scope).fetchone()
    ):
        return finish(403, "denied")
    fp, cid = fingerprint(cmd), cmd["commandId"]
    saved = db.execute(
        "SELECT fingerprint,code,result FROM receipts WHERE actor=? AND command=?",
        (agent, cid),
    ).fetchone()
    if saved:
        if saved[0] != fp or op == "approve":
            return finish(409, "conflict")
        return finish(saved[1], "replayed", result=json.loads(saved[2]))
    restricted = agent != "owner" and cap == "power" and action == "set"
    if op == "approve":
        if not restricted:
            return finish(422, "not-required")
        db.execute("INSERT OR IGNORE INTO approvals VALUES(?,?)", (agent, fp))
        return finish(200, "approved")
    if not online:
        return finish(503, "offline")
    if (
        restricted
        and not db.execute(
            "DELETE FROM approvals WHERE agent=? AND fingerprint=?", (agent, fp)
        ).rowcount
    ):
        return finish(403, "approval-required")

    reply = worker(target, fields, cmd)
    result = reply.get("result", {})
    observed = result.get("observed", {})
    expected = next(c.copy() for c in fields if c["name"] == cap)
    if action == "set":
        expected["value"] = cmd["value"]
    expected_fields = [expected if c["name"] == cap else c for c in fields]
    verified = (
        reply.get("simulation") is True
        and reply.get("status") == "verified"
        and result.get("status") == "verified"
        and result.get("commandId") == cid
        and result.get("deviceId") == target
        and observed == expected
        and reply.get("after") == expected_fields
    )
    if verified:
        db.execute(
            "UPDATE devices SET state=? WHERE id=?",
            (json.dumps(expected_fields), target),
        )
        code, status = 200, "verified"
    else:
        code, status = (
            (504, "timeout")
            if reply.get("status") == "timeout"
            else (502, "unverified")
        )
        result = dict(status="failed", error=status, commandId=cid)
    db.execute(
        "INSERT INTO receipts VALUES(?,?,?,?,?)",
        (actor, cid, fp, code, json.dumps(result)),
    )
    return finish(code, status, result=result)


def create_app(path, worker=dispatch):
    migrate(path)
    app = FastAPI(openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"status": "invalid", "simulation": True}, status_code=422)

    def call(req, op, body):
        auth = req.headers.get("authorization", "")
        with transaction(path) as db:
            user = (
                db.execute(
                    "SELECT name FROM identities WHERE digest=?", (digest(auth[7:]),)
                ).fetchone()
                if auth.startswith("Bearer ")
                else None
            )
            return handle(db, user[0] if user else None, op, body, worker)

    @app.get("/devices")
    @app.get("/candidates")
    @app.get("/events")
    def listing(request: Request):
        return call(request, request.url.path.split("/")[-1], {})

    @app.get("/devices/{device}/status")
    @app.get("/devices/{device}/capabilities")
    def details(request: Request, device: str):
        return call(request, request.url.path.split("/")[-1], {"deviceId": device})

    @app.post("/agents")
    @app.post("/register")
    @app.post("/connectivity")
    @app.post("/grant")
    @app.post("/revoke")
    @app.post("/approve")
    @app.post("/commands")
    def update(request: Request, body: dict):
        return call(request, request.url.path.split("/")[-1], body)

    return app


if __name__ == "__main__":
    path = Path.home() / ".onecontrol" / "home.sqlite"
    if sys.argv[1:] == ["init"]:
        if not sys.stdout.isatty():
            sys.exit("Initialize from a private terminal")
        print("Save this owner token now:", initialize(path))
    elif sys.argv[1:] == ["serve"] and path.is_file():
        uvicorn.run(
            create_app(path),
            host="127.0.0.1",
            port=int(os.environ.get("HDM_PORT", "8765")),
            access_log=False,
            proxy_headers=False,
        )
    else:
        sys.exit("Use python -m onecontrol.core.api init then serve")
