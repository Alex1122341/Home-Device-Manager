"""Interactive local interface selector. Never auto-select a network."""

import subprocess
import sys
from ipaddress import IPv4Address
import ifaddr


def choose():
    ips = []
    for adapter in ifaddr.get_adapters():
        for address in adapter.ips:
            if address.is_IPv4:
                ip = IPv4Address(address.ip)
                if ip.is_private and not (
                    ip.is_loopback or ip.is_link_local or ip.is_unspecified
                ):
                    ips.append(address.ip)
                    print(len(ips), adapter.nice_name, address.ip)
    if not ips:
        sys.exit("No private IPv4 interface")
    choice = input(
        "Read-only LAN discovery on an authorized network. Choose number or Enter to cancel: "
    ).strip()
    if not choice:
        return None
    if choice not in {str(i + 1) for i in range(len(ips))}:
        sys.exit("Invalid interface")
    return ips[int(choice) - 1]


def main():
    ip = choose()
    if not ip:
        return
    sys.exit(
        subprocess.call(
            [
                sys.executable,
                "-m",
                "onecontrol.deployment.demo",
                "--lan",
                ip,
            ]
        )
    )


if __name__ == "__main__":
    main()
