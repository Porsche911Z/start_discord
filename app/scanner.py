import glob
import os
import time

from PySide6.QtCore import QThread, Signal

from app.system_control import (
    ensure_scheduler_task,
    is_discord_reachable,
    is_winws_running,
    run_bypass_bat,
    stop_bypass,
)


class SearchWorker(QThread):
    progress = Signal(str)
    found_bat = Signal(str)
    finished_search = Signal(bool, bool, int)

    def __init__(self, zapret_dir: str):
        super().__init__()
        self.zapret_dir = zapret_dir

    def run(self) -> None:
        all_bats = glob.glob(os.path.join(self.zapret_dir, "*.bat"))
        ignored = {"service.bat", "run_selected.bat"}
        candidates = sorted(
            (
                os.path.basename(path)
                for path in all_bats
                if os.path.basename(path).lower() not in ignored
                and not os.path.basename(path).lower().startswith("service")
            ),
            key=lambda name: (0 if name.lower().startswith("general") else 1, name.lower()),
        )

        if not candidates:
            self.finished_search.emit(False, False, 0)
            return

        self.progress.emit("Подготовка прав запуска...")
        if not ensure_scheduler_task():
            self.finished_search.emit(False, False, -1)
            return

        started_any_winws = False
        found_count = 0
        total = len(candidates)

        for idx, bat_name in enumerate(candidates, start=1):
            if self.isInterruptionRequested():
                break

            self.progress.emit(f"Проверка ({idx}/{total}): {bat_name}")
            if not run_bypass_bat(self.zapret_dir, bat_name):
                continue

            time.sleep(1.5)
            if not is_winws_running():
                continue

            started_any_winws = True
            time.sleep(1.5)
            if is_discord_reachable():
                found_count += 1
                self.found_bat.emit(bat_name)

        stop_bypass()
        time.sleep(0.4)
        self.finished_search.emit(found_count > 0, started_any_winws, found_count)