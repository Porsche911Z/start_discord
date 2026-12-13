import os

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QCursor, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.config import load_app_config, save_app_config
from app.scanner import SearchWorker
from app.system_control import (
    kill_discord,
    launch_discord,
    resolve_zapret_dir,
    run_bypass_bat,
    stop_bypass,
)
from app.ui.styles import (
    BATS_LIST_STYLE,
    CLOSE_BTN_STYLE,
    HEADER_BTN_STYLE,
    KILL_DISCORD_BTN_STYLE,
    MAIN_CONTAINER_STYLE,
    STATUS_BOX_STYLE,
    get_search_btn_style,
    get_toggle_btn_style,
)
from app.ui.widgets import DropZoneWidget, PurpleCheckBox


class ZapretLauncherWindow(QWidget):
    def __init__(self, app_icon: QIcon) -> None:
        super().__init__()
        self.setWindowTitle("Start discord")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window | Qt.WindowMinimizeButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(460, 525)
        self.setWindowIcon(app_icon)

        self._drag_pos = None
        self._was_minimized = False
        self._fade_anim: QPropertyAnimation | None = None
        self._kill_reset_token = 0

        self.added_path: str | None = None
        self.zapret_dir: str | None = None
        self.selected_bat: str | None = None
        self.working_bats: list[str] = []
        self.is_running: bool = False
        self.search_worker: SearchWorker | None = None

        self._init_ui()
        self._load_config()

    def minimize_smoothly(self) -> None:
        if self._fade_anim and self._fade_anim.state() == QPropertyAnimation.Running:
            return

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(150)
        self._fade_anim.setStartValue(self.windowOpacity())
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)

        def finish_minimize() -> None:
            self.showMinimized()
            QTimer.singleShot(50, lambda: self.setWindowOpacity(1.0))

        self._fade_anim.finished.connect(finish_minimize)
        self._fade_anim.start()

    def changeEvent(self, event) -> None:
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

    def _init_ui(self) -> None:
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.container = QFrame()
        self.container.setObjectName("MainContainer")
        self.container.setStyleSheet(MAIN_CONTAINER_STYLE)
        outer_layout.addWidget(self.container)

        main_layout = QVBoxLayout(self.container)
        main_layout.setContentsMargins(18, 12, 18, 18)
        main_layout.setSpacing(12)

        # Верхняя панель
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
        self.min_btn.setStyleSheet(HEADER_BTN_STYLE)

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(28, 26)
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setToolTip("Закрыть")
        self.close_btn.clicked.connect(self.close)
        self.close_btn.setStyleSheet(CLOSE_BTN_STYLE)

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.min_btn)
        header_layout.addWidget(self.close_btn)
        main_layout.addLayout(header_layout)

        # 1. Окно добавления папки/файла Zapret
        self.drop_zone = DropZoneWidget()
        self.drop_zone.path_selected.connect(self._on_path_added)
        self.drop_zone.path_cleared.connect(self._on_path_cleared)
        main_layout.addWidget(self.drop_zone)

        # 2. Кнопки поиска и подключения
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(12)

        self.search_btn = QPushButton("Поиск .bat")
        self.search_btn.setFixedHeight(42)
        self.search_btn.clicked.connect(self._on_search_clicked)
        self._set_search_btn_mode("disabled")

        self.toggle_btn = QPushButton("Отключено")
        self.toggle_btn.setFixedHeight(42)
        self.toggle_btn.setFixedWidth(155)
        self.toggle_btn.clicked.connect(self._on_toggle_clicked)
        self._set_toggle_state("disabled")

        buttons_layout.addWidget(self.search_btn, 1)
        buttons_layout.addWidget(self.toggle_btn, 0)
        main_layout.addLayout(buttons_layout)

        # 3. Кнопка снятия задачи с Discord
        self.kill_discord_btn = QPushButton("Снять задачу с Discord")
        self.kill_discord_btn.setFixedHeight(36)
        self.kill_discord_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.kill_discord_btn.setStyleSheet(KILL_DISCORD_BTN_STYLE)
        self.kill_discord_btn.clicked.connect(self._on_kill_discord_clicked)
        main_layout.addWidget(self.kill_discord_btn)

        # 4. Чекбокс автозапуска Discord
        self.discord_checkbox = PurpleCheckBox("Автоматически запускать Discord при старте")
        self.discord_checkbox.setChecked(True)
        self.discord_checkbox.stateChanged.connect(self._save_config)
        main_layout.addWidget(self.discord_checkbox)

        # 5. Карточка текущего .bat
        self.status_box = QFrame()
        self.status_box.setFixedHeight(60)
        self.status_box.setStyleSheet(STATUS_BOX_STYLE)
        status_layout = QVBoxLayout(self.status_box)
        status_layout.setContentsMargins(14, 7, 14, 7)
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

        # 6. Список найденных рабочих .bat
        self.list_box = QFrame()
        self.list_box.setStyleSheet(STATUS_BOX_STYLE)
        list_layout = QVBoxLayout(self.list_box)
        list_layout.setContentsMargins(12, 8, 12, 10)
        list_layout.setSpacing(6)

        self.list_title = QLabel("Рабочие .bat:")
        self.list_title.setStyleSheet(
            "color: #9575CD; font-size: 11px; font-weight: 600; border: none; background: transparent;"
        )

        self.bats_list = QListWidget()
        self.bats_list.setCursor(QCursor(Qt.PointingHandCursor))
        self.bats_list.setStyleSheet(BATS_LIST_STYLE)
        self.bats_list.itemClicked.connect(self._on_bat_item_clicked)

        list_layout.addWidget(self.list_title)
        list_layout.addWidget(self.bats_list)
        main_layout.addWidget(self.list_box, 1)

    def _set_search_btn_mode(self, mode: str) -> None:
        if mode == "scanning":
            self.search_btn.setEnabled(True)
            self.search_btn.setText("Остановить поиск")
            self.search_btn.setCursor(QCursor(Qt.PointingHandCursor))
        elif mode == "enabled":
            self.search_btn.setEnabled(True)
            self.search_btn.setText("Поиск .bat")
            self.search_btn.setCursor(QCursor(Qt.PointingHandCursor))
        else:
            self.search_btn.setEnabled(False)
            self.search_btn.setText("Поиск .bat")
            self.search_btn.setCursor(QCursor(Qt.ArrowCursor))
        self.search_btn.setStyleSheet(get_search_btn_style(mode))

    def _set_toggle_state(self, state: str) -> None:
        if state == "disabled":
            self.is_running = False
            self.toggle_btn.setEnabled(False)
            self.toggle_btn.setText("Отключено")
            self.toggle_btn.setCursor(QCursor(Qt.ArrowCursor))
        elif state == "stopped":
            self.is_running = False
            self.toggle_btn.setEnabled(True)
            self.toggle_btn.setText("Отключено")
            self.toggle_btn.setCursor(QCursor(Qt.PointingHandCursor))
        elif state == "running":
            self.is_running = True
            self.toggle_btn.setEnabled(True)
            self.toggle_btn.setText("Подключено")
            self.toggle_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.toggle_btn.setStyleSheet(get_toggle_btn_style(state))

    def _update_list_header(self) -> None:
        count = len(self.working_bats)
        self.list_title.setText(f"Рабочие .bat ({count}):" if count else "Рабочие .bat:")

    def _clear_working_list(self) -> None:
        self.working_bats.clear()
        self.bats_list.clear()
        self._update_list_header()

    def _select_bat_in_list(self, bat_name: str) -> None:
        for row in range(self.bats_list.count()):
            item = self.bats_list.item(row)
            if item and item.text() == bat_name:
                self.bats_list.setCurrentItem(item)
                break

    def _on_kill_discord_clicked(self) -> None:
        self._kill_reset_token += 1
        token = self._kill_reset_token

        killed = kill_discord()
        self.kill_discord_btn.setText("Discord закрыт" if killed else "Discord не запущен")

        def reset_text() -> None:
            if self._kill_reset_token == token:
                self.kill_discord_btn.setText("Снять задачу с Discord")

        QTimer.singleShot(1800, reset_text)

    def _on_path_added(self, path: str) -> None:
        if self.search_worker and self.search_worker.isRunning():
            self.search_worker.requestInterruption()
            self.search_worker.wait()

        if self.is_running:
            stop_bypass()

        resolved_dir = resolve_zapret_dir(path)
        self.added_path = path
        self.zapret_dir = resolved_dir
        self.selected_bat = None
        self._clear_working_list()
        self.drop_zone.set_file(path)
        self._set_toggle_state("disabled")

        if resolved_dir:
            self._set_search_btn_mode("enabled")
            self.status_title.setText("Папка обхода подключена:")
            self.status_value.setText("Нажмите «Поиск .bat»")
        else:
            self._set_search_btn_mode("disabled")
            self.status_title.setText("Ошибка:")
            self.status_value.setText("В этой папке не найдены .bat файлы Zapret")

        self._save_config()

    def _on_path_cleared(self) -> None:
        if self.search_worker and self.search_worker.isRunning():
            self.search_worker.requestInterruption()
            self.search_worker.wait()

        if self.is_running:
            stop_bypass()

        self.added_path = None
        self.zapret_dir = None
        self.selected_bat = None
        self._clear_working_list()
        self._set_search_btn_mode("disabled")
        self._set_toggle_state("disabled")
        self.status_title.setText("Текущий .bat:")
        self.status_value.setText("Не выбран")
        self._save_config()

    def _on_search_clicked(self) -> None:
        if self.search_worker and self.search_worker.isRunning():
            self.search_btn.setEnabled(False)
            self.status_value.setText("Остановка проверки...")
            self.search_worker.requestInterruption()
            return

        if not self.zapret_dir:
            return

        if self.is_running:
            stop_bypass()

        self.selected_bat = None
        self._clear_working_list()
        self._set_search_btn_mode("scanning")
        self._set_toggle_state("disabled")
        self.status_title.setText("Поиск рабочих .bat:")
        self.status_value.setText("Запуск проверки...")

        self.search_worker = SearchWorker(self.zapret_dir)
        self.search_worker.progress.connect(self._on_search_progress)
        self.search_worker.found_bat.connect(self._on_bat_found)
        self.search_worker.finished_search.connect(self._on_search_finished)
        self.search_worker.start()

    def _on_search_progress(self, text: str) -> None:
        self.status_value.setText(text)

    def _on_bat_found(self, bat_name: str) -> None:
        if bat_name not in self.working_bats:
            self.working_bats.append(bat_name)
            self.bats_list.addItem(QListWidgetItem(bat_name))
            self._update_list_header()

        if self.selected_bat is None:
            self.selected_bat = bat_name
            self._select_bat_in_list(bat_name)
            self._set_toggle_state("stopped")

        self._save_config()

    def _on_search_finished(self, has_results: bool, started_any_winws: bool, count: int) -> None:
        self._set_search_btn_mode("enabled")

        if has_results and self.selected_bat:
            self._set_toggle_state("stopped")
            self.status_title.setText(f"Текущий .bat (найдено {count}):")
            self.status_value.setText(self.selected_bat)
        else:
            self.selected_bat = None
            self._set_toggle_state("disabled")
            self.status_title.setText("Результат поиска:")
            if count == -1:
                self.status_value.setText("Не удалось получить права администратора")
            elif not started_any_winws:
                self.status_value.setText("winws.exe не запустился (проверьте антивирус)")
            else:
                self.status_value.setText("Рабочие .bat не найдены")

        self._save_config()

    def _on_bat_item_clicked(self, item: QListWidgetItem) -> None:
        if self.search_worker and self.search_worker.isRunning():
            return

        bat_name = item.text()
        if bat_name == self.selected_bat:
            return

        self.selected_bat = bat_name
        self.status_value.setText(bat_name)
        self._save_config()

        if self.is_running and self.zapret_dir:
            if run_bypass_bat(self.zapret_dir, bat_name):
                self.status_title.setText("Текущий .bat (подключено):")
            else:
                self._set_toggle_state("stopped")
                self.status_title.setText("Ошибка запуска:")
                self.status_value.setText("Не удалось переключить .bat")
        else:
            self._set_toggle_state("stopped")
            self.status_title.setText("Текущий .bat:")

    def _on_toggle_clicked(self) -> None:
        if not self.zapret_dir or not self.selected_bat:
            return

        if not self.is_running:
            self.status_title.setText("Подключение:")
            self.status_value.setText(f"Запуск {self.selected_bat}...")
            QApplication.processEvents()

            if run_bypass_bat(self.zapret_dir, self.selected_bat):
                self._set_toggle_state("running")
                self.status_title.setText("Текущий .bat (подключено):")
                self.status_value.setText(self.selected_bat)

                if self.discord_checkbox.isChecked():
                    launch_discord()
            else:
                self.status_title.setText("Ошибка запуска:")
                self.status_value.setText("Не удалось получить права администратора")
        else:
            stop_bypass()
            self._set_toggle_state("stopped")
            self.status_title.setText("Текущий .bat (отключено):")
            self.status_value.setText(self.selected_bat)

    def _save_config(self) -> None:
        save_app_config(
            {
                "added_path": self.added_path,
                "zapret_dir": self.zapret_dir,
                "selected_bat": self.selected_bat,
                "working_bats": self.working_bats,
                "auto_discord": self.discord_checkbox.isChecked(),
            }
        )

    def _load_config(self) -> None:
        data = load_app_config()
        if not data:
            return

        self.discord_checkbox.setChecked(bool(data.get("auto_discord", True)))
        saved_path = data.get("added_path")
        saved_bat = data.get("selected_bat")
        saved_working = data.get("working_bats", [])

        if isinstance(saved_path, str) and os.path.exists(saved_path):
            resolved_dir = resolve_zapret_dir(saved_path)
            self.added_path = saved_path
            self.zapret_dir = resolved_dir
            self.drop_zone.set_file(saved_path)

            if resolved_dir:
                self._set_search_btn_mode("enabled")

                if isinstance(saved_working, list):
                    for bat in saved_working:
                        if isinstance(bat, str) and os.path.exists(os.path.join(resolved_dir, bat)):  # noqa: SIM102
                            if bat not in self.working_bats:
                                self.working_bats.append(bat)
                                self.bats_list.addItem(QListWidgetItem(bat))
                    self._update_list_header()

                if isinstance(saved_bat, str) and os.path.exists(os.path.join(resolved_dir, saved_bat)):
                    self.selected_bat = saved_bat
                elif self.working_bats:
                    self.selected_bat = self.working_bats[0]

                if self.selected_bat:
                    self._select_bat_in_list(self.selected_bat)
                    self._set_toggle_state("stopped")
                    self.status_title.setText("Текущий .bat:")
                    self.status_value.setText(self.selected_bat)
                else:
                    self.status_title.setText("Папка обхода подключена:")
                    self.status_value.setText("Нажмите «Поиск .bat»")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    def closeEvent(self, event) -> None:
        if self.search_worker and self.search_worker.isRunning():
            self.search_worker.requestInterruption()
            self.search_worker.wait()
        if self.is_running:
            stop_bypass()
        event.accept()