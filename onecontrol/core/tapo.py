"""Opt-in local inventory for explicitly enrolled addresses. No login or update."""

import asyncio
import json
import os
import re
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

MODELS = {"KP125M": "Kasa Outlet", "C200": "Tapo Camera", "C210": "Tapo Camera"}


def validate(rows, networks):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
        raise ValueError("Expected 1 to 16 enrolled targets")
    hosts = set()
    macs = set()
    for host, model, mac in rows:
        ip = IPv4Address(host)
        if not (
            isinstance(host, str)
            and ip.is_private
            and not ip.is_loopback
            and not ip.is_link_local
            and any(
                ip in n
                and ip not in (n.network_address, n.broadcast_address)
                and n.prefixlen >= 8
                for n in networks
            )
            and host not in hosts
            and model in MODELS
            and mac not in macs
            and re.fullmatch(r"(?:[0-9A-F]{2}-){5}[0-9A-F]{2}", mac)
        ):
            raise ValueError("Check enrolled targets and connected LAN")
        hosts.add(host)
        macs.add(mac)


def matches(packet, host, model, mac):
    data = packet["discovery_response"]["result"]
    return (
        packet["meta"]["ip"] == host
        and data.get("ip") == host
        and data.get("device_model") in (model, model + "(US)", model + "(CA)")
        and str(data.get("mac")).replace(":", "-").upper() == mac
    )


async def check(row):
    from kasa import Discover
    from kasa.exceptions import UnsupportedEncryptionError, KasaException

    host, model, mac = row
    matched = False

    def receive(packet):
        nonlocal matched
        matched = matches(packet, host, model, mac)

    status = "matched"
    try:
        device = await asyncio.wait_for(
            Discover.discover_single(
                host, discovery_timeout=3, on_discovered_raw=receive
            ),
            6,
        )
        if device:
            await device.disconnect()
    except UnsupportedEncryptionError:
        status = "unsupported encryption"
    except (KasaException, TimeoutError, OSError, KeyError, ValueError, TypeError):
        return None
    if not matched:
        return None
    print(model, host.split(".")[-1], status, flush=True)
    return (
        MODELS[model],
        mac,
        {
            b"model": model.encode(),
            b"status": status.encode(),
            b"slot": host.split(".")[-1].encode(),
        },
    )


async def enrolled():
    import ifaddr

    rows = json.loads(
        (Path(os.environ["LOCALAPPDATA"]) / "HDM-Lab" / "tapo.json").read_text(
            encoding="utf-8-sig"
        )
    )
    networks = [
        IPv4Network((a.ip, a.network_prefix), strict=False)
        for adapter in ifaddr.get_adapters()
        for a in adapter.ips
        if a.is_IPv4
    ]
    validate(rows, networks)
    results = await asyncio.gather(*(check(row) for row in rows))
    found = [r for r in results if r]
    print("Matched", len(found), "of", len(rows), flush=True)
    return found


def identify(packet, network):
    try:
        d = packet["discovery_response"]["result"]
        host = packet["meta"]["ip"]
        ip = IPv4Address(host)
        model = d["device_model"].split("(")[0]
        mac = d["mac"].replace(":", "-").upper()
        if not (
            ip in network
            and ip not in (network.network_address, network.broadcast_address)
            and model in MODELS
            and re.fullmatch(r"(?:[0-9A-F]{2}-){5}[0-9A-F]{2}", mac)
            and matches(packet, host, model, mac)
        ):
            return None
        return (
            host,
            model,
            mac,
            d.get("mgt_encrypt_schm", {}).get("encrypt_type") == "TPAP",
        )
    except (ValueError, AttributeError, TypeError, KeyError):
        return None


def select(packets, network):
    rows = {r for p in packets if (r := identify(p, network))}
    return sorted(
        r for r in rows if sum(s[0] == r[0] or s[2] == r[2] for s in rows) == 1
    )


def versions(packets, network):
    result = {}
    for p in packets:
        row = identify(p, network)
        if not row or row[1] not in ("C200", "C210"):
            continue
        d = p["discovery_response"]["result"]
        fw = str(d.get("firmware_version", "")).split(" ")[0]
        hw = str(d.get("hardware_version", ""))
        if all(re.fullmatch(r"[0-9]{1,4}(?:[.][0-9]{1,4}){1,3}", v) for v in (fw, hw)):
            result[row[2]] = f"硬件 {hw} · 固件 {fw}"
    return result


async def automatic(interface):
    import ifaddr
    from kasa import Discover
    from ipaddress import IPv4Interface

    addr = next(
        IPv4Interface((a.ip, a.network_prefix))
        for d in ifaddr.get_adapters()
        for a in d.ips
        if a.is_IPv4 and a.ip == interface
    )
    n = addr.network
    if not (
        addr.ip.is_private
        and not addr.ip.is_link_local
        and not addr.ip.is_loopback
        and 16 <= n.prefixlen <= 30
    ):
        raise ValueError("Choose a private LAN")
    packets = []

    def receive(p):
        if len(packets) < 128:
            packets.append(p)

    devices = await Discover.discover(
        target=str(n.broadcast_address), discovery_timeout=4, on_discovered_raw=receive
    )
    for device in devices.values():
        await device.disconnect()
    return select(packets, n), versions(packets, n)


def known():
    path = Path(os.environ["LOCALAPPDATA"]) / "HDM-Lab" / "tapo.json"
    if not path.exists():
        return set()
    return {
        (model, mac)
        for _, model, mac in json.loads(path.read_text(encoding="utf-8-sig"))
    }
