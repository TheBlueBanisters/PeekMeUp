from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

from PyQt5.QtCore import QObject, QRect, Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import QAction, QActionGroup, QApplication, QMenu, QSystemTrayIcon

from config import AGY_MODELS, CODEX_MODELS, EFFORT_LABELS, AppConfig, ensure_prompt_file
from services.solver import SolverResult, create_solver
from ui.region_selector import (
    RegionSelector,
    capture_primary_screen,
    pixmap_to_png_bytes,
)
from ui.settings_dialog import OpenAIApiDialog
from ui.taskbar_overlay import TaskbarOverlay
from win32_utils import (
    GlobalHotkeyManager,
    SingleInstanceGuard,
    SpaceChordWatcher,
    TaskbarWheelWatcher,
    attach_hidden_console,
    is_space_chord,
    parse_space_chord,
)

HOTKEY_ID_FULLSCREEN = 1001
HOTKEY_ID_REGION = 1002
HOTKEY_ID_TOGGLE = 1003
HOTKEY_ID_CUSTOM_POS = 1004
HOTKEY_ID_RESET_POS = 1005


def _resource_path(rel_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel_path


def create_tray_icon() -> QIcon:
    """Load custom PeekMeUp logo icon (ICO/PNG), with painted fallback."""
    for rel in ("assets/logo.ico", "assets/logo.png"):
        p = _resource_path(rel)
        if p.exists():
            icon = QIcon(str(p))
            if not icon.isNull():
                return icon

    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(QColor("#0F172A"))
    painter.setPen(QColor("#38BDF8"))
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)

    font = QFont("Segoe UI", 28, QFont.Bold)
    painter.setFont(font)
    painter.setPen(QColor("#F8FAFC"))
    painter.drawText(pm.rect(), Qt.AlignCenter, "P")
    painter.end()
    return QIcon(pm)


class SolverWorker(QThread):
    finished_result = pyqtSignal(int, object)  # emits (request_seq, SolverResult)

    def __init__(
        self,
        request_seq: int,
        config: AppConfig,
        image_bytes: bytes,
        mode_label: str,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._request_seq = request_seq
        self._config = config
        self._image_bytes = image_bytes
        self._mode_label = mode_label

    def run(self) -> None:
        solver = create_solver(self._config)
        result = solver.solve(self._image_bytes, self._mode_label)
        self.finished_result.emit(self._request_seq, result)


def _get_ui_scale() -> float:
    """Scale UI chrome proportionally to taskbar height (1.0 on 1080p@100%, 1.5 on 2.5K@150%, 2.0 on 4K@200%)."""
    screen = QApplication.primaryScreen()
    if screen is None:
        return 1.0
    geo = screen.geometry()
    avail = screen.availableGeometry()
    tb_h = max(0, geo.bottom() - avail.bottom())
    if tb_h <= 0:
        tb_h = 48
    return max(1.0, min(2.4, tb_h / 48.0))


def _build_apple_menu_qss(scale: float) -> str:
    font_px = int(round(14 * scale))
    header_px = int(round(12 * scale))
    radius = int(round(10 * scale))
    item_radius = int(round(6 * scale))
    pad = int(round(5 * scale))
    pad_v = int(round(5 * scale))
    pad_l = int(round(24 * scale))
    pad_r = int(round(20 * scale))
    ind_sz = int(round(8 * scale))
    ind_r = ind_sz // 2
    ind_left = int(round(9 * scale))
    return f"""
QMenu {{
    background-color: #1E1E22;
    border: 1px solid #3A3A42;
    border-radius: {radius}px;
    padding: {pad}px;
    color: #F5F5F7;
    font-family: "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
    font-size: {font_px}px;
}}
QMenu::item {{
    background-color: #1E1E22;
    padding: {pad_v}px {pad_r}px {pad_v}px {pad_l}px;
    margin: 1px 0px;
    border-radius: {item_radius}px;
}}
QMenu::item:selected {{
    background-color: #0A84FF;
    color: #FFFFFF;
}}
QMenu::item:disabled {{
    background-color: #1E1E22;
    color: #8E8E98;
    font-size: {header_px}px;
    padding: {pad_v}px {int(round(10 * scale))}px;
}}
QMenu::separator {{
    height: 1px;
    background: #33333A;
    margin: {int(round(4 * scale))}px {int(round(6 * scale))}px;
}}
QMenu::indicator {{
    width: {ind_sz}px;
    height: {ind_sz}px;
    left: {ind_left}px;
}}
QMenu::indicator:checked {{
    background-color: #38BDF8;
    border-radius: {ind_r}px;
    border: 2px solid #FFFFFF;
}}
QMenu::right-arrow {{
    width: {int(round(8 * scale))}px;
    height: {int(round(8 * scale))}px;
    right: {int(round(8 * scale))}px;
}}
"""


def _style_apple_menu(menu: QMenu) -> QMenu:
    scale = _get_ui_scale()
    font = QFont("Noto Sans SC")
    font.setPixelSize(int(round(14 * scale)))
    menu.setFont(font)
    menu.setWindowFlags(
        menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
    )
    menu.setAttribute(Qt.WA_TranslucentBackground, True)
    menu.setStyleSheet(_build_apple_menu_qss(scale))
    return menu


class PeekMeUpApp(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self._app = app
        self._config = AppConfig.load()
        ensure_prompt_file()
        self._selector: Optional[RegionSelector] = None
        self._workers: list[SolverWorker] = []
        self._request_seq: int = 0
        self._was_visible_before_capture = False

        # Core UI: Taskbar overlay
        self._overlay = TaskbarOverlay(self._config)
        self._overlay.hide_requested.connect(self.toggle_overlay)

        # Low-level mouse wheel watcher for slow scrolling over the taskbar / custom floating rect
        self._wheel_watcher = TaskbarWheelWatcher(self)
        self._wheel_watcher.set_taskbar_rect(
            self._overlay.get_active_wheel_physical_rect()
        )
        self._wheel_watcher.wheel_scrolled.connect(self._overlay.scroll_by_wheel_delta)
        self._wheel_watcher.start()

        # Global Windows hotkeys (standard Ctrl/Alt/Shift combos)
        self._hotkeys = GlobalHotkeyManager()
        self._app.installNativeEventFilter(self._hotkeys)

        # Space+<key> chord watcher & hover W/S/Up/Down scroll watcher
        self._chord_callbacks = {
            HOTKEY_ID_FULLSCREEN: self.trigger_fullscreen_search,
            HOTKEY_ID_REGION: self.trigger_region_search,
            HOTKEY_ID_TOGGLE: self.toggle_overlay,
            HOTKEY_ID_CUSTOM_POS: self.trigger_custom_position,
            HOTKEY_ID_RESET_POS: self.reset_overlay_position,
        }
        self._space_watcher = SpaceChordWatcher(hold_threshold_sec=0.14, parent=self)
        self._space_watcher.chord_triggered.connect(self._on_space_chord)
        self._space_watcher.scroll_key_pressed.connect(self._overlay.scroll_by_wheel_delta)
        self._space_watcher.copy_key_pressed.connect(self._overlay.copy_selection)
        self._overlay.selection_changed.connect(self._space_watcher.set_copy_available)
        self._overlay.geometry_updated.connect(self._on_overlay_geometry_updated)
        self._space_watcher.start()

        # System tray icon
        self._tray = QSystemTrayIcon(create_tray_icon(), self)
        self._backend_actions: Dict[str, QAction] = {}
        self._agy_actions: Dict[Tuple[str, str], QAction] = {}
        self._codex_actions: Dict[Tuple[str, str], QAction] = {}
        self._build_tray_menu()
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

        self._register_all_hotkeys()
        self._show_welcome_overlay()

    def _build_tray_menu(self) -> None:
        menu = _style_apple_menu(QMenu())
        self._tray_menu = menu  # keep reference alive

        # Current status header (disabled info item)
        self._act_status = QAction(self)
        self._act_status.setEnabled(False)
        menu.addAction(self._act_status)
        menu.addSeparator()

        # --- Backend Switcher Submenu ---
        backend_menu = _style_apple_menu(menu.addMenu("切换搜题引擎"))
        backend_group = QActionGroup(self)
        backend_group.setExclusive(True)
        for key, label in (
            ("agy", "agy CLI"),
            ("codex", "Codex CLI"),
            ("openai", "OpenAI API"),
            ("mock", "固定占位测试"),
        ):
            act = QAction(label, self, checkable=True)
            act.triggered.connect(lambda _checked, k=key: self._select_backend(k))
            backend_group.addAction(act)
            backend_menu.addAction(act)
            self._backend_actions[key] = act

        # --- agy CLI Model & Effort Submenu ---
        agy_menu = _style_apple_menu(menu.addMenu("agy 模型与思考强度"))
        agy_group = QActionGroup(self)
        agy_group.setExclusive(True)
        for model_name, spec in AGY_MODELS.items():
            sub = _style_apple_menu(agy_menu.addMenu(model_name))
            for effort in spec["efforts"]:  # type: ignore[index]
                label = EFFORT_LABELS.get(effort, effort)
                act = QAction(label, self, checkable=True)
                act.triggered.connect(
                    lambda _checked, m=model_name, e=effort: self._select_agy_model(m, e)
                )
                agy_group.addAction(act)
                sub.addAction(act)
                self._agy_actions[(model_name, effort)] = act

        # --- Codex CLI Model & Effort Submenu ---
        codex_menu = _style_apple_menu(menu.addMenu("Codex 模型与思考强度"))
        codex_group = QActionGroup(self)
        codex_group.setExclusive(True)
        for model_name, spec in CODEX_MODELS.items():
            sub = _style_apple_menu(codex_menu.addMenu(model_name))
            for effort in spec["efforts"]:  # type: ignore[index]
                label = EFFORT_LABELS.get(effort, effort)
                act = QAction(label, self, checkable=True)
                act.triggered.connect(
                    lambda _checked, m=model_name, e=effort: self._select_codex_model(m, e)
                )
                codex_group.addAction(act)
                sub.addAction(act)
                self._codex_actions[(model_name, effort)] = act

        act_prompt_cfg = QAction("编辑提示词模板...", self)
        act_prompt_cfg.triggered.connect(self.open_prompt_file)
        menu.addAction(act_prompt_cfg)

        act_openai_cfg = QAction("通用设置...", self)
        act_openai_cfg.triggered.connect(self.open_openai_settings)
        menu.addAction(act_openai_cfg)

        menu.addSeparator()

        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self.shutdown)
        menu.addAction(act_quit)

        self._tray.setContextMenu(menu)
        self._refresh_menu_state()

    def _refresh_menu_state(self) -> None:
        summary = self._config.backend_summary()
        self._act_status.setText(f"当前：{summary}")
        self._tray.setToolTip(f"PeekMeUp · {summary}")

        for key, act in self._backend_actions.items():
            act.setChecked(key == self._config.solver_backend)

        for (m, e), act in self._agy_actions.items():
            act.setChecked(m == self._config.agy_model and e == self._config.agy_effort)

        for (m, e), act in self._codex_actions.items():
            act.setChecked(m == self._config.codex_model and e == self._config.codex_effort)

    def _select_backend(self, backend: str) -> None:
        self._config.solver_backend = backend
        self._config.save()
        self._refresh_menu_state()

    def _select_agy_model(self, model_name: str, effort: str) -> None:
        self._config.solver_backend = "agy"
        self._config.agy_model = model_name
        self._config.agy_effort = effort
        self._config.save()
        self._refresh_menu_state()

    def _select_codex_model(self, model_name: str, effort: str) -> None:
        self._config.solver_backend = "codex"
        self._config.codex_model = model_name
        self._config.codex_effort = effort
        self._config.save()
        self._refresh_menu_state()

    def _on_overlay_geometry_updated(self, rect) -> None:
        self._space_watcher.set_hover_scroll_target(self._overlay.isVisible(), rect)
        self._wheel_watcher.set_taskbar_rect(
            self._overlay.get_active_wheel_physical_rect()
        )

    def _on_space_chord(self, hotkey_id: int) -> None:
        cb = self._chord_callbacks.get(hotkey_id)
        if cb is not None:
            cb()

    def _register_all_hotkeys(self) -> None:
        self._hotkeys.unregister_all()
        space_bindings: dict[int, int] = {}
        errors = []

        items = [
            (HOTKEY_ID_FULLSCREEN, self._config.hotkey_fullscreen, self.trigger_fullscreen_search),
            (HOTKEY_ID_REGION, self._config.hotkey_region, self.trigger_region_search),
            (HOTKEY_ID_TOGGLE, self._config.hotkey_toggle, self.toggle_overlay),
            (HOTKEY_ID_CUSTOM_POS, self._config.hotkey_custom_pos, self.trigger_custom_position),
            (HOTKEY_ID_RESET_POS, self._config.hotkey_reset_pos, self.reset_overlay_position),
        ]

        for hid, shortcut, cb in items:
            if is_space_chord(shortcut):
                try:
                    vk = parse_space_chord(shortcut)
                    space_bindings[vk] = hid
                except ValueError as exc:
                    errors.append(str(exc))
            else:
                ok, err = self._hotkeys.register(hid, shortcut, cb)
                if not ok:
                    errors.append(err)

        self._space_watcher.set_bindings(space_bindings)

        if errors:
            self._tray.showMessage(
                "PeekMeUp 快捷键提示",
                "\n".join(errors),
                QSystemTrayIcon.Warning,
                4000,
            )

    def _show_welcome_overlay(self) -> None:
        welcome = (
            f"【就绪 · {self._config.backend_summary()}】按住空格配合 Q 显隐、W 全屏、E 框选、R 自定义位置、T 复位；悬停此处支持触控板双指滑动、鼠标滚轮以及 W/S/↑/↓ 慢速翻滚。\n"
            f"【英文】\n"
            f"1. Answer: B. Stack. Reason: A stack strictly follows LIFO (Last In, First Out), whereas a queue follows FIFO.\n"
            f"2. Answer: True. Reason: Binary search halves the search range at each step, requiring a sorted array for O(log n) time.\n"
            f"3. Answer: C. Reason: A primary key enforces both uniqueness and NOT NULL constraints to uniquely identify every row.\n"
            f"【中文】\n"
            f"1. 答案：B. Stack（栈） 依据：栈严格遵循后进先出（LIFO）原则，最后入栈的元素最先弹出，而队列遵循先进先出（FIFO）。\n"
            f"2. 答案：对 依据：二分查找每次将搜索区间折半，前提条件是目标序列必须有序，时间复杂度为 O(log n)。\n"
            f"3. 答案：C 依据：在关系型数据库中，主键（Primary Key）同时具备唯一性与非空约束，用于唯一标识表中的每一行记录。"
        )
        self._overlay.show_result(welcome)
        self._wheel_watcher.set_taskbar_rect(
            self._overlay.get_active_wheel_physical_rect()
        )
        self._wheel_watcher.set_active(True)
        self._space_watcher.set_hover_scroll_target(
            True, self._overlay.get_overlay_physical_rect()
        )

    def _set_overlay_visible(self, visible: bool) -> None:
        if visible:
            self._overlay.show_on_taskbar()
            self._wheel_watcher.set_taskbar_rect(
                self._overlay.get_active_wheel_physical_rect()
            )
            self._wheel_watcher.set_active(True)
            self._space_watcher.set_hover_scroll_target(
                True, self._overlay.get_overlay_physical_rect()
            )
        else:
            self._overlay.hide_overlay()
            self._wheel_watcher.set_active(False)
            self._space_watcher.set_hover_scroll_target(False)

    def toggle_overlay(self) -> None:
        self._set_overlay_visible(not self._overlay.isVisible())

    def trigger_fullscreen_search(self) -> None:
        if self._selector is not None:
            return
        self._was_visible_before_capture = self._overlay.isVisible()
        if self._was_visible_before_capture:
            self._set_overlay_visible(False)
        QTimer.singleShot(70, self._do_fullscreen_capture)

    def _do_fullscreen_capture(self) -> None:
        pixmap = capture_primary_screen()
        if pixmap.isNull():
            if self._was_visible_before_capture:
                self._overlay.show_result("全屏截图失败，请重试。", is_error=True)
                self._wheel_watcher.set_active(True)
                self._space_watcher.set_hover_scroll_target(
                    True, self._overlay.get_overlay_physical_rect()
                )
            else:
                self._overlay.set_result_text("全屏截图失败，请重试。", is_error=True)
            return
        png_bytes = pixmap_to_png_bytes(pixmap)
        self._start_solve(png_bytes, "全屏搜题")

    def trigger_region_search(self) -> None:
        if self._selector is not None:
            return
        self._was_visible_before_capture = self._overlay.isVisible()
        if self._was_visible_before_capture:
            self._set_overlay_visible(False)
        QTimer.singleShot(70, self._open_region_selector)

    def _open_region_selector(self) -> None:
        pixmap = capture_primary_screen()
        if pixmap.isNull():
            if self._was_visible_before_capture:
                self._set_overlay_visible(True)
            return

        selector = RegionSelector(pixmap)
        self._selector = selector
        selector.region_selected.connect(self._on_region_selected)
        selector.cancelled.connect(self._on_region_cancelled)
        selector.show()
        selector.activateWindow()
        selector.raise_()

    def _on_region_selected(self, png_bytes: bytes) -> None:
        self._selector = None
        self._start_solve(png_bytes, "框选搜题")

    def _on_region_cancelled(self) -> None:
        self._selector = None
        if self._was_visible_before_capture:
            self._set_overlay_visible(True)

    def trigger_custom_position(self) -> None:
        """Space+R: let user drag a custom floating display area anywhere on screen."""
        if self._selector is not None:
            return
        self._was_visible_before_capture = self._overlay.isVisible()
        if self._was_visible_before_capture:
            self._set_overlay_visible(False)
        QTimer.singleShot(50, self._open_position_selector)

    def _open_position_selector(self) -> None:
        selector = RegionSelector(rect_only=True)
        self._selector = selector
        selector.rect_selected.connect(self._on_custom_position_selected)
        selector.cancelled.connect(self._on_region_cancelled)
        selector.show()
        selector.activateWindow()
        selector.raise_()

    def _on_custom_position_selected(self, rect: QRect) -> None:
        self._selector = None
        self._config.custom_overlay_rect = [
            rect.x(),
            rect.y(),
            rect.width(),
            rect.height(),
        ]
        self._config.save()
        self._overlay.apply_config(self._config)
        self._set_overlay_visible(True)

    def reset_overlay_position(self) -> None:
        """Space+T: reset display position back to the Windows taskbar."""
        self._config.custom_overlay_rect = None
        self._config.save()
        self._overlay.apply_config(self._config)
        self._set_overlay_visible(True)

    def _start_solve(self, image_bytes: bytes, mode_label: str) -> None:
        self._request_seq += 1
        seq = self._request_seq
        loading_text = f"正在调用 {self._config.backend_summary()} 进行{mode_label}..."
        if self._was_visible_before_capture:
            self._overlay.show_loading(loading_text)
            self._wheel_watcher.set_active(True)
            self._space_watcher.set_hover_scroll_target(
                True, self._overlay.get_overlay_physical_rect()
            )
        else:
            # Stay completely hidden when user triggered search while hidden;
            # stage the loading text silently so Space+Q reveals current status/result.
            self._overlay.set_result_text(loading_text)

        worker = SolverWorker(seq, self._config, image_bytes, mode_label, self)
        self._workers.append(worker)
        worker.finished_result.connect(self._on_solve_finished)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _cleanup_worker(self, worker: SolverWorker) -> None:
        if worker in self._workers:
            self._workers.remove(worker)
        worker.deleteLater()

    def _on_solve_finished(self, seq: int, result: SolverResult) -> None:
        # Ignore stale responses if a newer search was triggered in the meantime
        if seq != self._request_seq:
            return
        text = result.error if result.error else result.answer
        is_error = bool(result.error)
        if self._overlay.isVisible():
            self._overlay.show_result(text, is_error=is_error)
            self._wheel_watcher.set_active(True)
            self._space_watcher.set_hover_scroll_target(
                True, self._overlay.get_overlay_physical_rect()
            )
        else:
            # Respect user's Space+Q / double-click hide while waiting;
            # silently stage the answer so it appears immediately on next unhide.
            self._overlay.set_result_text(text, is_error=is_error)

    def open_prompt_file(self) -> None:
        path = ensure_prompt_file()
        try:
            os.startfile(str(path))
        except Exception:
            pass

    def open_openai_settings(self) -> None:
        dlg = OpenAIApiDialog(self._config)
        dlg.preview_changed.connect(self._on_config_preview)
        dlg.config_saved.connect(self._on_config_saved)
        dlg.rejected.connect(self._on_config_cancelled)
        dlg.exec_()

    def _on_config_preview(self, preview_config: AppConfig) -> None:
        self._overlay.apply_config(preview_config)

    def _on_config_cancelled(self) -> None:
        self._overlay.apply_config(self._config)

    def _on_config_saved(self, new_config: AppConfig) -> None:
        self._config = new_config
        self._overlay.apply_config(new_config)
        self._refresh_menu_state()
        self._register_all_hotkeys()
        self._wheel_watcher.set_taskbar_rect(
            self._overlay.get_current_taskbar_physical_rect()
        )

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            self.toggle_overlay()

    def shutdown(self) -> None:
        self._hotkeys.unregister_all()
        self._space_watcher.set_bindings({})
        self._space_watcher.set_hover_scroll_target(False)
        self._space_watcher.stop()
        self._wheel_watcher.set_active(False)
        self._wheel_watcher.stop()
        self._overlay.hide_overlay()
        self._tray.hide()
        self._app.quit()


def main() -> int:
    guard = SingleInstanceGuard()
    if guard.already_running:
        return 0
    attach_hidden_console()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    controller = PeekMeUpApp(app)
    app.aboutToQuit.connect(controller._hotkeys.unregister_all)
    app.aboutToQuit.connect(guard.release)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
