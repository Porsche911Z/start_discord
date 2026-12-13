import ctypes
import glob
import os
import ssl
import subprocess
import time
import urllib.error
import urllib.request

from app.config import DISCORD_UPDATER, RUNNER_BAT, TASK_NAME


def resolve_zapret_dir(selected_path: str) -> str | None:
    if not selected_path or not os.path.exists(selected_path):
        return None

    ignored = {"service.bat", "run_selected.bat"}

    def has_bats(folder: str) -> bool:
        if not os.path.isdir(folder):
            return False
        bats = [
            os.path.basename(item).lower()
            for item in glob.glob(os.path.join(folder, "*.bat"))
        ]
        return any(name not in ignored and not name.startswith("service") for name in bats)

    if os.path.isdir(selected_path):
        return selected_path if has_bats(selected_path) else None

    parent = os.path.dirname(selected_path)
    if has_bats(parent):
        return parent

    grandparent = os.path.dirname(parent)
    if has_bats(grandparent):
        return grandparent

    return None


def ensure_scheduler_task() -> bool:
    check = subprocess.run(
        ["schtasks", "/query", "/tn", TASK_NAME, "/v", "/fo", "LIST"],
        check=False, creationflags=subprocess.CREATE_NO_WINDOW,
        capture_output=True,
        text=True,
        encoding="cp866",
        errors="ignore",
    )
    if check.returncode == 0 and RUNNER_BAT.lower() in check.stdout.lower():
        return True

    if not os.path.exists(RUNNER_BAT):
        with open(RUNNER_BAT, "w", encoding="cp866") as file:
            file.write("@echo off\n")

    args = (
        f'/create /tn "{TASK_NAME}" /tr "\\"{RUNNER_BAT}\\"" '
        f'/sc once /st 00:00 /rl highest /f'
    )
    res = ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        "schtasks.exe",
        args,
        None,
        0,
    )
    if res <= 32:
        return False

    for _ in range(10):
        time.sleep(0.5)
        verify = subprocess.run(
            ["schtasks", "/query", "/tn", TASK_NAME, "/v", "/fo", "LIST"],
            check=False, creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True,
            text=True,
            encoding="cp866",
            errors="ignore",
        )
        if verify.returncode == 0 and RUNNER_BAT.lower() in verify.stdout.lower():
            return True

    return False


def run_bypass_bat(zapret_dir: str, bat_name: str) -> bool:
    if not ensure_scheduler_task():
        return False

    script_content = (
        "@echo off\n"
        "set NO_UPDATE_CHECK=1\n"
        f'cd /d "{zapret_dir}"\n'
        "taskkill /f /im winws.exe >nul 2>&1\n"
        f'call "{bat_name}"\n'
    )
    with open(RUNNER_BAT, "w", encoding="cp866") as file:
        file.write(script_content)

    res = subprocess.run(
        ["schtasks", "/run", "/tn", TASK_NAME],
        check=False, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return res.returncode == 0


def stop_bypass() -> None:
    check = subprocess.run(
        ["schtasks", "/query", "/tn", TASK_NAME],
        check=False, creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if check.returncode == 0:
        with open(RUNNER_BAT, "w", encoding="cp866") as file:
            file.write("@echo off\ntaskkill /f /im winws.exe >nul 2>&1\n")
        subprocess.run(
            ["schtasks", "/run", "/tn", TASK_NAME],
            check=False, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        subprocess.run(
            ["taskkill", "/f", "/im", "winws.exe"],
            check=False, creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def is_winws_running() -> bool:
    res = subprocess.run(
        ["tasklist", "/fi", "imagename eq winws.exe", "/nh"],
        check=False, creationflags=subprocess.CREATE_NO_WINDOW,
        capture_output=True,
        text=True,
        encoding="cp866",
        errors="ignore",
    )
    return "winws.exe" in res.stdout.lower()


def is_discord_reachable(timeout: float = 3.0) -> bool:
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(
        "https://discord.com/api/v10/gateway",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
            return response.status < 500
    except urllib.error.HTTPError as err:
        return err.code < 500
    except Exception:  # noqa: BLE001
        return False


def launch_discord() -> bool:
    if not os.path.exists(DISCORD_UPDATER):
        return False
    try:
        subprocess.Popen([DISCORD_UPDATER, "--processStart", "Discord.exe"])
        return True
    except Exception:  # noqa: BLE001
        return False


def kill_discord() -> bool:
    res = subprocess.run(
        ["taskkill", "/f", "/im", "Discord.exe"],
        check=False, creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return res.returncode == 0