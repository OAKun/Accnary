# -*- coding: utf-8 -*-
# @Author    : OAKun
# @Created   : 2026-12-29
# @Modified  : 2026-12-29
# @Python    : 3.14
# @Description: Accnary 主窗口更新入口与更新说明对话框回归检查。
from __future__ import annotations

from unittest.mock import Mock, patch

from PySide6.QtWidgets import QPlainTextEdit, QPushButton

from app.services.update_service import UpdateInfo
from app.ui.main_window import MainWindow
from app.ui.update_prompt import UpdatePromptDialog


def _update_info() -> UpdateInfo:
    return UpdateInfo(
        remote_version="0.3.0",
        remote_sha256="a" * 64,
        download_url="https://example.com/Accnary.exe",
        notes="更新说明",
    )


def test_prompt_shows_scrollable_notes_and_defaults_to_later(qapp):
    dialog = UpdatePromptDialog(
        None,
        title="发现 Accnary 更新",
        heading="发现新版本 v0.3.0",
        notes="第一条更新说明\n第二条更新说明",
    )
    dialog.show()
    qapp.processEvents()

    notes = dialog.findChild(QPlainTextEdit)
    assert notes is not None
    assert notes.isReadOnly()
    assert "第一条更新说明" in notes.toPlainText()
    buttons = {
        button.text(): button for button in dialog.findChildren(QPushButton)
    }
    assert not buttons["立即更新"].isDefault()
    assert buttons["稍后"].isDefault()
    dialog.close()
    dialog.deleteLater()
    qapp.processEvents()


def test_header_update_entry_checks_and_opens_available_update(catalog, qapp):
    window = MainWindow(catalog)
    try:
        assert window.update_button.text() == "检查更新"
        assert window.update_action.text() == "检查更新"
        assert window.update_button.isEnabled()

        window.update_flow.check = Mock()
        window.update_button.click()
        window.update_flow.check.assert_called_once_with(manual=True)

        info = _update_info()
        window.update_flow._available_update = info
        window.update_flow.available_changed.emit(True)
        assert window.update_button.text() == "发现新版本"
        assert window.update_action.text() == "发现新版本"
        assert window.update_button.isEnabled()
        assert bool(window.update_button.property("updateAvailable"))

        with patch.object(window.update_flow, "open_update_dialog") as open_dialog:
            window.update_button.click()
        open_dialog.assert_called_once_with()

        window._on_update_checking_changed(True)
        assert window.update_button.text() == "检查中…"
        assert not window.update_button.isEnabled()
        window._on_update_checking_changed(False)
        window._on_update_busy_changed(True)
        assert window.update_button.text() == "下载中…"
        assert not window.update_button.isEnabled()
        window._on_update_busy_changed(False)
        assert window.update_button.text() == "发现新版本"
        assert window.update_button.isEnabled()
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()


def test_auto_discovery_stores_update_without_prompt_and_manual_opens_prompt(catalog, qapp):
    window = MainWindow(catalog)
    try:
        info = _update_info()
        window.update_flow._manual_check = False
        with patch("app.ui.update_flow.ask_update") as ask:
            window.update_flow._on_update_available(info)
        ask.assert_not_called()
        assert window.update_flow.available_update is info
        assert window.update_button.text() == "发现新版本"

        window.update_flow._manual_check = True
        window.update_flow._download_and_install = Mock()
        with patch("app.ui.update_flow.ask_update", return_value=False) as ask:
            window.update_flow._on_update_available(info)
        ask.assert_called_once()
        assert not ask.call_args.kwargs["default_accept"]
        window.update_flow._download_and_install.assert_not_called()

        with patch("app.ui.update_flow.ask_update", return_value=True):
            window.update_flow.open_update_dialog()
        window.update_flow._download_and_install.assert_called_once_with(info)

        window.update_flow._on_no_update(False)
        assert window.update_flow.available_update is None
        assert window.update_button.text() == "检查更新"
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()
