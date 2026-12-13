"""Ephemeral mutual-TLS loopback feasibility test. No production or LAN listener."""

from datetime import datetime, timezone, timedelta
from ipaddress import ip_address
from pathlib import Path
import os, socket, ssl, tempfile, threading, time
import httpx, uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from onecontrol.core.api import create_app
from onecontrol.core.store import initialize, transaction


def keys(path):
    now = datetime.now(timezone.utc)

    def issue(label, issuer=None, usage=None):
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, label)])
        parent, signer = issuer or (name, key)
        cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(parent)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(minutes=10))
            .add_extension(
                x509.BasicConstraints(ca=issuer is None, path_length=None), True
            )
        )
        if usage:
            cert = cert.add_extension(x509.ExtendedKeyUsage([usage]), False)
            if usage == x509.ExtendedKeyUsageOID.SERVER_AUTH:
                cert = cert.add_extension(
                    x509.SubjectAlternativeName(
                        [x509.IPAddress(ip_address("127.0.0.1"))]
                    ),
                    False,
                )
        signed = cert.sign(signer, hashes.SHA256())
        (path / (label + ".crt")).write_bytes(
            signed.public_bytes(serialization.Encoding.PEM)
        )
        if usage:
            (path / (label + ".key")).write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
        return name, key

    ca = issue("test-ca")
    issue("gateway", ca, x509.ExtendedKeyUsageOID.SERVER_AUTH)
    issue("phone", ca, x509.ExtendedKeyUsageOID.CLIENT_AUTH)


def exercise(path, url):
    def context():
        return ssl.create_default_context(cafile=str(path / "test-ca.crt"))

    with httpx.Client(base_url=url, verify=context(), trust_env=False) as anonymous:
        try:
            anonymous.get("/devices")
        except httpx.TransportError:
            pass
        else:
            raise AssertionError("Missing client certificate accepted")
    tls = context()
    tls.load_cert_chain(path / "phone.crt", path / "phone.key")

    def client():
        return httpx.Client(base_url=url, verify=tls, trust_env=False, timeout=10)

    with client() as c:
        assert c.get("/devices").status_code == 401
        c.headers["Authorization"] = "Bearer " + owner
        c.post("/register", json={"deviceId": "light-1"}).raise_for_status()
        token = c.post("/agents", json={"agent": "lab"}).json()["token"]
        scope = dict(
            agent="lab",
            deviceId="light-1",
            capability="brightness",
            action="set",
            ttl=900,
        )
        c.post("/grant", json=scope).raise_for_status()
        cmd = dict(
            version=1,
            deviceId="light-1",
            capability="brightness",
            action="set",
            value=40,
            commandId="req",
        )

        def once():
            with client() as fresh:
                return fresh.post(
                    "/commands", json=cmd, headers={"Authorization": "Bearer " + token}
                )

        assert once().json()["status"] == "verified"
        assert once().json()["status"] == "replayed"
        c.post("/revoke", json=scope).raise_for_status()
        assert once().status_code == 403
        c.post("/grant", json=scope).raise_for_status()
        with transaction(path / "lab.sqlite") as db:
            db.execute("UPDATE identities SET expires=0 WHERE name='lab'")
        assert once().status_code == 403
        assert c.get("/devices/light-1/status").json()["capabilities"][0]["value"] == 40
        print(
            "PASS isolated loopback TLS: certificate, token, reconnect, replay, revoke, expired identity"
        )


if __name__ == "__main__":
    os.environ["HDM_DEMO"] = "1"
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        path = Path(tmp)
        keys(path)
        owner = initialize(path / "lab.sqlite")
        sock.bind(("127.0.0.1", 0))
        config = uvicorn.Config(
            create_app(path / "lab.sqlite"),
            log_level="error",
            access_log=False,
            proxy_headers=False,
            ssl_keyfile=str(path / "gateway.key"),
            ssl_certfile=str(path / "gateway.crt"),
            ssl_ca_certs=str(path / "test-ca.crt"),
            ssl_cert_reqs=ssl.CERT_REQUIRED,
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            for i in range(200):
                if server.started:
                    break
                time.sleep(0.02)
            assert server.started
            exercise(path, "https://127.0.0.1:" + str(sock.getsockname()[1]))
        finally:
            server.should_exit = True
            thread.join(8)
            assert not thread.is_alive()
