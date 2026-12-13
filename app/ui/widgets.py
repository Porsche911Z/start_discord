import os

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
)

from app.config import resource_path
from app.ui.styles import get_drop_zone_style


def build_app_icon() -> QIcon:
    app_icon = QIcon()
    png_candidates = [resource_path("assets/icon.png"), resource_path("icon.png")]
    ico_candidates = [resource_path("assets/icon.ico"), resource_path("icon.ico")]

    for png_path in png_candidates:
        if os.path.exists(png_path):
            src = QPixmap(png_path)
            if not src.isNull():
                for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
                    app_icon.addPixmap(
                        src.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    )
                return app_icon

    for ico_path in ico_candidates:
        if os.path.exists(ico_path):
            app_icon.addFile(ico_path)
            return app_icon

    return app_icon


class DropZoneWidget(QFrame):
    path_selected = Signal(str)
    path_cleared = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setFixedHeight(74)
        self.current_path: str | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(10)

        self.label = QLabel("Перетащите или добавьте файл Zapret")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setWordWrap(True)

        self.clear_btn = QPushButton("✕")
        self.clear_btn.setFixedSize(28, 28)
        self.clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.clear_btn.setToolTip("Удалить файл из приложения")
        self.clear_btn.hide()
        self.clear_btn.clicked.connect(self._on_clear)

        layout.addWidget(self.label, 1)
        layout.addWidget(self.clear_btn, 0)

        self._apply_empty_style()

    def _apply_empty_style(self, hover: bool = False) -> None:
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet(get_drop_zone_style(filled=False, hover=hover))

    def _apply_filled_style(self) -> None:
        self.setCursor(QCursor(Qt.ArrowCursor))
        self.setStyleSheet(get_drop_zone_style(filled=True))

    def set_file(self, path: str) -> None:
        self.current_path = path
        full_name = os.path.basename(os.path.normpath(path))
        self.label.setText(full_name)
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.setToolTip(path)
        self.clear_btn.show()
        self._apply_filled_style()

    def clear_file(self) -> None:
        self.current_path = None
        self.label.setText("Перетащите или добавьте файл Zapret")
        self.label.setAlignment(Qt.AlignCenter)
        self.setToolTip("")
        self.clear_btn.hide()
        self._apply_empty_style()

    def _on_clear(self) -> None:
        self.clear_file()
        self.path_cleared.emit()

    def mousePressEvent(self, event) -> None:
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

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            if not self.current_path:
                self._apply_empty_style(hover=True)

    def dragLeaveEvent(self, event) -> None:
        if not self.current_path:
            self._apply_empty_style(hover=False)

    def dropEvent(self, event) -> None:
        urls = event.mimeData().urls()
        if urls:
            local_path = urls[0].toLocalFile()
            if local_path:
                self.path_selected.emit(local_path)
        if not self.current_path:
            self._apply_empty_style(hover=False)


class PurpleCheckBox(QCheckBox):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMinimumHeight(24)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, event) -> None:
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