"""Two fixed, non-elevated observations. No shell, user path or arbitrary target."""

import ctypes
import json
import shutil
import sys
from pathlib import Path


def standard_user():
    if sys.platform != "win32":
        return False
    from ctypes import wintypes as w

    api = ctypes.WinDLL("advapi32")
    token = w.HANDLE()
    if not api.OpenProcessToken(w.HANDLE(-1), 8, ctypes.byref(token)):
        return False
    try:
        elevated = w.DWORD()
        size = w.DWORD()
        ok = api.GetTokenInformation(
            token,
            20,
            ctypes.byref(elevated),
            ctypes.sizeof(elevated),
            ctypes.byref(size),
        )
        return bool(
            ok and not elevated.value and not ctypes.windll.shell32.IsUserAnAdmin()
        )
    finally:
        ctypes.windll.kernel32.CloseHandle(token)


def check(name):
    if not standard_user():
        return {"status": "standard-user-required"}
    if name == "core":
        return {
            "status": "ok",
            "runtime": str(sys.version_info.major) + "." + str(sys.version_info.minor),
        }
    if name == "storage":
        return {
            "status": "ok",
            "freeGiB": shutil.disk_usage(Path(__file__).resolve().parent).free // 2**30,
        }
    return {"status": "invalid"}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    print(json.dumps(check(sys.argv[1])))
