"""One real SDK stdio process, one CLI process and a narrow browser sharing a synthetic lamp."""

import asyncio, json, os, socket, sys, tempfile
from pathlib import Path
import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from playwright.async_api import async_playwright, expect
from onecontrol.core.store import initialize
from onecontrol.core.test_restart import serve


async def exercise(url, owner, port):
    async with (
        httpx.AsyncClient(
            base_url=url, headers={"Authorization": "Bearer " + owner}, trust_env=False
        ) as client,
        async_playwright() as pw,
    ):

        async def post(op, b):
            r = await client.post("/" + op, json=b)
            return r.raise_for_status().json()

        target = {"deviceId": "light-1"}
        await post("register", target)
        await post("passport", dict(target, room="客厅"))
        tokens = [
            (await post("agents", {"agent": name}))["token"]
            for name in ["lamp-mcp", "lamp-cli"]
        ]
        browser = await pw.chromium.launch(executable_path=os.getenv("HDM_CHROME"))
        page = await browser.new_page(
            viewport={"width": 360, "height": 780}, has_touch=True, is_mobile=True
        )
        page.set_default_timeout(8000)
        await page.goto(url)
        await page.get_by_label("Owner 令牌").fill(owner)
        await page.keyboard.press("Enter")

        async def tap(t):
            await page.get_by_role("button", name=t, exact=True).tap()

        await tap("客厅")
        await expect(
            page.get_by_role("button", name="客厅", exact=True)
        ).to_have_attribute("aria-current", "true")
        await tap("智能灯")
        await expect(page.get_by_text("设备详情", exact=False)).to_be_visible()
        await page.get_by_label("目标 亮度").fill("61")
        await tap("应用")
        await expect(page.locator("#msg")).to_contain_text("61")
        assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if os.getenv("HDM_CAPTURE"):
            await page.screenshot(
                path=str(Path(os.environ["HDM_CAPTURE"]) / "dual.png"), full_page=False
            )
        env = {"HDM_PORT": str(port)}

        async def cli(*args):
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "onecontrol.integrations.cli",
                *args,
                env={**os.environ, **env, "HDM_AGENT_TOKEN": tokens[1]},
                stdout=asyncio.subprocess.PIPE,
            )
            data, _ = await proc.communicate()
            return json.loads(data)

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "onecontrol.integrations.agent"],
            env={**env, "HDM_AGENT_TOKEN": tokens[0]},
        )
        async with stdio_client(params) as io, ClientSession(*io) as session:
            await session.initialize()

            async def tool(name, **args):
                r = await session.call_tool(name, args)
                assert not r.isError
                return r.structuredContent or json.loads(r.content[0].text)

            assert not (await tool("list_devices"))["scopes"]
            assert not (await cli("list"))["scopes"]
            await tap("授权")

            async def grant(agent, cap, op):
                await page.get_by_label("选择身份").select_option(agent)
                await page.get_by_label("权限").select_option(
                    "light-1 / " + cap + " / " + op
                )
                await tap("授予权限")
                await expect(page.locator("main")).not_to_have_attribute("inert", "")

            await grant("lamp-mcp", "brightness", "get")
            query = dict(device="light-1", capability="brightness", request_id="r1")
            assert (await tool("read_status", **query))["result"]["observed"][
                "value"
            ] == 61
            cmd = dict(query, value=40, request_id="w1")
            assert (await tool("set_value", **cmd))["status"] == "denied"
            await grant("lamp-cli", "brightness", "get")
            await grant("lamp-mcp", "brightness", "set")
            assert (await tool("set_value", **cmd))["result"]["observed"]["value"] == 40
            assert (await tool("set_value", **cmd))["status"] == "replayed"
            assert (await tool("result", request_id="w1"))["originalCode"] == 200
            assert (await cli("result", "w1"))["status"] == "no-receipt"
            assert (await cli("get", "light-1", "brightness", "cli-read"))["result"][
                "observed"
            ]["value"] == 40
            assert (await cli("set", "light-1", "brightness", "50", "c1"))[
                "status"
            ] == "denied"
            await (
                page.locator("article")
                .filter(has_text="lamp-mcp / light-1 / brightness / set")
                .get_by_role("button", name="撤销")
                .tap()
            )
            await expect(page.locator("#msg")).to_contain_text("已撤销")
            assert (await tool("set_value", **cmd))["status"] == "denied"
            assert (await tool("result", request_id="w1"))["status"] == "denied"
            await grant("lamp-cli", "brightness", "set")
            assert (await cli("set", "light-1", "brightness", "50", "c1"))["result"][
                "observed"
            ]["value"] == 50
            await grant("lamp-mcp", "power", "set")
            power = dict(cmd, capability="power", value=False, request_id="off1")
            for choice, id_ in [("拒绝", "off1"), ("批准一次", "off2")]:
                power["request_id"] = id_
                assert (await tool("set_value", **power))[
                    "status"
                ] == "approval-required"
                await tap("刷新审批")
                await tap(choice)
                await expect(page.locator("main")).not_to_have_attribute("inert", "")
                assert (await tool("set_value", **power))["status"] == (
                    "verified" if choice == "批准一次" else "replayed"
                )
            await tap("暂停全部 AI")
            await expect(page.get_by_text("AI 已暂停", exact=True)).to_be_visible()
            assert (await cli("list"))["status"] == "paused"
            assert (await tool("list_devices"))["status"] == "paused"
            await tap("设备")
            await expect(page.locator("strong").first).to_have_text("亮度 · 50")
            await page.get_by_label("目标 亮度").fill("66")
            await tap("应用")
            await expect(page.locator("#msg")).to_contain_text("66")
            await tap("授权")
            await tap("恢复 AI")
            await expect(page.get_by_text("暂停全部 AI", exact=True)).to_be_visible()
            assert (await cli("get", "light-1", "brightness", "cli-final"))["result"][
                "observed"
            ]["value"] == 66
            await tap("记录")
            await expect(
                page.locator("article").filter(has_text="回读 66").first
            ).to_be_visible()
            for t in tokens + [owner]:
                assert t not in await page.locator("body").inner_text()
        await browser.close()
        print(
            "PASS touch 360, stdio MCP and CLI, 61 -> 40 -> 50 -> 66, scoped receipts, decisions, pause and resume"
        )


if __name__ == "__main__":
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = "http://127.0.0.1:" + str(port)
    with (
        tempfile.TemporaryDirectory() as tmp,
        httpx.Client(base_url=url, trust_env=False) as client,
    ):
        owner = initialize(Path(tmp) / ".onecontrol-dual" / "home.sqlite")
        with serve(tmp, client):
            asyncio.run(exercise(url, owner, port))
