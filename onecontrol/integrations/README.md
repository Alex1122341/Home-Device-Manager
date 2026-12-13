# Local MCP · stdio

Run the persistent [Core](../core/README.md) on loopback. In 授权 create two different identities such as home-codex and home-claude. Store each issued token separately in the client's private environment. Never pass an owner token. A new identity can list only its own scopes, initially empty. Grant get on light-1 brightness. Add set separately for the simulated write demonstration. Grants last up to 24 hours. Revocation is checked even before cached receipt lookup.

Run the server as a child of each client. Use absolute paths, replace ROOT and pass HDM_AGENT_TOKEN through the client launcher environment. The example configurations are templates. See the [tested client matrix](../../docs/dual-candidate.md).

Codex config.toml example

```toml
[mcp_servers.onecontrol]
command = "/ROOT/.venv/bin/python"
args = ["/ROOT/onecontrol/integrations/agent.py"]
env_vars = ["HDM_AGENT_TOKEN"]
```

Claude stdio server definition for a launcher that expands environment variables

```json
{"mcpServers":{"onecontrol":{"type":"stdio","command":"/ROOT/.venv/bin/python","args":["/ROOT/onecontrol/integrations/agent.py"],"env":{"HDM_AGENT_TOKEN":"${HDM_AGENT_TOKEN}"}}}}
```

On Windows point command to ROOT/.venv/Scripts/python.exe. If a client cannot expand the variable, inject the token using its local secret settings. For another loopback port pass the same HDM_PORT as Core.

1. Call list_devices. Confirm the two explicit scopes appear. No automatic network discovery is available to agents.
2. Call read_status with device light-1, capability brightness and request_id read-1.
3. Call set_value with device light-1, capability brightness, value 70 and request_id write-1. Refresh the dashboard to check the simulated value. Repeat the identical request to observe replay.
4. Revoke set and retry write-1. Expect denied and no change. Repeat under the second identity.
5. For an agent power request the owner must additionally approve the exact command via POST /approve. See the Core guide. Do not give the client a general shell or an owner credential to accomplish this.

The integration test launches two real Python MCP SDK sessions. The target is virtual. The SDK fixture names are not claims of Codex or Claude runs.
