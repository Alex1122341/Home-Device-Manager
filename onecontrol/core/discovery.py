"""Owner-invoked DNS-SD service browsing. No implicit discovery or device commands."""

import argparse
import hashlib
import hmac
import json
import re
import time
from ipaddress import IPv4Address
from pathlib import Path

from .store import migrate, transaction

SERVICES = {
    "_googlecast._tcp.local.": ("Cast", b"md"),
    "_androidtvremote2._tcp.local.": ("AndroidTV", b"model"),
    "_airplay._tcp.local.": ("AirPlay", b"model"),
    "_apple-mobdev2._tcp.local.": ("AppleMobile", b"model"),
    "_hap._tcp.local.": ("HomeKit", b"md"),
    "_ipp._tcp.local.": ("IPP", b"ty"),
    "_matter._tcp.local.": ("Matter", b"vp"),
}


def browse(interface, seconds=5):
    from zeroconf import IPVersion, ServiceBrowser, Zeroconf

    address = IPv4Address(interface)
    if (
        not address.is_private
        or address.is_loopback
        or address.is_unspecified
        or address.is_link_local
    ):
        raise ValueError("Choose a private LAN interface")
    names = set()

    def changed(zeroconf, service_type, name, state_change):
        if service_type in SERVICES and len(names) < 64:
            names.add((service_type, name))

    zc = Zeroconf(interfaces=[str(address)], ip_version=IPVersion.V4Only)
    try:
        browser = ServiceBrowser(zc, list(SERVICES), handlers=[changed])
        time.sleep(seconds)
        browser.cancel()
        for service, name in sorted(names):
            info = zc.get_service_info(service, name, timeout=500)
            if (
                info
                and info.addresses
                and not all(ip == address.packed for ip in info.addresses)
            ):
                yield service, name, info.properties
    finally:
        zc.close()


def candidates(db):
    return [
        dict(
            candidateId=key,
            protocol="mDNS",
            service=service,
            model=model,
            lastSeen=seen,
            paired=False,
            managed=False,
            network="advertised",
        )
        for key, service, model, seen in db.execute(
            "SELECT * FROM candidates ORDER BY key"
        )
    ]


def record(db, observations):
    salt = db.execute("SELECT salt FROM discovery_settings").fetchone()[0]
    seen = set()
    added = 0
    for service, name, props in observations:
        if service not in SERVICES or not name:
            continue
        family, field = SERVICES[service]
        raw = props.get(field) or b""
        model = raw.decode("utf8", "replace")
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 .,()/+_-]{0,47}", model):
            model = "unreported"
        stable = props.get(b"id") or props.get(b"deviceid") or name.casefold().encode()
        key = hmac.new(
            salt, service.encode() + b"\0" + stable, hashlib.sha256
        ).hexdigest()
        seen.add(key)
        added += db.execute(
            "INSERT OR IGNORE INTO candidates(key,service,model) VALUES(?,?,?)",
            (key, family, model),
        ).rowcount
        db.execute(
            "UPDATE candidates SET last_seen=CURRENT_TIMESTAMP,model=? WHERE key=?",
            (model, key),
        )
    return {
        "observed": len(seen),
        "added": added,
        "profiles": sorted(
            (c["service"], c["model"])
            for c in candidates(db)
            if c["candidateId"] in seen
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--interface", required=True)
    parser.add_argument("--repeat", action="store_true")
    parser.add_argument(
        "--db", type=Path, default=Path.home() / ".onecontrol-dual" / "home.sqlite"
    )
    args = parser.parse_args()
    migrate(args.db)
    for _ in range(2 if args.repeat else 1):
        rows = list(browse(args.interface))
        with transaction(args.db) as db:
            print(json.dumps(record(db, rows)), flush=True)
