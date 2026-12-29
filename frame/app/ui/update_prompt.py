# -*- coding: utf-8 -*-
# @Description: Accnary 更新确认对话框：更新说明放在只读滚动区域内，窗口尺寸限制在屏幕工作区内，小屏幕也能看到并点击按钮

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

# QMessageBox 会按全文撑高，更新说明随版本累积变长后在小屏幕上会超出工作区且不能滚动，
# 底部按钮随之落到屏幕外。这里固定按钮区，把说明放进可滚动区域，并限制窗口尺寸。
preferred_width = 720
preferred_height = 620
screen_margin = 64


class UpdatePromptDialog(QDialog):
    """显示版本信息和可滚动的更新说明，由用户决定是否立即更新。"""

    def __init__(
        self,
        parent: QWidget | None,
        *,
        title: str,
        heading: str,
        notes: str,
        accept_text: str = "立即更新",
        reject_text: str = "稍后",
        default_accept: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setSizeGripEnabled(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        header = QLabel(heading)
        header.setWordWrap(True)
        header.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(header)

        notes_edit = QPlainTextEdit(notes.strip() or "该版本没有提供更新说明。")
        notes_edit.setReadOnly(True)
        notes_edit.setFont(QApplication.font())
        notes_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        notes_edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        notes_edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        notes_edit.setTabChangesFocus(True)
        layout.addWidget(notes_edit, 1)

        buttons = QDialogButtonBox()
        accept_button = buttons.addButton(accept_text, QDialogButtonBox.ButtonRole.AcceptRole)
        reject_button = buttons.addButton(reject_text, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        # 默认焦点和回车落在“稍后”，只有用户明确点击按钮才进入下载安装。
        accept_button.setAutoDefault(default_accept)
        accept_button.setDefault(default_accept)
        reject_button.setAutoDefault(not default_accept)
        reject_button.setDefault(not default_accept)
        layout.addWidget(buttons)

        width, height = self._fitted_size(parent)
        self.resize(width, height)
        # 焦点放在默认按钮上：说明区只用于展示，进入时不需要出现文本光标。
        (accept_button if default_accept else reject_button).setFocus()

    def _fitted_size(self, parent: QWidget | None) -> tuple[int, int]:
        """按父窗口所在屏幕的工作区限高，保证标题、说明和按钮完整可见。"""
        screen = parent.screen() if parent is not None else None
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else None
        if area is None:
            return preferred_width, preferred_height
        width = min(preferred_width, max(360, area.width() - screen_margin))
        height = min(preferred_height, max(240, area.height() - screen_margin))
        return min(width, area.width()), min(height, area.height())


def ask_update(
    parent: QWidget | None,
    *,
    title: str,
    heading: str,
    notes: str,
    accept_text: str = "立即更新",
    reject_text: str = "稍后",
    default_accept: bool = False,
) -> bool:
    """显示更新确认框；用户选择立即更新时返回 True。"""
    dialog = UpdatePromptDialog(
        parent,
        title=title,
        heading=heading,
        notes=notes,
        accept_text=accept_text,
        reject_text=reject_text,
        default_accept=default_accept,
    )
    try:
        return dialog.exec() == QDialog.DialogCode.Accepted
    finally:
        dialog.deleteLater()
