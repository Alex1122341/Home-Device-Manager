"""Real Chromium against a temporary loopback Core. No network discovery."""

import os, socket, tempfile
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect
from onecontrol.core.store import initialize
from onecontrol.core.test_restart import serve


def check(p, client, owner, width):
    page = p.new_page(viewport={"width": width, "height": 900})
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(str(client.base_url))
    page.get_by_label("Owner 令牌").fill(owner)
    page.keyboard.press("Enter")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    click("接入")
    click("智能灯")
    click("取消")
    click("智能灯")
    click("确认接入")
    page.get_by_label("目标 brightness").fill("76")
    click("应用")
    expect(page.locator("#msg")).to_contain_text("已确认")
    expect(page.locator("strong").first).to_have_text("brightness · 76")
    page.locator("summary").click()
    page.get_by_label("房间").fill("卧室")
    click("保存")
    expect(page.locator(".tag")).to_contain_text("卧室")
    click("驱动")
    click("试装调光映射")
    click("回滚")
    expect(page.locator("article p")).to_contain_text("switch / levelPercent")
    click("授权")
    click("创建身份")
    token = page.get_by_label("一次性显示的令牌").input_value()
    page.get_by_label("权限").select_option("light-1 / brightness / set")
    click("授予权限")
    click("撤销")
    expect(page.locator("#msg")).to_contain_text("已撤销")
    assert (
        client.post(
            "/commands",
            headers={"Authorization": "Bearer " + token},
            json=dict(
                version=1,
                commandId="test",
                deviceId="light-1",
                capability="brightness",
                action="set",
                value=10,
            ),
        ).status_code
        == 403
    )
    click("记录")
    expect(page.locator("article").filter(has_text="denied")).to_have_count(1)
    assert token not in page.locator("body").inner_text()
    click("设备")
    expect(page.locator("strong").first).to_have_text("brightness · 76")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if os.getenv("HDM_CAPTURE"):
        page.screenshot(
            path=str(Path(os.environ["HDM_CAPTURE"]) / f"dashboard-{width}.png")
        )
    click("设置")
    click("退出")
    expect(page.locator("#login")).to_be_visible()
    assert not errors, errors
    page.close()
    print("PASS Chromium", width)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("HDM_CHROME"))
        for width in [1280, 390]:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            with (
                tempfile.TemporaryDirectory() as home,
                httpx.Client(
                    base_url=f"http://127.0.0.1:{port}", trust_env=False
                ) as client,
            ):
                key = initialize(Path(home) / ".onecontrol" / "home.sqlite")
                with serve(home, client):
                    check(browser, client, key, width)
        browser.close()
