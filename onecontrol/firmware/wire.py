"""Shared CPython / MicroPython codec for fixed-length authenticated ASCII frames."""

import hashlib
import binascii


def mac(key, data):
    if len(key) != 32:
        raise ValueError("key")
    pad = key + bytes(32)
    inner = bytes([b ^ 54 for b in pad])
    outer = bytes([b ^ 92 for b in pad])
    return binascii.hexlify(
        hashlib.sha256(outer + hashlib.sha256(inner + data).digest()).digest()
    )


def pack(key, node, session, seq, op):
    data = ("1|%s|%s|%d|%s" % (node, session, seq, op)).encode()
    return data + b"|" + mac(key, data)


def unpack(key, node, raw):
    if not raw or len(raw) > 160:
        raise ValueError("size")
    fields = raw.split(b"|")
    if len(fields) != 6 or len(fields[-1]) != 64:
        raise ValueError("format")
    diff = 0
    for a, b in zip(fields[-1], mac(key, raw[:-65])):
        diff |= a ^ b
    if diff or fields[0] != b"1" or fields[1] != node.encode() or len(fields[2]) != 32:
        raise ValueError("identity")
    return fields[2].decode(), int(fields[3]), fields[4].decode()


class Receiver:
    def __init__(self, key, node, nonce, perform):
        self.key, self.node, self.session, self.perform = key, node, nonce, perform
        self.last = 0
        self.cached = None

    def receive(self, raw):
        session, n, op = unpack(self.key, self.node, raw)
        if op == "hello" and n == 0:
            return pack(
                self.key, self.node, session, 0, self.session + ":" + str(self.last)
            )
        if session != self.session or n < 1:
            raise ValueError("session")
        if self.cached and self.cached[0] == raw:
            return self.cached[1]
        if n <= self.last or op not in ("ping", "get", "on", "off"):
            raise ValueError("replay")
        self.last = n
        self.cached = None
        result = "alive" if op == "ping" else self.perform(op)
        reply = pack(self.key, self.node, session, n, "ack:" + result)
        self.cached = (raw, reply)
        return reply
