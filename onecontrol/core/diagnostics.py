import json, os, subprocess, sys
from .store import HERE
from .windows_check import standard_user

TASKS = ("core", "storage")


def run(task):
    if task not in TASKS:
        return {"status": "invalid"}
    if not standard_user():
        return {"status": "standard-user-required"}
    env = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "WINDIR")}
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(HERE / "windows_check.py"), task],
            shell=False,
            capture_output=True,
            text=True,
            check=True,
            timeout=4,
            env=env,
        )
        data = json.loads(proc.stdout)
        if data.get("status") == "ok":
            if task == "storage" and type(data.get("freeGiB")) is int:
                return {"status": "ok", "freeGiB": data["freeGiB"]}
            if (
                task == "core"
                and data.get("runtime")
                == f"{sys.version_info.major}.{sys.version_info.minor}"
            ):
                return {
                    "status": "ok",
                    "runtime": data["runtime"],
                    "core": "responding",
                }
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except (OSError, ValueError, AttributeError, subprocess.CalledProcessError):
        pass
    return {"status": "unavailable"}


def handle(db, actor, body, op, now, finish):
    task = body.get("task")
    if os.getenv("HDM_DEMO") == "1":
        return finish(403, "demo-only")
    if task not in TASKS:
        return finish(422, "invalid")
    if op == "diagnostic-access":
        if actor != "owner":
            return finish(403, "denied")
        if (
            set(body) != {"agent", "task", "allow", "ttl"}
            or type(body["allow"]) is not bool
            or type(body["ttl"]) is not int
            or body["ttl"] not in (900, 3600, 86400)
        ):
            return finish(422, "invalid")
        agent = body["agent"]
        if not isinstance(agent, str):
            return finish(422, "invalid")
        identity = db.execute(
            "SELECT expires FROM identities WHERE name=? AND active=1 AND expires>?",
            (agent, now),
        ).fetchone()
        if not identity:
            return finish(422, "unknown-agent")
        if not body["allow"]:
            db.execute(
                "DELETE FROM diagnostics WHERE agent=? AND task=?", (agent, task)
            )
            return finish(200, "revoked")
        db.execute(
            "INSERT OR REPLACE INTO diagnostics VALUES(?,?,?)",
            (agent, task, min(identity[0], now + body["ttl"])),
        )
        return finish(200, "granted")
    if set(body) != {"task"}:
        return finish(422, "invalid")
    if (
        actor != "owner"
        and not db.execute(
            "SELECT 1 FROM diagnostics WHERE agent=? AND task=? AND until>?",
            (actor, task, now),
        ).fetchone()
    ):
        return finish(403, "denied")
    value = run(task)
    status = value.pop("status")
    return finish(
        {"ok": 200, "timeout": 504, "standard-user-required": 403}.get(status, 503),
        status,
        observation=value,
    )
