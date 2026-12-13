"""Exercise the optional Codex app-server MCP transport. No model turn or shared configuration."""

from contextlib import contextmanager
import time
import threading, shutil, json, os, socket, subprocess, sys, tempfile
from pathlib import Path
import httpx
from onecontrol.core.test_restart import serve
from onecontrol.core.store import initialize


@contextmanager
def client_directory():
    # On Windows a client background updater can briefly hold its cache open.
    directory = tempfile.TemporaryDirectory()
    try:
        yield directory.name
    finally:
        for attempt in range(31):
            try:
                directory.cleanup()
                break
            except PermissionError:
                if attempt == 30:
                    raise
                time.sleep(1)


def probe(tmp, port, token, client, headers, scope):
    directory = Path(tmp)
    script = Path(__file__).resolve().parents[1] / "integrations" / "agent.py"
    (directory / "config.toml").write_text(
        "[mcp_servers.onecontrol]\ncommand="
        + json.dumps(sys.executable)
        + "\nargs="
        + json.dumps([str(script)])
        + '\nenv_vars=["HDM_AGENT_TOKEN","HDM_PORT"]\n[analytics]\nenabled=false\n'
    )
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP")
    }
    env.update(CODEX_HOME=tmp, HOME=tmp, HDM_PORT=str(port), HDM_AGENT_TOKEN=token)
    binary = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if os.name == "nt":
        from onecontrol.core.windows_check import standard_user

        if not standard_user():
            raise RuntimeError("Standard desktop user required")
        env.update(USERPROFILE=tmp, LOCALAPPDATA=tmp, APPDATA=tmp)
        if not binary:
            binary = str(
                Path(os.environ["APPDATA"])
                / "npm/node_modules/@openai/codex/node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe"
            )
    if not binary:
        raise RuntimeError("Codex not installed")
    print(
        subprocess.check_output(
            [binary, "--version"], env=env, cwd=tmp, text=True, timeout=10
        ).strip(),
        flush=True,
    )
    proc = subprocess.Popen(
        [binary, "app-server"],
        env=env,
        cwd=tmp,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    timer = threading.Timer(55, proc.terminate)
    timer.start()
    sequence = 0

    def send(method, params, notify=False):
        nonlocal sequence
        sequence += 1
        msg = dict(method=method, params=params)
        if not notify:
            msg["id"] = sequence
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()
        if notify:
            return
        for line in proc.stdout:
            r = json.loads(line)
            if r.get("id") == sequence:
                if "error" in r:
                    raise RuntimeError(
                        str(r["error"]["message"]).replace(token, "[redacted]")[:200]
                    )
                return r["result"]
        raise RuntimeError("Client disconnected")

    try:
        send(
            "initialize",
            dict(
                clientInfo=dict(name="hdm_probe", version="1.0"),
                capabilities=dict(experimentalApi=True),
            ),
        )
        send("initialized", {}, True)
        thread = send(
            "thread/start", dict(ephemeral=True, cwd=tmp, sandbox="read-only")
        )["thread"]["id"]

        def call(tool, args):
            r = send(
                "mcpServer/tool/call",
                dict(threadId=thread, server="onecontrol", tool=tool, arguments=args),
            )
            if r.get("isError"):
                raise RuntimeError("MCP error")
            return r.get("structuredContent") or json.loads(r["content"][0]["text"])

        assert len(call("list_devices", {})["scopes"]) == 2
        query = dict(device="light-1", capability="brightness", request_id="read1")
        assert call("read_status", query)["result"]["observed"]["value"] == 30
        cmd = dict(query, value=40, request_id="set1")
        assert call("set_value", cmd)["status"] == "verified"
        assert (
            client.get("/devices/light-1/status", headers=headers).json()[
                "capabilities"
            ][0]["value"]
            == 40
        )
        client.post("/revoke", json=scope, headers=headers).raise_for_status()
        assert (
            call("set_value", dict(cmd, value=81, request_id="set2"))["status"]
            == "denied"
        )
        assert (
            client.get("/devices/light-1/status", headers=headers).json()[
                "capabilities"
            ][0]["value"]
            == 40
        )
        print("PASS Codex MCP: synthetic 30 -> 40 -> revoke -> denied, still 40")
    finally:
        timer.cancel()
        proc.stdin.close()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with (
        tempfile.TemporaryDirectory() as home,
        client_directory() as tmp,
        httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as c,
    ):
        headers = {
            "Authorization": "Bearer "
            + initialize(Path(home) / ".onecontrol-dual/home.sqlite")
        }
        with serve(home, c):
            c.post(
                "/register", json={"deviceId": "light-1"}, headers=headers
            ).raise_for_status()
            token = c.post(
                "/agents", json={"agent": "cx-test"}, headers=headers
            ).json()["token"]
            for action in ["get", "set"]:
                scope = dict(
                    agent="cx-test",
                    deviceId="light-1",
                    capability="brightness",
                    action=action,
                )
                c.post("/grant", json=scope, headers=headers).raise_for_status()
            probe(tmp, port, token, c, headers, scope)
