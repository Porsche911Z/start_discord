import ctypes
import sys

from PySide6.QtWidgets import QApplication

from app.ui.main_window import ZapretLauncherWindow
from app.ui.widgets import build_app_icon

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("start_discord.launcher.v3")
except Exception:  # noqa: BLE001, S110
    pass


def main() -> None:
    app = QApplication(sys.argv)
    icon = build_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    window = ZapretLauncherWindow(icon)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()