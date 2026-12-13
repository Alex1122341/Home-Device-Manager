"""Local stdio. One process per credential. The client cannot choose the principal."""

import os
from typing import Literal
import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import StrictBool, StrictInt

server = FastMCP("OneControl")
URL = "http://127.0.0.1:" + str(int(os.getenv("HDM_PORT", "8876")))


def request(path, payload=None):
    token = os.environ.get("HDM_AGENT_TOKEN")
    if not token:
        return {"status": "missing-credential"}
    try:
        with httpx.Client(
            base_url=URL,
            trust_env=False,
            timeout=10,
            headers={
                "Authorization": "Bearer " + token,
                "X-OneControl-Client": "agent",
            },
        ) as client:
            reply = client.post(path, json=payload) if payload else client.get(path)
            return reply.json()
    except (ValueError, httpx.HTTPError):
        return {"status": "unavailable"}


@server.tool()
def list_devices() -> dict:
    """Read only explicitly granted simulator IDs, capabilities and operations."""
    return request("/catalog")


@server.tool()
def read_status(device: str, capability: str, request_id: str) -> dict:
    """Read one permitted value. Use a fresh ID for each fresh observation."""
    return request(
        "/commands",
        dict(
            version=1,
            deviceId=device,
            commandId=request_id,
            action="get",
            capability=capability,
        ),
    )


@server.tool()
def set_value(
    device: str,
    capability: Literal["power", "brightness", "volume"],
    value: StrictBool | StrictInt,
    request_id: str,
) -> dict:
    """Set one simulated value. Reuse the ID only for an identical retry."""
    return request(
        "/commands",
        dict(
            version=1,
            deviceId=device,
            commandId=request_id,
            action="set",
            capability=capability,
            value=value,
        ),
    )


@server.tool()
def result(request_id: str) -> dict:
    """Look up your own receipt without another dispatch."""
    return request("/receipt", {"commandId": request_id})


@server.tool()
def diagnostic(task: Literal["core", "storage"]) -> dict:
    """Read one authorized local diagnostic. No parameters beyond task name."""
    return request("/diagnostic", {"task": task})


if __name__ == "__main__":
    server.run(transport="stdio")
