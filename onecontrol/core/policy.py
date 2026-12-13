"""All mutations run in the same transaction as the policy check."""

import json


def cancel(db, agent=None):
    for table in ("pending", "approvals"):
        if agent is None:
            db.execute("DELETE FROM " + table)
        else:
            db.execute("DELETE FROM " + table + " WHERE agent=?", (agent,))


def control(db, op, body, finish, now):
    if op == "access":
        return finish(
            200,
            "ok",
            paused=bool(db.execute("SELECT paused FROM policy").fetchone()[0]),
            identities=[
                dict(
                    name=name,
                    active=bool(active and expires > now),
                    expires=expires,
                    last=seen,
                )
                for name, active, seen, expires in db.execute(
                    "SELECT name,active,seen,expires FROM identities WHERE name!='owner'"
                )
            ],
            pending=[
                dict(agent=a, id=i, until=u, command=json.loads(b))
                for a, i, u, b in db.execute(
                    "SELECT agent,id,until,body FROM pending WHERE until>?", (now,)
                )
            ],
            diagnostics=[
                list(r)
                for r in db.execute("SELECT * FROM diagnostics WHERE until>?", (now,))
            ],
        )
    if op == "pause":
        if set(body) != {"paused"} or type(body["paused"]) is not bool:
            return finish(422, "invalid")
        db.execute("UPDATE policy SET paused=?", (int(body["paused"]),))
        cancel(db)
        return finish(200, "paused" if body["paused"] else "resumed")
    agent = body.get("agent")
    if (
        not isinstance(agent, str)
        or agent == "owner"
        or not db.execute(
            "SELECT 1 FROM identities WHERE name=? AND active=1 AND expires>?",
            (agent, now),
        ).fetchone()
    ):
        return finish(422, "unknown-agent")
    if op == "disable":
        db.execute("UPDATE identities SET active=0 WHERE name=?", (agent,))
        db.execute("DELETE FROM grants WHERE agent=?", (agent,))
        db.execute("DELETE FROM diagnostics WHERE agent=?", (agent,))
        cancel(db, agent)
        return finish(200, "disabled")
    if op == "decision":
        if (
            set(body) != {"agent", "id", "allow"}
            or type(body["allow"]) is not bool
            or not isinstance(body["id"], str)
        ):
            return finish(422, "invalid")
        row = db.execute(
            "DELETE FROM pending WHERE agent=? AND id=? AND until>? RETURNING fp,until,body",
            (agent, body["id"], now),
        ).fetchone()
        if not row:
            return finish(409, "no-pending")
        fp, until, data = row
        if body["allow"]:
            db.execute(
                "INSERT OR REPLACE INTO approvals VALUES(?,?,?,?)",
                (agent, fp, until, body["id"]),
            )
        else:
            cmd = json.loads(data)
            db.execute(
                "INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?)",
                (
                    agent,
                    body["id"],
                    fp,
                    403,
                    json.dumps({"status": "failed", "error": "denied"}),
                    cmd["deviceId"],
                    cmd["capability"],
                    cmd["action"],
                ),
            )
        return finish(200, "approved" if body["allow"] else "rejected")
    return finish(422, "invalid")


def receipt(db, actor, body, finish, now):
    cid = body.get("commandId")
    if set(body) != {"commandId"} or not isinstance(cid, str):
        return finish(422, "invalid")
    row = db.execute(
        "SELECT code,result,device,capability,action FROM receipts WHERE actor=? AND command=?",
        (actor, cid),
    ).fetchone()
    if not row:
        return finish(404, "no-receipt")
    if (
        actor != "owner"
        and not db.execute(
            "SELECT 1 FROM grants WHERE agent=? AND device=? AND capability=? AND action=? AND expires>?",
            (actor, *row[2:], now),
        ).fetchone()
    ):
        return finish(403, "denied")
    return finish(200, "receipt", originalCode=row[0], result=json.loads(row[1]))
