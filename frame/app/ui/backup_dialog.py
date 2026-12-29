# -*- coding: utf-8 -*-
# @Author    : OAKun
# @Created   : 2026-10-24 23:36
# @Modified  : 2026-10-25 23:45
# @Python    : 3.14.9
# @Description: Expose existing encrypted backup and restore services through an explicit local Qt workflow.
from datetime import datetime
from hashlib import sha256
from os.path import normcase
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QInputDialog, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QVBoxLayout)

from app.errors import AccnaryError
from app.services import CatalogService
from app.storage import export_backup, restore_from_backup
from app.ui.settings import app_settings
from app.ui.storage_task import run_storage_task


class BackupDialog(QDialog):
    def __init__(self, catalog, parent=None):
        super().__init__(parent)
        self._catalog = catalog
        vault_key = sha256(normcase(str(catalog.path.resolve())).encode("utf-8")).hexdigest()
        self._backup_key = f"last_backup/{vault_key}"
        self.restored_catalog = None
        self.setWindowTitle("数据与备份")
        self.setMinimumWidth(530)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)
        title = QLabel("数据与备份")
        title.setProperty("pageTitle", True)
        layout.addWidget(title)
        path = QLineEdit(str(catalog.path))
        path.setReadOnly(True)
        path.setToolTip(str(catalog.path))
        layout.addWidget(path)
        hint = QLabel("备份保留 KDBX 加密。旧备份需要使用创建该备份时的主密码。\n"
                      "每次保存还会保留同目录 .bak 快照，建议另外保存一份异地备份。")
        hint.setWordWrap(True)
        hint.setProperty("muted", True)
        layout.addWidget(hint)
        self.backup_info = QLabel()
        self.backup_info.setTextFormat(Qt.TextFormat.PlainText)
        self.backup_info.setWordWrap(True)
        layout.addWidget(self.backup_info)
        self.backup_path = QLineEdit()
        self.backup_path.setReadOnly(True)
        self.backup_path.setAccessibleName("上次导出的备份位置")
        layout.addWidget(self.backup_path)
        self.open_folder = QPushButton("打开备份所在文件夹")
        self.open_folder.clicked.connect(self._open_backup_folder)
        layout.addWidget(self.open_folder)
        export = QPushButton("导出加密备份…")
        export.setProperty("variant", "primary")
        export.clicked.connect(self._export)
        layout.addWidget(export)
        restore = QPushButton("从加密备份恢复…")
        restore.clicked.connect(self._restore)
        layout.addWidget(restore)
        self.status_label = QLabel("")
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        close = QPushButton("关闭")
        close.clicked.connect(self.accept)
        layout.addWidget(close)
        self._refresh_backup_info()

    def _refresh_backup_info(self):
        record = app_settings().value(self._backup_key)
        has_record = isinstance(record, list) and len(record) == 2 and all(
            isinstance(value, str) and value for value in record
        )
        self.backup_info.setText(f"上次成功导出  {record[0]}" if has_record else "暂无导出记录")
        self.backup_path.setVisible(has_record)
        self.open_folder.setVisible(has_record)
        if has_record:
            self.backup_path.setText(record[1])
            self.backup_path.setToolTip(record[1])
            if not Path(record[1]).is_file():
                self.backup_info.setText(f"上次成功导出  {record[0]}（原位置找不到文件）")

    def _open_backup_folder(self):
        folder = Path(self.backup_path.text()).parent
        if not folder.is_absolute() or not folder.is_dir():
            self.status_label.setText("找不到备份所在文件夹。")
        elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
            self.status_label.setText("无法打开备份所在文件夹。")

    def _export(self):
        destination, _ = QFileDialog.getSaveFileName(
            self, "导出加密备份", str(self._catalog.path.with_stem(self._catalog.path.stem + "-backup")),
            "KeePass 加密数据库 (*.kdbx)",
        )
        if not destination or self._catalog.is_locked:
            return
        try:
            def export():
                if self._catalog.has_unsaved_changes:
                    self._catalog.save()
                return export_backup(self._catalog.vault, destination)

            saved_path = run_storage_task(self, "正在校验并导出加密备份…", export)
        except (AccnaryError, OSError) as exc:
            self.status_label.setText(f"备份未完成：{exc}")
            return
        saved_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        app_settings().setValue(self._backup_key, [saved_at, str(saved_path.absolute())])
        self._refresh_backup_info()
        self.status_label.setText("加密备份已保存，并已重新打开校验。")

    def _restore(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "选择加密备份", str(self._catalog.path.parent),
            "KeePass 加密数据库 (*.kdbx *.bak);;所有文件 (*)",
        )
        if not source or self._catalog.is_locked:
            return
        password, accepted = QInputDialog.getText(
            self, "验证备份", "请输入这份备份的主密码", QLineEdit.EchoMode.Password,
        )
        if not accepted or self._catalog.is_locked:
            return
        # Validate before the final overwrite confirmation, using a read-only
        # catalog load; format/schema safeguards are retained after restoration.
        try:
            def validate_backup():
                probe = CatalogService.open(source, password)
                probe.lock()

            run_storage_task(self, "正在验证加密备份…", validate_backup)
        except (AccnaryError, OSError):
            self.status_label.setText("备份无法验证：请检查文件和该备份的主密码。")
            return
        answer = QMessageBox.question(
            self, "确认恢复密码库",
            f"备份：{Path(source).name}\n将替换当前库：{self._catalog.path}\n\n"
            "恢复前会保存 .pre-restore.bak 快照。确认继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes or self._catalog.is_locked:
            return
        try:
            self.restored_catalog = run_storage_task(
                self,
                "正在恢复并校验密码库…",
                lambda: CatalogService(
                    restore_from_backup(
                        self._catalog.path, source, password, confirmed=True
                    )
                ),
            )
        except (AccnaryError, OSError) as exc:
            self.status_label.setText(f"恢复未完成：{exc}")
            return
        finally:
            password = ""  # release our reference; not a claim of memory erasure
        self.accept()
