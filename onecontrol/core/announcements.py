"""Typed local discovery only. Never follow responder URLs or request media."""

import socket
import time
import uuid
from xml.etree import ElementTree as ET

TARGETS = {
    "urn:Belkin:device:controllee:1": "WeMo switch",
    "urn:Belkin:device:insight:1": "WeMo Insight",
    "urn:schemas-upnp-org:device:DigitalSecurityCamera:1": "UPnP camera",
}
WSD = "http://schemas.xmlsoap.org/ws/2005/04/discovery"
WSA = "http://schemas.xmlsoap.org/ws/2004/08/addressing"
SOAP = "http://www.w3.org/2003/05/soap-envelope"
VIDEO = "http://www.onvif.org/ver10/network/wsdl"


def ssdp(packet):
    lines = packet.decode("latin1").split("\r\n")
    if not lines[0].startswith("HTTP/1.1 200 "):
        return
    fields = {}
    for line in lines[1:]:
        if not line:
            break
        k, _, v = line.partition(":")
        fields[k.lower()] = v.strip()
    target = fields.get("st", "").lower()
    usn = fields.get("usn", "").split("::")[0]
    if not usn.lower().startswith("uuid:") or not 5 < len(usn) <= 128:
        return
    for key, label in TARGETS.items():
        if key.lower() == target:
            yield label, usn, {}


def video(packet, message):
    if len(packet) > 16384 or b"<!" in packet or b"\x00" in packet:
        return
    try:
        root = ET.fromstring(packet.decode("utf8"))
    except (ValueError, ET.ParseError):
        return
    ns = {"s": SOAP, "a": WSA, "d": WSD}
    if root.findtext("s:Header/a:RelatesTo", namespaces=ns) != message:
        return
    for match in root.findall("s:Body/d:ProbeMatches/d:ProbeMatch", ns):
        types = match.findtext("d:Types", "", ns).split()
        uid = match.findtext("a:EndpointReference/a:Address", "", ns).strip()
        if (
            uid
            and len(uid) <= 160
            and any(t.split(":")[-1] == "NetworkVideoTransmitter" for t in types)
        ):
            yield "ONVIF video", uid, {}


def announcements(interface, seconds=4):
    message = "urn:uuid:" + str(uuid.uuid4())
    probe = f"""<s:Envelope xmlns:s="{SOAP}" xmlns:a="{WSA}" xmlns:d="{WSD}" xmlns:dn="{VIDEO}">
<s:Header><a:MessageID>{message}</a:MessageID><a:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</a:To><a:Action>{WSD}/Probe</a:Action></s:Header>
<s:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></s:Body></s:Envelope>"""
    group = "239.255.255.250"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((interface, 0))
        sock.setsockopt(
            socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(interface)
        )
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        for target in TARGETS:
            request = f'M-SEARCH * HTTP/1.1\r\nHOST: {group}:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {target}\r\n\r\n'
            sock.sendto(request.encode(), (group, 1900))
        sock.sendto(probe.encode(), (group, 3702))
        end = time.monotonic() + seconds
        for _ in range(128):
            left = end - time.monotonic()
            if left <= 0:
                break
            sock.settimeout(left)
            try:
                packet, peer = sock.recvfrom(65535)
            except TimeoutError:
                break
            if peer[0] == interface or len(packet) > 16384:
                continue
            if packet.startswith(b"HTTP/"):
                yield from ssdp(packet)
            else:
                yield from video(packet, message)
