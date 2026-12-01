from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import QBuffer, QIODevice, QPoint, QRect, Qt, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QCursor,
    QGuiApplication,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QPolygon,
)
from PyQt5.QtWidgets import QWidget


def pixmap_to_png_bytes(pixmap: QPixmap) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    pixmap.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return data


def capture_primary_screen() -> QPixmap:
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return QPixmap()
    return screen.grabWindow(0)


def _create_dark_gray_cursor() -> QCursor:
    """Create a subtle dark-gray pointer cursor to indicate region capture is active."""
    pm = QPixmap(24, 24)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)

    arrow = QPolygon(
        [
            QPoint(2, 2),
            QPoint(2, 18),
            QPoint(6, 14),
            QPoint(10, 21),
            QPoint(12, 20),
            QPoint(8, 13),
            QPoint(14, 13),
        ]
    )
    painter.setBrush(QColor("#4B5563"))  # dark gray fill
    painter.setPen(QPen(QColor("#1F2937"), 1.2))  # darker gray outline
    painter.drawPolygon(arrow)
    painter.end()
    return QCursor(pm, 2, 2)


class RegionSelector(QWidget):
    """
    Discreet fullscreen region selector for 框选搜题 or 自定义悬浮位置:
    - No full-screen dim mask and no banner.
    - Only turns the cursor dark gray when active, with a very subtle hairline box while dragging.
    - Right-click or Esc cancels cleanly.
    """

    region_selected = pyqtSignal(bytes)
    rect_selected = pyqtSignal(QRect)
    cancelled = pyqtSignal()

    def __init__(
        self,
        screenshot: Optional[QPixmap] = None,
        rect_only: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._screenshot = screenshot or QPixmap()
        self._rect_only = rect_only
        self._dpr = (
            self._screenshot.devicePixelRatio()
            if (not self._screenshot.isNull() and self._screenshot.devicePixelRatio() > 0)
            else 1.0
        )
        self._start_pos: Optional[QPoint] = None
        self._current_pos: Optional[QPoint] = None
        self._dragging = False

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursor(_create_dark_gray_cursor())
        self.setMouseTracking(True)

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            self.setGeometry(screen.geometry())

    def _selection_rect(self) -> QRect:
        if self._start_pos is None or self._current_pos is None:
            return QRect()
        return QRect(self._start_pos, self._current_pos).normalized()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        # 1/255 alpha keeps the screen visually untouched while capturing all mouse events
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))

        sel = self._selection_rect()
        if self._dragging and sel.width() > 2 and sel.height() > 2:
            # Very subtle thin gray border only while dragging
            pen = QPen(QColor(100, 110, 120, 135), 1, Qt.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(sel)

        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.RightButton:
            self._cancel()
            return
        if event.button() == Qt.LeftButton:
            self._start_pos = event.pos()
            self._current_pos = self._start_pos
            self._dragging = True
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self._current_pos = event.pos()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.LeftButton or not self._dragging:
            return
        self._dragging = False
        self._current_pos = event.pos()
        sel = self._selection_rect()

        min_w, min_h = (48, 24) if self._rect_only else (8, 8)
        if sel.width() < min_w or sel.height() < min_h:
            self._cancel()
            return

        if self._rect_only:
            global_rect = QRect(self.mapToGlobal(sel.topLeft()), sel.size())
            self.close()
            self.rect_selected.emit(global_rect)
            return

        src_rect = QRect(
            int(sel.x() * self._dpr),
            int(sel.y() * self._dpr),
            int(sel.width() * self._dpr),
            int(sel.height() * self._dpr),
        ).intersected(self._screenshot.rect())

        cropped = self._screenshot.copy(src_rect)
        png_bytes = pixmap_to_png_bytes(cropped)
        self.close()
        self.region_selected.emit(png_bytes)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key_Escape:
            self._cancel()
        else:
            super().keyPressEvent(event)

    def _cancel(self) -> None:
        self.close()
        self.cancelled.emit()
