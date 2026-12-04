import base64
import ctypes
import glob
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

# Автоматически определяем папку, откуда запущен .exe (или .py)
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

TASK_NAME = "ZapretBypass"
DISCORD_UPDATER = os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")
RUNNER_BAT = os.path.join(BASE_DIR, "run_selected.bat")
CACHE_FILE = os.path.join(BASE_DIR, "last_working.txt")


def ensure_scheduler_task() -> bool:
    """Проверяет задачу в Планировщике и при необходимости создаёт её (запрос UAC 1 раз)."""
    check = subprocess.run(
        ["schtasks", "/query", "/tn", TASK_NAME],
        creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if check.returncode == 0:
        return True

    # Создаём пустой run_selected.bat, если его ещё нет
    if not os.path.exists(RUNNER_BAT):
        with open(RUNNER_BAT, "w", encoding="cp866") as f:
            f.write("@echo off\n")

    # Команда PowerShell для создания задачи с наивысшими правами и рабочей папкой
    ps_script = f"""
    $action = New-ScheduledTaskAction -Execute "{RUNNER_BAT}" -WorkingDirectory "{BASE_DIR}"
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\\$env:USERNAME" -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName "{TASK_NAME}" -Action $action -Principal $principal -Settings $settings -Force
    """
    encoded_cmd = base64.b64encode(ps_script.encode("utf-16le")).decode("ascii")

    res = ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        "powershell.exe",
        f"-NoProfile -ExecutionPolicy Bypass -EncodedCommand {encoded_cmd}",
        None,
        0,
    )
    if res <= 32:
        return False

    time.sleep(2.0)
    return True


def is_discord_reachable(timeout: float = 4.0) -> bool:
    """Проверяет доступность серверов Discord."""
    req = urllib.request.Request(
        "https://discord.com/api/v10/gateway",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500
    except Exception:
        return False


def get_candidate_bats() -> list[str]:
    """Ищет все батники обхода в текущей папке."""
    all_bats = glob.glob(os.path.join(BASE_DIR, "*.bat"))
    ignored = {"service.bat", "run_selected.bat"}

    candidates = [
        os.path.basename(b)
        for b in all_bats
        if os.path.basename(b).lower() not in ignored
    ]
    candidates.sort()

    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            last_working = f.read().strip()
        if last_working in candidates:
            candidates.remove(last_working)
            candidates.insert(0, last_working)

    return candidates


def start_bypass_bat(bat_name: str) -> None:
    """Записывает выбранный батник в run_selected.bat и запускает задачу."""
    script_content = (
        "@echo off\n"
        'cd /d "%~dp0"\n'
        "taskkill /f /im winws.exe >nul 2>&1\n"
        f'call "{bat_name}"\n'
    )
    with open(RUNNER_BAT, "w", encoding="cp866") as f:
        f.write(script_content)

    subprocess.run(
        ["schtasks", "/run", "/tn", TASK_NAME],
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=True,
    )


def find_and_run_working_bypass() -> bool:
    candidates = get_candidate_bats()
    if not candidates:
        return False

    for bat_name in candidates:
        start_bypass_bat(bat_name)
        time.sleep(2.5)

        if is_discord_reachable():
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                f.write(bat_name)
            return True

    return False


def run_discord() -> None:
    if os.path.exists(DISCORD_UPDATER):
        subprocess.Popen([DISCORD_UPDATER, "--processStart", "Discord.exe"])


if __name__ == "__main__":
    if not ensure_scheduler_task():
        ctypes.windll.user32.MessageBoxW(
            0,
            "Не удалось настроить права запуска. Разрешите доступ администратора при первом запуске.",
            "Ошибка настройки",
            0x10,
        )
        sys.exit(1)

    if find_and_run_working_bypass():
        run_discord()
    else:
        ctypes.windll.user32.MessageBoxW(
            0,
            "Не удалось подобрать рабочий батник.\nУбедитесь, что start_discord.exe лежит в папке с файлами обхода.",
            "Ошибка запуска Discord",
            0x10,
        )