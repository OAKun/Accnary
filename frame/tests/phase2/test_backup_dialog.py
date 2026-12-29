from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from app.ui.backup_dialog import BackupDialog

from .conftest import TEST_PASSWORD


def test_last_verified_export_survives_reopening_and_failed_export(
    catalog, qapp, tmp_path, monkeypatch,
):
    monkeypatch.setenv("ACCNARY_SETTINGS_DIR", str(tmp_path / "settings"))
    backup = tmp_path / "backup.kdbx"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(backup), ""))
    dialog = BackupDialog(catalog)
    assert dialog.backup_info.text() == "暂无导出记录"
    dialog._export()
    assert backup.read_bytes() == catalog.path.read_bytes()

    reopened = BackupDialog(catalog)
    assert reopened.backup_path.text() == str(backup)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(catalog.path), ""))
    reopened._export()
    assert "备份未完成" in reopened.status_label.text()
    assert BackupDialog(catalog).backup_path.text() == str(backup)
    backup.unlink()
    assert "原位置找不到文件" in BackupDialog(catalog).backup_info.text()


def test_restore_does_not_replace_vault_after_session_lock(
    catalog, qapp, tmp_path, monkeypatch,
):
    backup = tmp_path / "backup.kdbx"
    backup.write_bytes(catalog.path.read_bytes())
    account = catalog.catalog.all_accounts()[0]
    catalog.delete_account(account.uuid)
    catalog.save()
    path = catalog.path
    before = path.read_bytes()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(backup), ""))
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: (TEST_PASSWORD, True))

    def confirm_after_lock(*args):
        catalog.lock()
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", confirm_after_lock)
    monkeypatch.setenv("ACCNARY_SETTINGS_DIR", str(tmp_path / "settings"))
    dialog = BackupDialog(catalog)
    dialog._restore()
    assert catalog.is_locked
    assert dialog.restored_catalog is None
    assert path.read_bytes() == before
