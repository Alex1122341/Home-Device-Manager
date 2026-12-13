"""Bench transport for an explicitly provisioned ESP-NOW light pair."""

import secrets
from .wire import pack, unpack


class Bridge:
    def __init__(self, link, key):
        self.link, self.key = link, key
        self.session = None
        self.seq = 0

    def exchange(self, op):
        if op == "hello":
            session = secrets.token_hex(16)
            self.session = None
            self.seq = 0
        elif not self.session or op not in ("ping", "get", "on", "off"):
            raise ValueError("handshake or command")
        else:
            session = self.session
            self.seq += 1
        raw = pack(self.key, "light", session, self.seq, op)
        self.link.write(raw + b"\n")
        response = self.link.readline()
        if not response:
            self.session = None
            raise TimeoutError("offline")
        sid, n, result = unpack(self.key, "light", response.strip())
        if (sid, n) != (session, self.seq):
            raise ValueError("unrelated")
        if op == "hello":
            result, counter = result.split(":")
            self.seq = int(counter)
            if len(result) != 32:
                raise ValueError("challenge")
            self.session = result
            return self.exchange("ping")
        allowed = {
            "ping": ["ack:alive"],
            "get": ["ack:on", "ack:off"],
            "on": ["ack:on"],
            "off": ["ack:off"],
        }
        if result not in allowed[op]:
            raise ValueError("invalid result")
        return result[4:]


if __name__ == "__main__":
    import argparse, serial, getpass

    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("action", choices=["get", "on", "off"])
    args = parser.parse_args()
    key = bytes.fromhex(getpass.getpass("Pair key (hex): "))
    with serial.Serial(args.port, 115200, timeout=2) as port:
        bridge = Bridge(port, key)
        bridge.exchange("hello")
        print("before", bridge.exchange("get"))
        result = bridge.exchange(args.action)
        observed = bridge.exchange("get")
        if result != observed:
            raise ValueError("readback mismatch")
        print("after", observed)
