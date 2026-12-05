import ctypes
import glob
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPropertyAnimation,
    QRectF,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

# Уникальный ID приложения для корректного отображения иконки в панели задач Windows
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("start_discord.launcher.v3")
except Exception:  # noqa: BLE001, S110
    pass


def resource_path(relative_path: str) -> str:
    """Возвращает путь к встроенному ресурсу (работает и в .py, и в --onefile .exe)."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def build_app_icon() -> QIcon:
    """Собирает многоразмерную чёткую иконку для окна и панели задач."""
    app_icon = QIcon()
    png_path = resource_path("icon.png")
    ico_path = resource_path("icon.ico")

    if os.path.exists(png_path):
        src = QPixmap(png_path)
        if not src.isNull():
            for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
                app_icon.addPixmap(
                    src.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            return app_icon

    if os.path.exists(ico_path):
        app_icon.addFile(ico_path)

    return app_icon


APP_DATA_DIR = os.path.join(os.path.expandvars(r"%LOCALAPPDATA%"), "ZapretDiscordLauncher")
os.makedirs(APP_DATA_DIR, exist_ok=True)

CONFIG_FILE = os.path.join(APP_DATA_DIR, "config.json")
RUNNER_BAT = os.path.join(APP_DATA_DIR, "run_selected.bat")
TASK_NAME = "ZapretBypass"
DISCORD_UPDATER = os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")


def resolve_zapret_dir(selected_path: str) -> str | None:
    """Находит корневую папку Zapret по перетащенной папке или любому файлу внутри неё."""
    if not selected_path or not os.path.exists(selected_path):
        return None

    ignored = {"service.bat", "run_selected.bat"}

    def has_bats(folder: str) -> bool:
        if not os.path.isdir(folder):
            return False
        bats = [
            os.path.basename(b).lower()
            for b in glob.glob(os.path.join(folder, "*.bat"))
        ]
        return any(b not in ignored and not b.startswith("service") for b in bats)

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
    """Создаёт или обновляет задачу в Планировщике заданий, если путь к run_selected.bat изменился."""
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
        with open(RUNNER_BAT, "w", encoding="cp866") as f:
            f.write("@echo off\n")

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
        verify = subprocess.run(  # noqa: PLW1510
            ["schtasks", "/query", "/tn", TASK_NAME, "/v", "/fo", "LIST"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True,
            text=True,
            encoding="cp866",
            errors="ignore",
        )
        if verify.returncode == 0 and RUNNER_BAT.lower() in verify.stdout.lower():
            return True

    return False


def run_bypass_bat(zapret_dir: str, bat_name: str) -> bool:
    """Запускает выбранный .bat от имени администратора через Планировщик заданий."""
    if not ensure_scheduler_task():
        return False

    script_content = (
        "@echo off\n"
        "set NO_UPDATE_CHECK=1\n"
        f'cd /d "{zapret_dir}"\n'
        "taskkill /f /im winws.exe >nul 2>&1\n"
        f'call "{bat_name}"\n'
    )
    with open(RUNNER_BAT, "w", encoding="cp866") as f:
        f.write(script_content)

    res = subprocess.run(
        ["schtasks", "/run", "/tn", TASK_NAME],
        check=False, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return res.returncode == 0


def stop_bypass() -> None:
    """Останавливает активный процесс winws.exe."""
    check = subprocess.run(
        ["schtasks", "/query", "/tn", TASK_NAME],
        check=False, creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if check.returncode == 0:
        with open(RUNNER_BAT, "w", encoding="cp866") as f:
            f.write("@echo off\ntaskkill /f /im winws.exe >nul 2>&1\n")
        subprocess.run(  # noqa: PLW1510
            ["schtasks", "/run", "/tn", TASK_NAME],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        subprocess.run(  # noqa: PLW1510
            ["taskkill", "/f", "/im", "winws.exe"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def is_winws_running() -> bool:
    """Проверяет, запустился ли процесс winws.exe в системе."""
    res = subprocess.run(  # noqa: PLW1510
        ["tasklist", "/fi", "imagename eq winws.exe", "/nh"],
        creationflags=subprocess.CREATE_NO_WINDOW,
        capture_output=True,
        text=True,
        encoding="cp866",
        errors="ignore",
    )
    return "winws.exe" in res.stdout.lower()


def is_discord_reachable(timeout: float = 3.0) -> bool:
    """Проверяет доступность серверов Discord."""
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(
        "https://discord.com/api/v10/gateway",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
            return response.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500
    except Exception:  # noqa: BLE001
        return False


class SearchWorker(QThread):
    """Фоновый поток циклического поиска рабочего .bat без зависания интерфейса."""

    progress = Signal(str)
    finished_search = Signal(bool, str)

    def __init__(self, zapret_dir: str, current_bat: str | None = None):
        super().__init__()
        self.zapret_dir = zapret_dir
        self.current_bat = current_bat

    def run(self):
        all_bats = glob.glob(os.path.join(self.zapret_dir, "*.bat"))
        ignored = {"service.bat", "run_selected.bat"}
        candidates = sorted(
            (
                os.path.basename(b)
                for b in all_bats
                if os.path.basename(b).lower() not in ignored
                and not os.path.basename(b).lower().startswith("service")
            ),
            key=lambda name: (0 if name.lower().startswith("general") else 1, name.lower()),
        )

        if not candidates:
            self.finished_search.emit(False, "В папке не найдены .bat файлы обхода")
            return

        if self.current_bat and self.current_bat in candidates:
            idx = candidates.index(self.current_bat)
            candidates = candidates[idx + 1 :] + candidates[: idx + 1]

        self.progress.emit("Подготовка прав запуска...")
        if not ensure_scheduler_task():
            self.finished_search.emit(False, "Не удалось получить права администратора")
            return

        started_any_winws = False

        for bat_name in candidates:
            if self.isInterruptionRequested():
                stop_bypass()
                return

            self.progress.emit(f"Проверка: {bat_name}...")
            if not run_bypass_bat(self.zapret_dir, bat_name):
                continue

            time.sleep(1.5)
            if not is_winws_running():
                continue

            started_any_winws = True
            time.sleep(1.5)
            if is_discord_reachable():
                stop_bypass()
                time.sleep(0.4)
                self.finished_search.emit(True, bat_name)
                return

        stop_bypass()
        if not started_any_winws:
            self.finished_search.emit(False, "winws.exe не запустился (проверьте антивирус)")
        else:
            self.finished_search.emit(False, "Рабочий .bat не найден")


class DropZoneWidget(QFrame):
    """Верхнее окно добавления файла/папки через Drag & Drop или клик."""

    path_selected = Signal(str)
    path_cleared = Signal()

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setFixedHeight(78)
        self.current_path: str | None = None

        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(16, 10, 16, 10)
        self.layout.setSpacing(10)

        self.label = QLabel("Перетащите или добавьте файл Zapret")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setWordWrap(True)

        self.clear_btn = QPushButton("✕")
        self.clear_btn.setFixedSize(28, 28)
        self.clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.clear_btn.setToolTip("Удалить файл из приложения")
        self.clear_btn.hide()
        self.clear_btn.clicked.connect(self._on_clear)

        self.layout.addWidget(self.label, 1)
        self.layout.addWidget(self.clear_btn, 0)

        self._apply_empty_style()

    def _apply_empty_style(self, hover: bool = False):
        bg = "#332757" if hover else "#281E46"
        border_color = "#9575CD" if hover else "#0B0714"
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet(
            f"""
            DropZoneWidget {{
                background-color: {bg};
                border: 2px dashed {border_color};
                border-radius: 12px;
            }}
            QLabel {{
                color: #C5B3E6;
                font-size: 13px;
                font-weight: 500;
                background: transparent;
                border: none;
            }}
            """
        )

    def _apply_filled_style(self):
        self.setCursor(QCursor(Qt.ArrowCursor))
        self.setStyleSheet(
            """
            DropZoneWidget {
                background-color: #281E46;
                border: 2px solid #0B0714;
                border-radius: 12px;
            }
            QLabel {
                color: #F3E5F5;
                font-size: 13px;
                font-weight: 600;
                background: transparent;
                border: none;
            }
            QPushButton {
                background-color: #3B2C63;
                color: #E1BEE7;
                border: 1px solid #0B0714;
                border-radius: 8px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #D32F2F;
                color: #FFFFFF;
            }
            """
        )

    def set_file(self, path: str):
        self.current_path = path
        full_name = os.path.basename(os.path.normpath(path))
        self.label.setText(full_name)
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.setToolTip(path)
        self.clear_btn.show()
        self._apply_filled_style()

    def clear_file(self):
        self.current_path = None
        self.label.setText("Перетащите или добавьте файл Zapret")
        self.label.setAlignment(Qt.AlignCenter)
        self.setToolTip("")
        self.clear_btn.hide()
        self._apply_empty_style()

    def _on_clear(self):
        self.clear_file()
        self.path_cleared.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.current_path:
            event.accept()
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Выберите любой файл из папки Zapret",
                "",
                "Файлы Zapret (*.bat *.exe);;Все файлы (*.*)",
            )
            if file_path:
                self.path_selected.emit(file_path)
            return
        super().mousePressEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            if not self.current_path:
                self._apply_empty_style(hover=True)

    def dragLeaveEvent(self, event):
        if not self.current_path:
            self._apply_empty_style(hover=False)

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            local_path = urls[0].toLocalFile()
            if local_path:
                self.path_selected.emit(local_path)
        if not self.current_path:
            self._apply_empty_style(hover=False)


class PurpleCheckBox(QCheckBox):
    """Чекбокс в фиолетовом стиле с векторной белой галочкой."""

    def __init__(self, text: str):
        super().__init__(text)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMinimumHeight(24)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        box_size = 18
        y_offset = (self.height() - box_size) / 2
        box_rect = QRectF(1, y_offset, box_size, box_size)

        painter.setPen(QPen(QColor("#0A0614"), 2))
        painter.setBrush(QColor("#7E57C2") if self.isChecked() else QColor("#281E46"))
        painter.drawRoundedRect(box_rect, 5, 5)

        if self.isChecked():
            check_pen = QPen(QColor("#FFFFFF"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(check_pen)
            painter.setBrush(Qt.NoBrush)

            path = QPainterPath()
            path.moveTo(box_rect.left() + 4.5, box_rect.top() + 9.2)
            path.lineTo(box_rect.left() + 7.8, box_rect.top() + 12.5)
            path.lineTo(box_rect.left() + 13.5, box_rect.top() + 5.8)
            painter.drawPath(path)

        text_rect = QRectF(box_size + 10, 0, self.width() - box_size - 10, self.height())
        painter.setFont(self.font())
        painter.setPen(QColor("#D1C4E9"))
        painter.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, self.text())


class ZapretLauncherWindow(QWidget):
    def __init__(self, app_icon: QIcon):
        super().__init__()
        self.setWindowTitle("Start discord")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window | Qt.WindowMinimizeButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(460, 345)
        self.setWindowIcon(app_icon)

        self._drag_pos = None
        self._was_minimized = False
        self._fade_anim: QPropertyAnimation | None = None
        self.added_path: str | None = None
        self.zapret_dir: str | None = None
        self.selected_bat: str | None = None
        self.is_running: bool = False
        self.search_worker: SearchWorker | None = None

        self._init_ui()
        self._load_config()

    def minimize_smoothly(self):
        """Плавное скрытие окна при нажатии кнопки сворачивания."""
        if self._fade_anim and self._fade_anim.state() == QPropertyAnimation.Running:
            return

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(150)
        self._fade_anim.setStartValue(self.windowOpacity())
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)

        def finish_minimize():
            self.showMinimized()
            QTimer.singleShot(50, lambda: self.setWindowOpacity(1.0))

        self._fade_anim.finished.connect(finish_minimize)
        self._fade_anim.start()

    def changeEvent(self, event):
        """Плавное появление окна при разворачивании из панели задач."""
        if event.type() == QEvent.WindowStateChange:
            is_min = bool(self.windowState() & Qt.WindowMinimized)
            if self._was_minimized and not is_min:
                self.setWindowOpacity(0.15)
                self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
                self._fade_anim.setDuration(160)
                self._fade_anim.setStartValue(0.15)
                self._fade_anim.setEndValue(1.0)
                self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)
                self._fade_anim.start()
            self._was_minimized = is_min
        super().changeEvent(event)

    def _init_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.container = QFrame()
        self.container.setObjectName("MainContainer")
        self.container.setStyleSheet(
            """
            QFrame#MainContainer {
                background-color: #1A132E;
                border: 2px solid #0A0614;
                border-radius: 16px;
            }
            """
        )
        outer_layout.addWidget(self.container)

        main_layout = QVBoxLayout(self.container)
        main_layout.setContentsMargins(18, 12, 18, 18)
        main_layout.setSpacing(14)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(2, 0, 0, 0)
        header_layout.setSpacing(8)

        title_label = QLabel("Start discord")
        title_label.setStyleSheet(
            "color: #B39DDB; font-size: 13px; font-weight: 700; letter-spacing: 0.4px;"
        )

        self.min_btn = QPushButton("—")
        self.min_btn.setFixedSize(28, 26)
        self.min_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.min_btn.setToolTip("Свернуть")
        self.min_btn.clicked.connect(self.minimize_smoothly)
        self.min_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #281E46;
                color: #D1C4E9;
                border: 1px solid #0A0614;
                border-radius: 8px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #453575;
                color: #FFFFFF;
            }
            """
        )

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(28, 26)
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setToolTip("Закрыть")
        self.close_btn.clicked.connect(self.close)
        self.close_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #281E46;
                color: #D1C4E9;
                border: 1px solid #0A0614;
                border-radius: 8px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #C62828;
                color: #FFFFFF;
            }
            """
        )

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.min_btn)
        header_layout.addWidget(self.close_btn)
        main_layout.addLayout(header_layout)

        self.drop_zone = DropZoneWidget()
        self.drop_zone.path_selected.connect(self._on_path_added)
        self.drop_zone.path_cleared.connect(self._on_path_cleared)
        main_layout.addWidget(self.drop_zone)

        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(12)

        self.search_btn = QPushButton("Поиск .bat")
        self.search_btn.setFixedHeight(44)
        self.search_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.search_btn.clicked.connect(self._on_search_clicked)
        self._style_search_button(enabled=False)

        self.toggle_btn = QPushButton("Остановлено")
        self.toggle_btn.setFixedHeight(44)
        self.toggle_btn.setFixedWidth(155)
        self.toggle_btn.clicked.connect(self._on_toggle_clicked)
        self._set_toggle_state("disabled")

        buttons_layout.addWidget(self.search_btn, 1)
        buttons_layout.addWidget(self.toggle_btn, 0)
        main_layout.addLayout(buttons_layout)

        self.discord_checkbox = PurpleCheckBox("Автоматически запускать Discord при старте")
        self.discord_checkbox.setChecked(True)
        self.discord_checkbox.stateChanged.connect(self._save_config)
        main_layout.addWidget(self.discord_checkbox)

        self.status_box = QFrame()
        self.status_box.setFixedHeight(64)
        self.status_box.setStyleSheet(
            """
            QFrame {
                background-color: #281E46;
                border: 2px solid #0A0614;
                border-radius: 12px;
            }
            """
        )
        status_layout = QVBoxLayout(self.status_box)
        status_layout.setContentsMargins(14, 8, 14, 8)
        status_layout.setSpacing(2)

        self.status_title = QLabel("Текущий .bat:")
        self.status_title.setStyleSheet(
            "color: #9575CD; font-size: 11px; font-weight: 600; border: none; background: transparent;"
        )

        self.status_value = QLabel("Не выбран")
        self.status_value.setStyleSheet(
            "color: #EDE7F6; font-size: 13px; font-weight: 700; border: none; background: transparent;"
        )

        status_layout.addWidget(self.status_title)
        status_layout.addWidget(self.status_value)
        main_layout.addWidget(self.status_box)

    def _style_search_button(self, enabled: bool):
        self.search_btn.setEnabled(enabled)
        if enabled:
            self.search_btn.setCursor(QCursor(Qt.PointingHandCursor))
            self.search_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #673AB7;
                    color: #FFFFFF;
                    border: 2px solid #0A0614;
                    border-radius: 11px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #7E57C2;
                }
                QPushButton:pressed {
                    background-color: #512DA8;
                }
                """
            )
        else:
            self.search_btn.setCursor(QCursor(Qt.ArrowCursor))
            self.search_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #2C2540;
                    color: #6E6585;
                    border: 2px solid #0A0614;
                    border-radius: 11px;
                    font-size: 13px;
                    font-weight: 700;
                }
                """
            )

    def _set_toggle_state(self, state: str):
        if state == "disabled":
            self.is_running = False
            self.toggle_btn.setEnabled(False)
            self.toggle_btn.setText("Остановлено")
            self.toggle_btn.setCursor(QCursor(Qt.ArrowCursor))
            self.toggle_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #3A3548;
                    color: #7D768F;
                    border: 2px solid #0A0614;
                    border-radius: 11px;
                    font-size: 13px;
                    font-weight: 700;
                }
                """
            )
        elif state == "stopped":
            self.is_running = False
            self.toggle_btn.setEnabled(True)
            self.toggle_btn.setText("Остановлено")
            self.toggle_btn.setCursor(QCursor(Qt.PointingHandCursor))
            self.toggle_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #C62828;
                    color: #FFFFFF;
                    border: 2px solid #0A0614;
                    border-radius: 11px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #E53935;
                }
                """
            )
        elif state == "running":
            self.is_running = True
            self.toggle_btn.setEnabled(True)
            self.toggle_btn.setText("Запущено")
            self.toggle_btn.setCursor(QCursor(Qt.PointingHandCursor))
            self.toggle_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #2E7D32;
                    color: #FFFFFF;
                    border: 2px solid #0A0614;
                    border-radius: 11px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #388E3C;
                }
                """
            )

    def _on_path_added(self, path: str):
        if self.is_running:
            stop_bypass()

        resolved_dir = resolve_zapret_dir(path)
        self.added_path = path
        self.zapret_dir = resolved_dir
        self.selected_bat = None
        self.drop_zone.set_file(path)
        self._set_toggle_state("disabled")

        if resolved_dir:
            self._style_search_button(enabled=True)
            self.status_title.setText("Папка обхода подключена:")
            self.status_value.setText("Нажмите «Поиск .bat»")
        else:
            self._style_search_button(enabled=False)
            self.status_title.setText("Ошибка:")
            self.status_value.setText("В этой папке не найдены .bat файлы Zapret")

        self._save_config()

    def _on_path_cleared(self):
        if self.search_worker and self.search_worker.isRunning():
            self.search_worker.requestInterruption()
            self.search_worker.wait()

        if self.is_running:
            stop_bypass()

        self.added_path = None
        self.zapret_dir = None
        self.selected_bat = None
        self._style_search_button(enabled=False)
        self._set_toggle_state("disabled")
        self.status_title.setText("Текущий .bat:")
        self.status_value.setText("Не выбран")
        self._save_config()

    def _on_search_clicked(self):
        if not self.zapret_dir:
            return

        if self.is_running:
            stop_bypass()

        self._style_search_button(enabled=False)
        self._set_toggle_state("disabled")
        self.status_title.setText("Поиск рабочего .bat:")
        self.status_value.setText("Запуск проверки...")

        self.search_worker = SearchWorker(self.zapret_dir, self.selected_bat)
        self.search_worker.progress.connect(self._on_search_progress)
        self.search_worker.finished_search.connect(self._on_search_finished)
        self.search_worker.start()

    def _on_search_progress(self, text: str):
        self.status_value.setText(text)

    def _on_search_finished(self, success: bool, result_text: str):
        self._style_search_button(enabled=True)
        if success:
            self.selected_bat = result_text
            self._set_toggle_state("stopped")
            self.status_title.setText("Текущий .bat (готов к запуску):")
            self.status_value.setText(self.selected_bat)
            self._save_config()
        else:
            self.selected_bat = None
            self._set_toggle_state("disabled")
            self.status_title.setText("Результат поиска:")
            self.status_value.setText(result_text)
            self._save_config()

    def _on_toggle_clicked(self):
        if not self.zapret_dir or not self.selected_bat:
            return

        if not self.is_running:
            self.status_title.setText("Запуск:")
            self.status_value.setText(f"Активация {self.selected_bat}...")
            QApplication.processEvents()

            if run_bypass_bat(self.zapret_dir, self.selected_bat):
                self._set_toggle_state("running")
                self.status_title.setText("Текущий .bat (запущен):")
                self.status_value.setText(self.selected_bat)

                if self.discord_checkbox.isChecked() and os.path.exists(DISCORD_UPDATER):
                    subprocess.Popen([DISCORD_UPDATER, "--processStart", "Discord.exe"])
            else:
                self.status_title.setText("Ошибка запуска:")
                self.status_value.setText("Не удалось получить права администратора")
        else:
            stop_bypass()
            self._set_toggle_state("stopped")
            self.status_title.setText("Текущий .bat (остановлен):")
            self.status_value.setText(self.selected_bat)

    def _save_config(self):
        data = {
            "added_path": self.added_path,
            "zapret_dir": self.zapret_dir,
            "selected_bat": self.selected_bat,
            "auto_discord": self.discord_checkbox.isChecked(),
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:  # noqa: BLE001, S110
            pass

    def _load_config(self):
        if not os.path.exists(CONFIG_FILE):
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:  # noqa: BLE001
            return

        self.discord_checkbox.setChecked(data.get("auto_discord", True))
        saved_path = data.get("added_path")
        saved_bat = data.get("selected_bat")

        if saved_path and os.path.exists(saved_path):
            resolved_dir = resolve_zapret_dir(saved_path)
            self.added_path = saved_path
            self.zapret_dir = resolved_dir
            self.drop_zone.set_file(saved_path)

            if resolved_dir:
                self._style_search_button(enabled=True)
                if saved_bat and os.path.exists(os.path.join(resolved_dir, saved_bat)):
                    self.selected_bat = saved_bat
                    self._set_toggle_state("stopped")
                    self.status_title.setText("Текущий .bat:")
                    self.status_value.setText(self.selected_bat)
                else:
                    self.status_title.setText("Папка обхода подключена:")
                    self.status_value.setText("Нажмите «Поиск .bat»")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def closeEvent(self, event):
        if self.search_worker and self.search_worker.isRunning():
            self.search_worker.requestInterruption()
            self.search_worker.wait()
        if self.is_running:
            stop_bypass()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    icon = build_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    window = ZapretLauncherWindow(icon)
    window.show()
    sys.exit(app.exec())