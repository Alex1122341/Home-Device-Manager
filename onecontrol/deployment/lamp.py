"""Private desktop prompt for one enrolled KP125M. Never pass a code on argv."""
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
from onecontrol.core.windows_check import standard_user
from onecontrol.core.tapo import known

ROOT = Path(__file__).resolve().parents[1] / "matter"
ERRORS = {
    "network": "需要单一可信家庭网络和 IPv6。未更改网络设置。",
    "controller": "控制器启动失败。请检查是否已有窗口打开。",
    "code": "配对码格式或校验有误。未尝试配对。",
    "discovery": "未找到唯一匹配的配对窗口。核对设备、配对码有效期和网络。",
    "trust": "未能加载 Matter 生产证书，已停止。",
    "pairing": "未完成安全配对。请在 Tapo 核对授权，勿反复提交。",
    "connect": "未能建立实时会话，保留已有配对。",
    "model": "未能确认 KP125M 和唯一继电器，禁止操作。",
    "revoke": "未确认移除，请在设备管理页核对。",
    "cycle": "未确认恢复，请立即现场核对台灯。",
    "read": "回读失败，当前状态未知。",
}


def launch():
    if not (sys.stdin.isatty() and sys.stdout.isatty() and standard_user()):
        sys.exit("请使用普通用户的本机终端。")
    targets = [mac for model, mac in known() if model == "KP125M"]
    suffix = input("请输入台灯插座 MAC 最后四位，留空退出 > ").strip().upper().replace("-", "")
    if len(suffix) != 4 or sum(m.replace("-", "").endswith(suffix) for m in targets) != 1:
        return
    storage = Path(os.environ["LOCALAPPDATA"]) / "HDM-Lab" / "matter-lamp-v1"
    storage.mkdir(exist_ok=True)
    binding = storage / "target.txt"
    if binding.exists() and binding.read_text().strip() != suffix:
        sys.exit("本控制器已指定其他插座。")
    if input("确认电脑仅连接已授权家庭网络，输入 Y 继续 > ").strip().upper() != "Y":
        return
    if not binding.exists():
        with binding.open("x") as f:
            f.write(suffix)
    print("正在启动 OneControl Matter。配对仅使用本机输入，不需要账号密码。")
    with subprocess.Popen(
        ["node", "session.mjs"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, encoding="utf8",
    ) as proc:
        try:
            interact(proc, suffix)
        finally:
            proc.stdin.close()
            proc.wait()


def interact(proc, suffix):
    tested = False
    for line in proc.stdout:
        if not line.startswith("{"):
            continue
        msg = json.loads(line)
        status = msg["status"]
        # Record only whitelisted outcomes; never record onboarding material or SDK diagnostics.
        if status in {"needs-code","saved","failed","paired","sample","result","revoked"}:
            summary = {"status": status}
            if status=="failed" and msg.get("stage") in ERRORS:
                summary["stage"]=msg["stage"]
            if status=="sample":
                summary.update({k:msg.get(k) for k in ("power","watts","kwh","at")})
            if status=="result":
                summary["test"]=msg["result"]["status"]
            try:
                with (Path(os.environ["LOCALAPPDATA"])/"HDM-Lab"/"lamp-events.jsonl").open("a",encoding="utf8") as log:
                    log.write(json.dumps(summary)+"\n")
            except OSError:
                print("无法保存本地回读。")
        if status == "failed":
            print(ERRORS.get(msg["stage"], "会话未确认"))
            return
        if status == "revoked":
            print("已移除此控制器的配对。")
            return
        if status == "needs-code":
            print("在 Tapo 中选择台灯 " + suffix + " → 设置 → Matter Setup Code。")
            print("只输入该插座的新 Matter 数字码，留空退出。")
            cmd = getpass.getpass("Matter > ").replace(" ", "").replace("-", "")
            if not cmd:
                return
            if not cmd.isascii() or not cmd.isdigit() or len(cmd) not in (11, 21):
                print("格式不正确。")
                return
            print("正在核对配对窗口、证书及设备身份，请稍候…")
        elif status == "saved":
            print("正在恢复本机配对并请求设备回读…")
            cmd = "read"
        elif status == "paired":
            print("已完成 Matter 配对，正在验证型号…")
            continue
        elif status == "result":
            r = msg["result"]
            print("原状态、切换后、恢复后", r["before"], r["changed"], r["restored"], r["status"])
            if r["status"] != "verified":
                print("请立即现场核对台灯，不自动重试。")
            continue
        elif status == "sample":
            watts = msg["watts"] if msg["watts"] is not None else "未提供"
            kwh = msg["kwh"] if msg["kwh"] is not None else "未提供"
            print(msg["at"], "通电" if msg["power"] else "断电", watts, "W", kwh, "累计 kWh")
            action = input("回车刷新，Q 退出，T 现场测试，R 移除此配对 > ").strip().upper()
            if action == "Q":
                return
            cmd = "read"
            if action == "R" and input("仅移除 OneControl，输入 REMOVE 确认 > ") == "REMOVE":
                cmd = "revoke"
            if action == "T" and not tested:
                print("须已确认配对目标为现场安全台灯。将切换约两秒再恢复，异常时请现场恢复。")
                if input("输入 TEST " + suffix + " 确认 > ") == "TEST " + suffix:
                    cmd = "cycle"
                    tested = True
        else:
            return
        proc.stdin.write(cmd + "\n")
        proc.stdin.flush()
        del cmd


if __name__ == "__main__":
    launch()
