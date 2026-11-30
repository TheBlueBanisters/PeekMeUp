from __future__ import annotations

from dataclasses import replace
from typing import Optional

from PyQt5.QtCore import QPoint, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QGuiApplication, QMouseEvent
from PyQt5.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import AppConfig


class OpenAIApiDialog(QDialog):
    """Frameless macOS System-Settings-style dialog for OpenAI API Key / Base URL / Model."""

    config_saved = pyqtSignal(object)

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._drag_offset: Optional[QPoint] = None

        self.setWindowTitle("OpenAI API 设置")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        screen = QGuiApplication.primaryScreen()
        scale = 1.0
        if screen is not None:
            tb_h = max(0, screen.geometry().bottom() - screen.availableGeometry().bottom())
            if tb_h > 0:
                scale = max(1.0, min(2.4, tb_h / 48.0))

        font_px = int(round(13.5 * scale))
        label_px = int(round(12.5 * scale))
        title_px = int(round(16 * scale))
        sub_px = int(round(12 * scale))
        shadow_m = int(round(16 * scale))
        pad_h = int(round(22 * scale))
        pad_v = int(round(18 * scale))
        card_r = int(round(14 * scale))
        group_r = int(round(10 * scale))
        btn_r = int(round(8 * scale))
        close_sz = int(round(13 * scale))
        row_h = int(round(42 * scale))

        base_font = QFont("Noto Sans SC")
        base_font.setPixelSize(font_px)
        self.setFont(base_font)
        self.setFixedWidth(int(round(460 * scale)) + shadow_m * 2)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(shadow_m, shadow_m, shadow_m, shadow_m)

        card = QFrame(self)
        card.setObjectName("AppleCard")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(int(round(28 * scale)))
        shadow.setOffset(0, int(round(8 * scale)))
        shadow.setColor(QColor(0, 0, 0, 160))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        card.setStyleSheet(
            f"""
            QFrame#AppleCard {{
                background-color: #1C1C1E;
                border: 1px solid #38383D;
                border-radius: {card_r}px;
                font-family: "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {font_px}px;
            }}
            QLabel#TitleLabel {{
                color: #F5F5F7;
                font-family: "Noto Sans SC Medium", "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {title_px}px;
                font-weight: 600;
            }}
            QLabel#SubLabel {{
                color: #8E8E93;
                font-family: "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {sub_px}px;
            }}
            QFrame#InsetGroup {{
                background-color: #26262A;
                border: 1px solid #36363C;
                border-radius: {group_r}px;
            }}
            QFrame#RowDivider {{
                background-color: #34343A;
                max-height: 1px;
                min-height: 1px;
            }}
            QLabel#FieldLabel {{
                color: #D1D1D6;
                font-family: "Noto Sans SC Medium", "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {label_px}px;
            }}
            QLineEdit {{
                background-color: transparent;
                border: none;
                color: #F5F5F7;
                font-family: "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {font_px}px;
                padding: {int(round(4 * scale))}px {int(round(6 * scale))}px;
                selection-background-color: #0A84FF;
            }}
            QPushButton#ToggleEyeBtn {{
                background-color: #34343A;
                border: none;
                border-radius: {int(round(6 * scale))}px;
                padding: {int(round(4 * scale))}px {int(round(10 * scale))}px;
                color: #D1D1D6;
                font-family: "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {sub_px}px;
            }}
            QPushButton#ToggleEyeBtn:hover {{
                background-color: #44444C;
                color: #FFFFFF;
            }}
            QPushButton#CancelBtn {{
                background-color: #2C2C32;
                border: 1px solid #3C3C44;
                border-radius: {btn_r}px;
                padding: {int(round(7 * scale))}px {int(round(18 * scale))}px;
                color: #E5E5EA;
                font-family: "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {font_px}px;
            }}
            QPushButton#CancelBtn:hover {{
                background-color: #3A3A42;
            }}
            QPushButton#PrimaryBtn {{
                background-color: #0A84FF;
                border: none;
                border-radius: {btn_r}px;
                padding: {int(round(7 * scale))}px {int(round(20 * scale))}px;
                color: #FFFFFF;
                font-family: "Noto Sans SC Medium", "Noto Sans SC", "Microsoft YaHei UI", sans-serif;
                font-size: {font_px}px;
            }}
            QPushButton#PrimaryBtn:hover {{
                background-color: #2997FF;
            }}
            QPushButton#CloseDotBtn {{
                background-color: #FF5F57;
                border: none;
                border-radius: {close_sz // 2}px;
                padding: 0px;
                color: transparent;
            }}
            QPushButton#CloseDotBtn:hover {{
                background-color: #FF3B30;
                color: #4C0000;
                font-size: {int(round(9 * scale))}px;
                font-weight: bold;
            }}
            """
        )

        root = QVBoxLayout(card)
        root.setContentsMargins(pad_h, int(round(16 * scale)), pad_h, pad_v)
        root.setSpacing(int(round(14 * scale)))

        # macOS-style top header: traffic-light close dot left, title centered
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)

        close_dot = QPushButton("×", card)
        close_dot.setObjectName("CloseDotBtn")
        close_dot.setFixedSize(close_sz, close_sz)
        close_dot.clicked.connect(self.reject)
        header.addWidget(close_dot)
        header.addStretch(1)

        title_box = QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(int(round(2 * scale)))

        title_lbl = QLabel("OpenAI API", card)
        title_lbl.setObjectName("TitleLabel")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_box.addWidget(title_lbl)

        sub_lbl = QLabel("直连 OpenAI 兼容接口配置", card)
        sub_lbl.setObjectName("SubLabel")
        sub_lbl.setAlignment(Qt.AlignCenter)
        title_box.addWidget(sub_lbl)

        header.addLayout(title_box)
        header.addStretch(1)
        header.addSpacing(close_sz)  # visual balance with left dot
        root.addLayout(header)

        # Apple Inset Grouped Form Container
        group = QFrame(card)
        group.setObjectName("InsetGroup")
        g_layout = QVBoxLayout(group)
        g_layout.setContentsMargins(int(round(14 * scale)), 0, int(round(12 * scale)), 0)
        g_layout.setSpacing(0)

        lbl_w = int(round(82 * scale))

        def _make_row(label_text: str, widget: QWidget, extra: Optional[QWidget] = None) -> QWidget:
            row_w = QWidget(group)
            row_w.setFixedHeight(row_h)
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(int(round(8 * scale)))

            lbl = QLabel(label_text, row_w)
            lbl.setObjectName("FieldLabel")
            lbl.setFixedWidth(lbl_w)
            lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            rl.addWidget(lbl)
            rl.addWidget(widget, stretch=1)
            if extra is not None:
                rl.addWidget(extra)
            return row_w

        def _divider() -> QFrame:
            d = QFrame(group)
            d.setObjectName("RowDivider")
            return d

        self._api_key = QLineEdit(group)
        self._api_key.setEchoMode(QLineEdit.Password)
        self._api_key.setPlaceholderText("sk-...")
        self._api_key.setText(config.openai_api_key)

        self._eye_btn = QPushButton("显示", group)
        self._eye_btn.setObjectName("ToggleEyeBtn")
        self._eye_btn.setCheckable(True)
        self._eye_btn.toggled.connect(self._toggle_key_visibility)

        self._base_url = QLineEdit(group)
        self._base_url.setPlaceholderText("https://api.openai.com/v1")
        self._base_url.setText(config.openai_base_url)

        self._model = QLineEdit(group)
        self._model.setPlaceholderText("gpt-4o-mini")
        self._model.setText(config.openai_model)

        g_layout.addWidget(_make_row("API Key", self._api_key, self._eye_btn))
        g_layout.addWidget(_divider())
        g_layout.addWidget(_make_row("Base URL", self._base_url))
        g_layout.addWidget(_divider())
        g_layout.addWidget(_make_row("Model", self._model))
        root.addWidget(group)

        # Bottom action buttons
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, int(round(2 * scale)), 0, 0)
        btn_row.setSpacing(int(round(10 * scale)))
        btn_row.addStretch(1)

        cancel_btn = QPushButton("取消", card)
        cancel_btn.setObjectName("CancelBtn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("保存", card)
        save_btn.setObjectName("PrimaryBtn")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(save_btn)

        root.addLayout(btn_row)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPos() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def _toggle_key_visibility(self, checked: bool) -> None:
        self._api_key.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
        self._eye_btn.setText("隐藏" if checked else "显示")

    def _on_save(self) -> None:
        updated = replace(
            self._config,
            openai_api_key=self._api_key.text().strip(),
            openai_base_url=self._base_url.text().strip() or "https://api.openai.com/v1",
            openai_model=self._model.text().strip() or "gpt-4o-mini",
        )
        updated.save()
        self._config = updated
        self.config_saved.emit(updated)
        self.accept()

