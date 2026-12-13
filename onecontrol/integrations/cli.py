"""Bounded local JSON client. No endpoint or principal supplied by the caller."""

import argparse
import json
from .agent import list_devices, read_status, set_value, result, diagnostic


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list")
    actions.add_parser("diagnostic").add_argument("task", choices=["core", "storage"])
    actions.add_parser("result").add_argument("request_id")
    for name in ["get", "set"]:
        p = actions.add_parser(name)
        p.add_argument("device")
        p.add_argument(
            "capability",
            choices=["brightness", "volume", "power"]
            + (["uptime"] if name == "get" else []),
        )
        if name == "set":
            p.add_argument("value")
        p.add_argument("request_id")
    a = parser.parse_args()
    if a.action == "list":
        response = list_devices()
    elif a.action == "diagnostic":
        response = diagnostic(a.task)
    elif a.action == "result":
        response = result(a.request_id)
    elif a.action == "get":
        response = read_status(a.device, a.capability, a.request_id)
    else:
        if a.capability == "power":
            if a.value not in ("on", "off"):
                parser.error("expected on or off")
            v = a.value == "on"
        else:
            if (
                not a.value.isascii()
                or not a.value.isdigit()
                or len(a.value) > 3
                or int(a.value) > 100
            ):
                parser.error("expected 0..100")
            v = int(a.value)
        response = set_value(a.device, a.capability, v, a.request_id)
    print(json.dumps(response, ensure_ascii=True))
    return (
        0
        if response.get("status") in ("ok", "verified", "receipt", "replayed")
        and response.get("result", {}).get("status") != "failed"
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
