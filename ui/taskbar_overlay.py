from __future__ import annotations

import html
import re
from io import BytesIO
from typing import Optional, Tuple

from PIL import Image
from PyQt5.QtCore import QBuffer, QEasingCurve, QIODevice, QPoint, QPropertyAnimation, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QContextMenuEvent,
    QFont,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QTextBlockFormat,
    QTextCursor,
    QWheelEvent,
)
from PyQt5.QtWidgets import (
    QFrame,
    QMenu,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from config import AppConfig
from win32_utils import (
    MSG,
    TaskbarRect,
    WM_MOUSEWHEEL,
    get_taskbar_free_span_uia,
    get_taskbar_rect,
    get_visible_taskbar_window_signature,
    make_taskbar_overlay_window,
    raise_above_taskbar,
)
import ctypes

WM_POINTERWHEEL = 0x024E

# Math & logic Unicode symbols that Microsoft YaHei UI lacks natively (causing fallback to Cambria Math
# whose 4x-tall ascent/descent overflows selection highlights across lines). Segoe UI Symbol natively
# covers all of these glyphs with nearly identical line metrics to Microsoft YaHei UI.
_MATH_SYMBOL_RE = re.compile(
    r"([¬∨∧→←↔⇒⇐⇔∀∃⊑⊒≡⊓⊔⊥⊤⊨∈∉⊂⊆⊃⊇∪∩∅≤≥≠≈±×÷·√∫∬∮∑∏∞∂∇∠∥△∴∵□ΔΣ])"
)


def _text_to_crisp_symbol_html(text: str) -> str:
    """Escape plain text to HTML and render math/logic symbols in Segoe UI Symbol with normal line metrics."""
    if not text:
        return ""
    lines_html: list[str] = []
    for raw_line in text.splitlines():
        if not raw_line:
            lines_html.append("<p>&nbsp;</p>")
            continue
        escaped = html.escape(raw_line)
        styled = _MATH_SYMBOL_RE.sub(
            r'<span style="font-family: \'Segoe UI Symbol\', \'Lucida Sans Unicode\';">\1</span>',
            escaped,
        )
        lines_html.append(f"<p>{styled}</p>")
    return "".join(lines_html)
DRAG_SCROLL_SPEED_MULTIPLIER = 1.5


class _PassiveTextBrowser(QTextBrowser):
    """
    Read-only transparent text view supporting:
    - Drag-select text and copy it explicitly.
    - Double-click anywhere -> hide overlay (same as Space+Q).
    - Precision touchpad & mouse wheel slow scrolling.
    """

    double_clicked = pyqtSignal()
    selection_started = pyqtSignal()

    def __init__(self, on_wheel, wheel_scroll_rate, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._on_wheel = on_wheel
        self._wheel_scroll_rate = wheel_scroll_rate
        self._selection_anchor: Optional[int] = None
        self._drag_position = QPoint()
        self._edge_direction = 0
        self._edge_scroll_fraction = 0.0
        self._edge_scroll_timer = QTimer(self)
        self._edge_scroll_timer.setTimerType(Qt.PreciseTimer)
        self._edge_scroll_timer.setInterval(16)
        self._edge_scroll_timer.timeout.connect(self._scroll_selection_at_edge)
        self.setReadOnly(True)
        self.setOpenExternalLinks(False)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.NoFocus)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.viewport().setAutoFillBackground(False)
        self.document().setDocumentMargin(0.5)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        self.selection_started.emit()
        cursor = self.cursorForPosition(event.pos())
        self._selection_anchor = (
            self.textCursor().anchor() if event.modifiers() & Qt.ShiftModifier else cursor.position()
        )
        self._extend_selection(event.pos())
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._selection_anchor is not None and event.buttons() & Qt.LeftButton:
            self._drag_position = event.pos()
            self._extend_selection(self._drag_position)
            height = self.viewport().height()
            edge = min(8, height // 3)
            direction = -1 if event.y() < edge else 1 if event.y() >= height - edge else 0
            self._set_edge_scroll_direction(direction)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton and self._selection_anchor is not None:
            self._set_edge_scroll_direction(0)
            self._extend_selection(event.pos())
            self._selection_anchor = None
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _set_edge_scroll_direction(self, direction: int) -> None:
        if direction == self._edge_direction:
            return
        self._edge_direction = direction
        self._edge_scroll_fraction = 0.0
        if direction:
            self._edge_scroll_timer.start()
        else:
            self._edge_scroll_timer.stop()

    def _scroll_selection_at_edge(self) -> None:
        scroll_bar = self.verticalScrollBar()
        self._edge_scroll_fraction += (
            self._wheel_scroll_rate() * DRAG_SCROLL_SPEED_MULTIPLIER * self._edge_scroll_timer.interval()
        )
        pixels = int(self._edge_scroll_fraction)
        self._edge_scroll_fraction -= pixels
        previous = scroll_bar.value()
        scroll_bar.setValue(previous + pixels * self._edge_direction)
        if scroll_bar.value() != previous:
            self._extend_selection(self._drag_position)

    def hideEvent(self, event) -> None:
        self._set_edge_scroll_direction(0)
        self._selection_anchor = None
        super().hideEvent(event)

    def _extend_selection(self, position: QPoint) -> None:
        viewport = self.viewport()
        position = QPoint(
            max(0, min(position.x(), viewport.width() - 1)),
            max(0, min(position.y(), viewport.height() - 1)),
        )
        cursor = self.textCursor()
        cursor.setPosition(min(self._selection_anchor, self.document().characterCount() - 1))
        cursor.setPosition(self.cursorForPosition(position).position(), QTextCursor.KeepAnchor)
        scroll_bar = self.verticalScrollBar()
        scroll_position = scroll_bar.value()
        self.setTextCursor(cursor)
        scroll_bar.setValue(scroll_position)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._set_edge_scroll_direction(0)
            self._selection_anchor = None
            # Clear any selection so double-click hides cleanly without overwriting clipboard
            cursor = self.textCursor()
            cursor.clearSelection()
            self.setTextCursor(cursor)
            self.double_clicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def copy_selection(self) -> None:
        cursor = self.textCursor()
        if cursor.hasSelection():
            QGuiApplication.clipboard().setText(
                cursor.selectedText().replace("\u2029", "\n").replace("\u2028", "\n")
            )

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        menu = QMenu(self)
        copy_action = menu.addAction("复制")
        select_all_action = menu.addAction("全选")
        has_text = not self.document().isEmpty()
        copy_action.setEnabled(has_text)
        select_all_action.setEnabled(has_text)
        chosen = menu.exec_(event.globalPos())
        if chosen is copy_action:
            if self.textCursor().hasSelection():
                self.copy_selection()
            else:
                QGuiApplication.clipboard().setText(self.toPlainText())
        elif chosen is select_all_action:
            self.selection_started.emit()
            scroll_bar = self.verticalScrollBar()
            scroll_position = scroll_bar.value()
            self.selectAll()
            scroll_bar.setValue(scroll_position)
        menu.deleteLater()
        event.accept()

    def wheelEvent(self, event: QWheelEvent) -> None:
        # Support both precision touchpad pixelDelta and standard angleDelta
        pix_y = event.pixelDelta().y()
        ang_y = event.angleDelta().y()
        if pix_y != 0:
            # Convert pixelDelta to fractional wheel delta scale
            self._on_wheel(int(pix_y * 3))
            event.accept()
        elif ang_y != 0:
            self._on_wheel(ang_y)
            event.accept()
        else:
            event.ignore()


def _detect_taskbar_free_span(
    tb_x: int,
    tb_y: int,
    tb_w: int,
    tb_h: int,
    ignore_span: Optional[Tuple[int, int]] = None,
) -> Tuple[Optional[Tuple[int, int]], bool]:
    """
    Scan the Windows taskbar strip to find the cleanest empty horizontal span
    between the rightmost app icon and the system tray (right side).

    Returns ((free_left_rel, free_right_rel), is_dark_taskbar).
    Coordinates are relative to tb_x in logical pixels.
    """
    screen = QGuiApplication.primaryScreen()
    if screen is None or tb_w <= 0 or tb_h <= 0:
        return None, True

    pm = screen.grabWindow(0, tb_x, tb_y, tb_w, tb_h)
    if pm.isNull():
        return None, True

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    pm.save(buf, "BMP")
    raw = bytes(buf.data())
    buf.close()

    try:
        img = Image.open(BytesIO(raw)).convert("RGB")
    except Exception:
        return None, True

    w, h = img.size
    if w < 100 or h < 12:
        return None, True

    px = img.load()
    scale_x = w / float(tb_w)

    # Sample background color from the top/bottom quiet margin rows of the taskbar
    sample_ys = [max(0, min(h - 1, y)) for y in (1, 2, h - 2, h - 3)]
    rs, gs, bs = [], [], []
    step_s = max(1, w // 80)
    for x in range(0, w, step_s):
        for y in sample_ys:
            r, g, b = px[x, y]
            rs.append(r)
            gs.append(g)
            bs.append(b)
    rs.sort()
    gs.sort()
    bs.sort()
    bg_r = rs[len(rs) // 2]
    bg_g = gs[len(gs) // 2]
    bg_b = bs[len(bs) // 2]
    is_dark = (0.299 * bg_r + 0.587 * bg_g + 0.114 * bg_b) < 128

    # Scan the middle vertical band where taskbar icons & tray glyphs live
    y_start = max(2, int(h * 0.18))
    y_end = min(h - 2, int(h * 0.82))
    y_step = max(1, (y_end - y_start) // 12)

    ign_l = int(ignore_span[0] * scale_x) if ignore_span else -1
    ign_r = int(ignore_span[1] * scale_x) if ignore_span else -1

    # Classify each column (sampled every 2px for speed) as occupied or empty
    col_step = 2
    occupied = [False] * w
    threshold = 24
    for x in range(0, w, col_step):
        if ign_l <= x <= ign_r:
            # Treat our own currently drawn text area as empty during live re-scans
            continue
        is_occ = False
        for y in range(y_start, y_end, y_step):
            r, g, b = px[x, y]
            if (
                abs(r - bg_r) + abs(g - bg_g) + abs(b - bg_b)
            ) > threshold * 2:
                is_occ = True
                break
        if is_occ:
            for dx in range(col_step):
                if x + dx < w:
                    occupied[x + dx] = True

    # Find contiguous empty runs >= 120px wide
    spans: list[Tuple[int, int]] = []
    run_start: Optional[int] = None
    for x in range(w):
        if not occupied[x]:
            if run_start is None:
                run_start = x
        else:
            if run_start is not None:
                if x - run_start >= int(120 * scale_x):
                    spans.append((run_start, x))
                run_start = None
    if run_start is not None and w - run_start >= int(120 * scale_x):
        spans.append((run_start, w))

    if not spans:
        return None, is_dark

    # Choose the best truly empty span: prefer right side only if it's genuinely roomy;
    # otherwise automatically use the widest empty span (e.g. left of Start button when many apps are open).
    widest = max(spans, key=lambda s: s[1] - s[0])
    widest_w = widest[1] - widest[0]
    right_spans = [s for s in spans if s[0] >= w * 0.40]
    if right_spans:
        best_right = max(right_spans, key=lambda s: s[1] - s[0])
        best_right_w = best_right[1] - best_right[0]
        best = best_right if (best_right_w >= w * 0.22 or best_right_w >= widest_w * 0.75) else widest
    else:
        best = widest

    # Convert back to logical pixels with a proportional margin on both left & right sides
    pad = max(8, int(round(tb_h * 0.20)))
    left_log = int(round(best[0] / scale_x)) + pad
    right_log = int(round(best[1] / scale_x)) - pad
    if right_log - left_log < max(90, int(tb_w * 0.06)):
        return None, is_dark
    return (left_log, right_log), is_dark


def compute_three_line_metrics(taskbar_height: int) -> Tuple[int, int]:
    """
    Compute (font_px, line_height_px) so the taskbar overlay cleanly fits 3 compact lines
    across any resolution/DPI without clipping or overlap:
      40px -> font 10px, line 12px (3 lines = 36px)
      48px -> font 12px, line 15px (3 lines = 45px)
      60px -> font 15px, line 19px (3 lines = 57px)
      72px -> font 18px, line 23px (3 lines = 69px)
      96px -> font 25px, line 31px (3 lines = 93px)
    """
    overlay_h = max(30, taskbar_height - 2)
    content_h = max(27, overlay_h - 1)
    line_h = max(11, content_h // 3)
    font_px = max(9, min(28, int(round(line_h * 0.80))))
    return font_px, line_h


class TaskbarOverlay(QWidget):
    selection_changed = pyqtSignal(bool)
    """
    Ultra-minimal transparent text overlay pinned directly on top of the Windows taskbar.
    Adaptively detects existing taskbar icons and shifts right / shrinks to fit empty space.
    """

    geometry_updated = pyqtSignal(object)  # emits TaskbarRect (physical pixels) of this overlay
    hide_requested = pyqtSignal()  # emitted on double-click to hide (same as Space+Q)

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("taskbarOverlay")
        self._config = config
        self._target_scroll: float = 0.0
        self._is_dark_taskbar: bool = True
        self._current_rel_span: Optional[Tuple[int, int]] = None
        self._last_win_sig: Tuple[int, ...] = ()
        self._effective_font_px: int = 12
        self._effective_line_h: int = 15
        self._effective_scroll_px: int = 6

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self._build_ui()
        self._apply_style()

        # Smooth scroll animation for slow, jitter-free reading on the taskbar
        self._scroll_anim = QPropertyAnimation(
            self._text_view.verticalScrollBar(), b"value", self
        )
        self._scroll_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._text_view.selection_started.connect(self._scroll_anim.stop)

        # Keep pinned above the Windows taskbar
        self._pin_timer = QTimer(self)
        self._pin_timer.setInterval(400)
        self._pin_timer.timeout.connect(self._keep_above_taskbar)

        # Watch for newly opened/closed apps on the taskbar to adaptively dodge icons
        self._adapt_timer = QTimer(self)
        self._adapt_timer.setInterval(800)
        self._adapt_timer.timeout.connect(self._adaptive_relayout)

        # React automatically to monitor resolution / DPI / taskbar changes
        self._connect_screen_signals()

    def _connect_screen_signals(self) -> None:
        app_inst = QGuiApplication.instance()
        if app_inst is not None:
            app_inst.primaryScreenChanged.connect(self._on_screen_changed)
            app_inst.screenAdded.connect(self._on_screen_changed)
            app_inst.screenRemoved.connect(self._on_screen_changed)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            screen.geometryChanged.connect(self._on_screen_changed)
            screen.availableGeometryChanged.connect(self._on_screen_changed)
            screen.logicalDotsPerInchChanged.connect(self._on_screen_changed)

    def _on_screen_changed(self, *_args) -> None:
        if self.isVisible():
            QTimer.singleShot(200, lambda: self.isVisible() and self.sync_to_taskbar(live_rescan=True))

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 0, 4, 0)
        outer.setSpacing(0)

        self._text_view = _PassiveTextBrowser(self.scroll_by_wheel_delta, self._wheel_scroll_rate, self)
        self._text_view.double_clicked.connect(self.hide_requested.emit)
        self._text_view.copyAvailable.connect(self.selection_changed.emit)
        outer.addWidget(self._text_view)

    def copy_selection(self) -> None:
        if self.isVisible():
            self._text_view.copy_selection()

    def _apply_compact_block_format(self) -> None:
        cursor = self._text_view.textCursor()
        cursor.select(QTextCursor.Document)
        fmt = QTextBlockFormat()
        fmt.setLineHeight(self._effective_line_h, QTextBlockFormat.FixedHeight)
        fmt.setTopMargin(0)
        fmt.setBottomMargin(0)
        cursor.mergeBlockFormat(fmt)
        cursor.movePosition(QTextCursor.Start)
        self._text_view.setTextCursor(cursor)

    def _set_compact_text(self, text: str) -> None:
        self._text_view.setHtml(_text_to_crisp_symbol_html(text))
        self._apply_compact_block_format()

    def apply_config(self, config: AppConfig) -> None:
        self._config = config
        self._apply_style()
        self.sync_to_taskbar(live_rescan=self.isVisible())

    def _apply_style(self, taskbar_height: Optional[int] = None) -> None:
        alpha = max(0.35, min(1.0, float(self._config.overlay_opacity)))
        text_alpha = int(alpha * 240)

        if taskbar_height is None:
            box = self._get_taskbar_logical_box()
            taskbar_height = box[3] if box else 48

        auto_font, auto_line_h = compute_three_line_metrics(taskbar_height)
        if int(self._config.font_size) > 0:
            font_size = max(9, min(32, int(self._config.font_size)))
        else:
            font_size = auto_font

        if int(self._config.line_height_px) > 0:
            line_h = max(10, min(48, int(self._config.line_height_px)))
        elif int(self._config.font_size) > 0:
            line_h = max(font_size + 2, int(round(font_size * 1.24)))
        else:
            line_h = auto_line_h

        self._effective_font_px = font_size
        self._effective_line_h = line_h
        if int(self._config.scroll_step_px) > 0:
            self._effective_scroll_px = max(2, int(self._config.scroll_step_px))
        else:
            # ~0.42 of one line height per scroll step -> uniformly slow across all DPIs
            self._effective_scroll_px = max(3, int(round(line_h * 0.42)))

        font = QFont("Microsoft YaHei UI", font_size)
        font.setPixelSize(font_size)
        self._text_view.setFont(font)

        gray = int(self._config.text_gray_level)
        if 0 <= gray <= 255:
            text_color = f"rgba({gray}, {gray}, {gray}, {text_alpha})"
        elif self._is_dark_taskbar:
            text_color = f"rgba(148, 156, 168, {text_alpha})"
        else:
            text_color = f"rgba(82, 88, 98, {text_alpha})"

        self.setStyleSheet(
            f"""
            QWidget#taskbarOverlay {{
                background-color: rgba(0, 0, 0, 1);
            }}
            QTextBrowser {{
                background: transparent;
                border: none;
                color: {text_color};
                selection-background-color: rgba(10, 132, 255, 145);
                selection-color: #FFFFFF;
                font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
                font-size: {font_size}px;
                padding: 0px;
                margin: 0px;
            }}
            """
        )
        if self._text_view.toPlainText():
            self._apply_compact_block_format()

    def show_loading(self, message: str = "正在搜题...") -> None:
        self._set_compact_text(message)
        self._reset_scroll()
        self.show_on_taskbar()

    def set_result_text(self, text: str, is_error: bool = False) -> None:
        """Update displayed text and reset scroll without changing visibility."""
        self._set_compact_text(text)
        self._reset_scroll()

    def show_result(self, text: str, is_error: bool = False) -> None:
        self.set_result_text(text, is_error=is_error)
        self.show_on_taskbar()

    def _reset_scroll(self) -> None:
        self._scroll_anim.stop()
        sb = self._text_view.verticalScrollBar()
        sb.setValue(0)
        self._target_scroll = 0.0

    def paintEvent(self, _event) -> None:
        # Paint 1/255 alpha fill explicitly so Windows Precision Touchpad & mouse hit-testing
        # reliably deliver WM_MOUSEWHEEL / WM_POINTERWHEEL to this overlay without passing through.
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))
        painter.end()

    def nativeEvent(self, eventType, message):
        if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = MSG.from_address(int(message))
            if msg.message in (WM_MOUSEWHEEL, WM_POINTERWHEEL):
                raw_delta = (int(msg.wParam) >> 16) & 0xFFFF
                delta = ctypes.c_short(raw_delta).value
                if delta != 0:
                    self.scroll_by_wheel_delta(delta)
                    return True, 0
        return super().nativeEvent(eventType, message)

    def wheelEvent(self, event: QWheelEvent) -> None:
        pix_y = event.pixelDelta().y()
        ang_y = event.angleDelta().y()
        if pix_y != 0:
            self.scroll_by_wheel_delta(int(pix_y * 4))
            event.accept()
        elif ang_y != 0:
            self.scroll_by_wheel_delta(ang_y)
            event.accept()
        else:
            event.ignore()

    def _wheel_scroll_duration(self) -> int:
        return max(30, int(self._config.smooth_scroll_ms))

    def _wheel_scroll_rate(self) -> float:
        return max(2, self._effective_scroll_px) / self._wheel_scroll_duration()

    def scroll_by_wheel_delta(self, delta: int) -> None:
        """
        Very slow, smooth scrolling driven by:
        - Precision touchpad two-finger swipe (high-frequency small deltas, |delta| < 120):
          accumulates fractional pixels directly without restarting animations (zero stall).
        - Discrete mouse wheel notches & W/S/Up/Down keys (|delta| >= 120):
          uses smooth OutCubic animation for jitter-free reading.
        """
        if not self.isVisible():
            return
        sb = self._text_view.verticalScrollBar()
        if sb.maximum() <= 0:
            return

        step_px = max(2, self._effective_scroll_px)

        # Precision touchpad: high-frequency fractional events -> direct float accumulation
        if abs(delta) < 120:
            pixel_shift = -(delta / 120.0) * step_px * 1.6
            if self._scroll_anim.state() == QPropertyAnimation.Running:
                self._scroll_anim.stop()
                self._target_scroll = float(sb.value())
            self._target_scroll = max(
                0.0, min(float(sb.maximum()), self._target_scroll + pixel_shift)
            )
            sb.setValue(int(round(self._target_scroll)))
            return

        pixel_shift = -(delta / 120.0) * step_px

        # Discrete mouse wheel / keyboard step -> smooth slow animation
        if self._scroll_anim.state() != QPropertyAnimation.Running:
            self._target_scroll = float(sb.value())

        self._target_scroll = max(
            0.0, min(float(sb.maximum()), self._target_scroll + pixel_shift)
        )
        target_int = int(round(self._target_scroll))

        self._scroll_anim.stop()
        self._scroll_anim.setDuration(self._wheel_scroll_duration())
        self._scroll_anim.setStartValue(sb.value())
        self._scroll_anim.setEndValue(target_int)
        self._scroll_anim.start()

    def _get_taskbar_logical_box(self) -> Optional[Tuple[int, int, int, int]]:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return None
        geo = screen.geometry()
        avail = screen.availableGeometry()
        dpr = screen.devicePixelRatio() or 1.0

        if avail.bottom() < geo.bottom():
            return (geo.left(), avail.bottom() + 1, geo.width(), geo.bottom() - avail.bottom())
        if avail.top() > geo.top():
            return (geo.left(), geo.top(), geo.width(), avail.top() - geo.top())

        tb_phys = get_taskbar_rect()
        if tb_phys and tb_phys.width > 0 and tb_phys.height > 0:
            return (
                int(round(tb_phys.left / dpr)),
                int(round(tb_phys.top / dpr)),
                int(round(tb_phys.width / dpr)),
                int(round(tb_phys.height / dpr)),
            )
        tb_h = 48
        return (geo.left(), geo.bottom() - tb_h + 1, geo.width(), tb_h)

    def get_current_taskbar_physical_rect(self) -> Optional[TaskbarRect]:
        """Return physical pixel rect of the Windows taskbar for the mouse wheel hook."""
        tb = get_taskbar_rect()
        if tb and tb.width > 0 and tb.height > 0:
            return tb
        box = self._get_taskbar_logical_box()
        if box is None:
            return None
        screen = QGuiApplication.primaryScreen()
        dpr = (screen.devicePixelRatio() or 1.0) if screen else 1.0
        x, y, w, h = box
        return TaskbarRect(
            int(round(x * dpr)),
            int(round(y * dpr)),
            int(round((x + w) * dpr)),
            int(round((y + h) * dpr)),
        )

    def get_overlay_physical_rect(self) -> Optional[TaskbarRect]:
        """Return physical pixel rect of this answer overlay window for hover-scroll hit testing."""
        screen = QGuiApplication.primaryScreen()
        dpr = (screen.devicePixelRatio() or 1.0) if screen else 1.0
        geo = self.geometry()
        if geo.width() <= 0 or geo.height() <= 0:
            return None
        return TaskbarRect(
            int(round(geo.left() * dpr)),
            int(round(geo.top() * dpr)),
            int(round((geo.left() + geo.width()) * dpr)),
            int(round((geo.top() + geo.height()) * dpr)),
        )

    def get_active_wheel_physical_rect(self) -> Optional[TaskbarRect]:
        """Return the physical rect where mouse wheel scrolling should be captured."""
        if self._has_custom_rect():
            return self.get_overlay_physical_rect()
        return self.get_current_taskbar_physical_rect()

    def _has_custom_rect(self) -> bool:
        r = self._config.custom_overlay_rect
        return isinstance(r, list) and len(r) == 4 and r[2] >= 48 and r[3] >= 24

    def _sample_region_is_dark(self, x: int, y: int, w: int, h: int) -> bool:
        """Sample median luminance behind a custom floating rect to pick readable text color."""
        screen = QGuiApplication.primaryScreen()
        if screen is None or w <= 0 or h <= 0:
            return True
        pm = screen.grabWindow(0, x, y, w, h)
        if pm.isNull():
            return True
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        pm.save(buf, "BMP")
        raw = bytes(buf.data())
        buf.close()
        try:
            img = Image.open(BytesIO(raw)).convert("RGB")
            small = img.resize((24, 12))
            pixels = list(small.getdata())
            lums = sorted(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in pixels)
            return lums[len(lums) // 2] < 135
        except Exception:
            return True

    def sync_to_taskbar(self, live_rescan: bool = False) -> None:
        """
        Place this transparent text overlay either at the user's custom floating rect
        (Space+R) or adaptively inside the widest empty region of the Windows taskbar.
        """
        box = self._get_taskbar_logical_box()
        if box is None:
            return
        tb_x, tb_y, tb_w, tb_h = box

        # --- Custom Floating Position Mode (Space+R) ---
        if self._has_custom_rect():
            screen = QGuiApplication.primaryScreen()
            geo = screen.geometry() if screen is not None else None
            cx, cy, cw, ch = [int(v) for v in self._config.custom_overlay_rect]  # type: ignore[union-attr]
            if geo is not None:
                cw = max(80, min(cw, geo.width()))
                ch = max(28, min(ch, geo.height()))
                cx = max(geo.left(), min(cx, geo.right() - cw + 1))
                cy = max(geo.top(), min(cy, geo.bottom() - ch + 1))

            is_dark = self._is_dark_taskbar
            if not live_rescan:
                is_dark = self._sample_region_is_dark(cx, cy, cw, ch)

            auto_font, auto_line_h = compute_three_line_metrics(tb_h)
            desired_font = (
                max(9, min(32, int(self._config.font_size)))
                if int(self._config.font_size) > 0
                else auto_font
            )
            if int(self._config.line_height_px) > 0:
                desired_line_h = max(10, min(48, int(self._config.line_height_px)))
            elif int(self._config.font_size) > 0:
                desired_line_h = max(desired_font + 2, int(round(desired_font * 1.24)))
            else:
                desired_line_h = auto_line_h

            if (
                is_dark != self._is_dark_taskbar
                or desired_font != self._effective_font_px
                or desired_line_h != self._effective_line_h
            ):
                self._is_dark_taskbar = is_dark
                self._apply_style(taskbar_height=tb_h)

            if (
                abs(self.x() - cx) > 1
                or abs(self.y() - cy) > 1
                or abs(self.width() - cw) > 1
                or abs(self.height() - ch) > 1
            ):
                self.setFixedSize(cw, ch)
                self.move(cx, cy)

            self._adapt_timer.stop()
            self.geometry_updated.emit(self.get_overlay_physical_rect())

            hwnd = int(self.winId())
            make_taskbar_overlay_window(hwnd)
            raise_above_taskbar(hwnd)
            return

        # --- Taskbar Adaptive Mode (Default / Space+T Reset) ---

        pad = max(8, int(round(tb_h * 0.20)))
        free_span = get_taskbar_free_span_uia(tb_w, pad=pad)
        is_dark = self._is_dark_taskbar

        # On first show (not live_rescan) or if UIA is unavailable, also sample dark/light & fallback span
        if free_span is None or not live_rescan:
            pixel_span, is_dark = _detect_taskbar_free_span(
                tb_x,
                tb_y,
                tb_w,
                tb_h,
                ignore_span=self._current_rel_span if live_rescan else None,
            )
            if free_span is None:
                free_span = pixel_span

        self._last_win_sig = get_visible_taskbar_window_signature()

        auto_font, auto_line_h = compute_three_line_metrics(tb_h)
        desired_font = (
            max(9, min(32, int(self._config.font_size)))
            if int(self._config.font_size) > 0
            else auto_font
        )
        if int(self._config.line_height_px) > 0:
            desired_line_h = max(10, min(48, int(self._config.line_height_px)))
        elif int(self._config.font_size) > 0:
            desired_line_h = max(desired_font + 2, int(round(desired_font * 1.24)))
        else:
            desired_line_h = auto_line_h
        if (
            is_dark != self._is_dark_taskbar
            or desired_font != self._effective_font_px
            or desired_line_h != self._effective_line_h
        ):
            self._is_dark_taskbar = is_dark
            self._apply_style(taskbar_height=tb_h)

        ratio = max(0.20, min(1.0, float(self._config.overlay_width_ratio)))
        preferred_w = max(220, int(tb_w * ratio))
        h = max(30, tb_h - 2)
        y = tb_y + (tb_h - h) // 2

        if free_span is not None:
            free_l, free_r = free_span
            avail_w = max(120, free_r - free_l)
            # Fill up to the maximum available free width (capped only if user manually lowered ratio < 1.0)
            w = avail_w if ratio >= 0.99 else min(preferred_w, avail_w)
            align = (self._config.overlay_align or "right").lower()
            if align == "left":
                rel_x = free_l
            elif align == "center":
                rel_x = free_l + (avail_w - w) // 2
            else:
                rel_x = free_r - w
        else:
            # Conservative fallback: left-side margin before centered Win11 icons
            w = min(preferred_w, max(160, int(tb_w * 0.22)))
            rel_x = max(8, pad)

        x = tb_x + rel_x
        self._current_rel_span = (rel_x, rel_x + w)

        # Only update geometry if changed meaningfully (prevents jitter)
        if (
            abs(self.x() - x) > 3
            or abs(self.y() - y) > 2
            or abs(self.width() - w) > 6
            or abs(self.height() - h) > 2
        ):
            self.setFixedSize(w, h)
            self.move(x, y)

        self.geometry_updated.emit(self.get_overlay_physical_rect())

        hwnd = int(self.winId())
        make_taskbar_overlay_window(hwnd)
        raise_above_taskbar(hwnd)

    def show_on_taskbar(self) -> None:
        self.sync_to_taskbar(live_rescan=self.isVisible())
        if not self.isVisible():
            self.show()
        self.raise_()
        hwnd = int(self.winId())
        make_taskbar_overlay_window(hwnd)
        raise_above_taskbar(hwnd)
        if not self._pin_timer.isActive():
            self._pin_timer.start()
        if not self._has_custom_rect() and not self._adapt_timer.isActive():
            self._adapt_timer.start()

    def hide_overlay(self) -> None:
        self._pin_timer.stop()
        self._adapt_timer.stop()
        self.hide()

    def _keep_above_taskbar(self) -> None:
        if not self.isVisible():
            self._pin_timer.stop()
            return
        raise_above_taskbar(int(self.winId()))

    def _adaptive_relayout(self) -> None:
        if not self.isVisible() or self._has_custom_rect():
            self._adapt_timer.stop()
            return
        # UIA query is zero-flicker and ~3ms, so poll directly to catch newly opened,
        # closed, pinned, or animated taskbar icons immediately.
        self.sync_to_taskbar(live_rescan=True)
