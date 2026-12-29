"""Choose accounts and apply one category in a single saved mutation."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QPushButton, QVBoxLayout,
)

from app.errors import AccnaryError
from app.ui.categories import categories, category_key, main_category
from app.ui.storage_task import run_storage_task

account_role = Qt.ItemDataRole.UserRole
category_role = int(account_role) + 1


class CategoryDialog(QDialog):
    def __init__(self, catalog, pairs, parent=None):
        super().__init__(parent)
        self._catalog = catalog
        self.setWindowTitle("批量调整分类")
        self.resize(520, 460)
        layout = QVBoxLayout(self)
        hint = QLabel("以下是当前列表中的账户。勾选要调整的账户，再选择目标分类。")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.accounts = QListWidget()
        for service, account in pairs:
            current_category = main_category(service, account)
            label = " · ".join(filter(None, (
                service.name, account.alias, account.username or account.email,
                current_category,
            )))
            item = QListWidgetItem(label, self.accounts)
            item.setData(account_role, account.uuid)
            item.setData(category_role, current_category)
            field = next((f for f in account.custom_fields if f.key == category_key), None)
            if field is not None and (field.protected or field.value not in categories):
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                item.setToolTip("已有受保护或自定义的同名字段，请在账户编辑中单独处理。")
            else:
                item.setCheckState(Qt.CheckState.Unchecked)
        layout.addWidget(self.accounts, 1)
        selection = QHBoxLayout()
        select_all = QPushButton("全选可调整账户")
        select_all.clicked.connect(lambda: self._set_checks(Qt.CheckState.Checked))
        selection.addWidget(select_all)
        clear = QPushButton("清空选择")
        clear.clicked.connect(lambda: self._set_checks(Qt.CheckState.Unchecked))
        selection.addWidget(clear)
        selection.addStretch()
        layout.addLayout(selection)
        self.category = QComboBox()
        self.category.setPlaceholderText("选择目标分类")
        self.category.addItems(categories)
        self.category.setCurrentIndex(-1)
        layout.addWidget(self.category)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
        self.save_button.setText("保存分类")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.accounts.itemChanged.connect(self._update_count)
        self.category.currentIndexChanged.connect(self._update_count)
        self._update_count()

    def _set_checks(self, state):
        with QSignalBlocker(self.accounts):
            for row in range(self.accounts.count()):
                item = self.accounts.item(row)
                if item.flags() & Qt.ItemFlag.ItemIsEnabled:
                    item.setCheckState(state)
        self._update_count()

    def _selection(self, target):
        count = 0
        changes = []
        for row in range(self.accounts.count()):
            item = self.accounts.item(row)
            if item.flags() & Qt.ItemFlag.ItemIsEnabled and item.checkState() == Qt.CheckState.Checked:
                count += 1
                if target and item.data(category_role) != target:
                    changes.append(item.data(account_role))
        return count, changes

    def _update_count(self, *_args):
        target = self.category.currentText()
        count, changes = self._selection(target)
        suffix = f"，将调整 {len(changes)} 个至「{target}」" if target else "，请选择目标分类"
        self.status.setText(f"已选择 {count} 个账户{suffix}")
        self.save_button.setEnabled(bool(changes))

    def _save(self):
        if self._catalog.is_locked:
            self.reject()
            return
        target = self.category.currentText()
        _, ids = self._selection(target)
        if not ids:
            return
        try:
            with self._catalog.mutation():
                for uuid in ids:
                    self._catalog.set_custom_field(uuid, category_key, target)
                run_storage_task(self, "正在保存账户分类…", self._catalog.save)
        except AccnaryError as exc:
            self.status.setText(f"分类未保存：{exc}")
            return
        self.accept()
