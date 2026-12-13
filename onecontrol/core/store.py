import hashlib
import secrets
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path, timeout=15)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db


def migrate(path):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.exists():
        path.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            db.executescript((HERE / "001.sql").read_text())
        if version < 2:
            db.executescript((HERE / "002.sql").read_text())
        if version < 3:
            db.executescript((HERE / "003.sql").read_text())
        if version < 4:
            db.executescript((HERE / "004.sql").read_text())
        elif version != 4:
            raise RuntimeError("Unsupported database version")


def issue(db, name):
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO identities(name,digest,expires) VALUES (?,?,CASE WHEN ?='owner' THEN NULL ELSE unixepoch()+86400 END)",
        (name, digest(token), name),
    )
    return token


def initialize(path):
    migrate(path)
    with transaction(path) as db:
        if db.execute("SELECT 1 FROM identities").fetchone():
            raise RuntimeError("Already initialized")
        return issue(db, "owner")
