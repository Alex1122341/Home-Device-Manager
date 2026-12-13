# ESP32 bench prototype · unflashed

Target two ESP32-WROOM-32 development boards with 4 MB flash, MicroPython ESP32_GENERIC 1.29.0 with ESP-NOW. The gateway uses UART1 on 16 RX and 17 TX. A separate 3.3 V serial adapter is needed. The second board represents a light with a board-verified active-high LED pin. Do not assume a pin assignment or use a mains load.

## Offline build

From repository root install mpy-cross==1.29.0.post2 in the build environment and run

```sh
mpy-cross onecontrol/firmware/wire.py
mpy-cross onecontrol/firmware/main.py
```

This cross-compiles two MicroPython modules, not a base firmware image. Use matching bytecode ABI or copy source. The 160-byte frame ceiling and single cached response bound application messages. RAM, flash occupancy, current draw, pin operation and real packet timing remain unmeasured.

## Proposed bench procedure · not executed

For dedicated, backed-up boards with explicit flash authorization follow the [ESP32_GENERIC firmware instructions](https://micropython.org/download/ESP32_GENERIC/) for the selected image and verify its published hash. Use the vendor's exact offset for the board. Install mpremote on the host. Configure both boards locally with a private config.py containing ROLE ('bridge' or 'light'), KEY (same random 32 bytes), PEER (other board's six-byte station address) and LED_PIN (verified board pin). Use clean boards on the same radio channel. Never put real keys or addresses in source control. With the correct board selected, transfer each board's own config and scripts from this directory.

```sh
mpremote connect PORT fs cp config.py :config.py
mpremote connect PORT fs cp wire.py :wire.py
mpremote connect PORT fs cp main.py :main.py
mpremote connect PORT reset
```

From the repository root run python -m onecontrol.firmware.host UART_PORT get on the separate serial link. Type the pair key locally. Only on a verified light fixture, compare on and off with physical observation. An output pin read is insufficient evidence of emitted light.

## Boundary

The wire protocol uses a per-pair HMAC-SHA256 secret, node name, boot nonce, message counter, ping and exact duplicate cache. A timeout invalidates the host session. Reconnect, handshake and read before any new command. There is no automatic resend or OTA. Authentication does not encrypt ESP-NOW traffic. Keys are local files in the prototype. Rotate on loss. This bench CLI is separate from the Core and not exposed to AI. Future integration needs a Core adapter, hardware-backed credentials, authenticated pairing, signed update verification, a retained recovery image and measured resource limits. Hardware acceptance is blocked.
