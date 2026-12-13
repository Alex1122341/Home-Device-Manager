"""Owner-only passport and data mapping operations on simulated fixtures."""

import json
from .store import HERE

LIGHT = json.loads((HERE.parent / "fixtures" / "unknown.json").read_text())


def manage(db, op, body, target, finish, worker):
    if op == "passport":
        room = body.get("room")
        note = body.get("maintenance", "")
        if (
            not isinstance(room, str)
            or not room.strip()
            or len(room) > 48
            or not isinstance(note, str)
            or len(note) > 160
        ):
            return finish(422, "invalid")
        db.execute(
            "UPDATE devices SET room=?,maintenance=? WHERE id=?",
            (room.strip(), note, target),
        )
        return finish(200, "updated")
    if target != "light-1":
        return finish(422, "unsupported")
    old, previous = db.execute(
        "SELECT profile,previous FROM devices WHERE id=?", (target,)
    ).fetchone()
    if op == "rollback" and not previous:
        return finish(409, "no-rollback")
    profile = json.loads(previous) if op == "rollback" else body.get("mapping")
    if (
        not isinstance(profile, dict)
        or type(profile.get("version")) is not int
        or profile != LIGHT
        and profile != dict(LIGHT, fields=["dimmerPercent", "switch"])
    ):
        return finish(422, "unsupported")
    if json.dumps(profile, sort_keys=True) == json.dumps(
        json.loads(old), sort_keys=True
    ):
        return finish(409, "unchanged")
    trial = worker(target, profile=profile)
    if trial.get("status") != "paired":
        return finish(422, "failed-trial")
    db.execute(
        "UPDATE devices SET previous=?,profile=? WHERE id=?",
        (old, json.dumps(profile), target),
    )
    return finish(200, "installed" if op == "install" else "rolled-back")
