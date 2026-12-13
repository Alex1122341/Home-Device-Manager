"""ESP32 MicroPython. One firmware, two locally configured roles."""

import machine, network, espnow, os, binascii
from wire import Receiver, unpack
from config import ROLE, KEY, PEER, LED_PIN

if ROLE not in ("bridge", "light") or len(KEY) != 32 or len(PEER) != 6:
    raise ValueError("configuration")
sta = network.WLAN(network.STA_IF)
sta.active(True)
radio = espnow.ESPNow()
radio.active(True)
radio.add_peer(PEER)
if ROLE == "light":
    led = machine.Pin(LED_PIN, machine.Pin.OUT, value=0)

    def apply(op):
        if op in ("on", "off"):
            led.value(int(op == "on"))
        return "on" if led.value() else "off"

    receiver = Receiver(KEY, "light", binascii.hexlify(os.urandom(16)).decode(), apply)
else:
    uart = machine.UART(1, baudrate=115200, tx=17, rx=16, timeout=30, timeout_char=10)

while True:
    try:
        if ROLE == "bridge":
            frame = uart.readline()
            if not frame or not frame.endswith(b"\n"):
                continue
            frame = frame.strip()
            unpack(KEY, "light", frame)
            radio.send(PEER, frame)
            sender, reply = radio.recv(400)
            if sender == PEER:
                unpack(KEY, "light", reply)
                uart.write(reply + b"\n")
        else:
            sender, frame = radio.recv(500)
            if sender == PEER:
                radio.send(PEER, receiver.receive(frame))
    except (OSError, ValueError):
        continue
