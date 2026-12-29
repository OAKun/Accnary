from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
import pytest

from app.errors import SafeSaveError
from app.models import Account
from app.services import CatalogService
from app.ui.category_dialog import CategoryDialog
from app.ui.categories import category_key, main_category
from .conftest import TEST_PASSWORD


@pytest.mark.parametrize("fail", [False, True])
def test_batch_category_saves_once_or_rolls_back(catalog, qapp, monkeypatch, fail):
    service = catalog.catalog.services[0]
    first = service.accounts[0]
    second = catalog.add_account(service, Account(username="fictional-batch-user"))
    catalog.save()
    before = catalog.path.read_bytes()
    original_categories = [main_category(service, account) for account in (first, second)]
    dialog = CategoryDialog(catalog, [(service, first), (service, second)])
    dialog._set_checks(Qt.CheckState.Checked)
    assert not dialog.save_button.isEnabled()
    dialog.category.setCurrentText("邮箱")
    assert dialog.save_button.isEnabled()
    calls = []
    save = catalog.save

    def save_once():
        calls.append(True)
        if fail:
            raise SafeSaveError("fictional save failure")
        save()

    monkeypatch.setattr(catalog, "save", save_once)
    dialog._save()
    assert len(calls) == 1
    if fail:
        assert dialog.result() != QDialog.DialogCode.Accepted
        assert "fictional save failure" in dialog.status.text()
        assert catalog.path.read_bytes() == before
        assert [main_category(catalog.catalog.services[0], account)
                for account in catalog.catalog.services[0].accounts] == original_categories
    else:
        assert dialog.result() == QDialog.DialogCode.Accepted
        reopened = CatalogService.open(catalog.path, TEST_PASSWORD)
        assert all(main_category(reopened.catalog.services[0], account) == "邮箱"
                   for account in reopened.catalog.services[0].accounts)


def test_batch_category_preserves_protected_field(catalog, qapp):
    service = catalog.catalog.services[0]
    account = service.accounts[0]
    catalog.set_custom_field(account.uuid, category_key, "fictional-private", protected=True)
    catalog.save()
    before = catalog.path.read_bytes()
    dialog = CategoryDialog(catalog, [(service, account)])
    dialog._set_checks(Qt.CheckState.Checked)
    dialog.category.setCurrentText("邮箱")
    assert not dialog.accounts.item(0).flags() & Qt.ItemFlag.ItemIsEnabled
    assert not dialog.save_button.isEnabled()
    dialog._save()
    assert catalog.path.read_bytes() == before


def test_batch_category_skips_accounts_already_in_target(catalog, qapp):
    service = catalog.catalog.services[0]
    service.category = "邮箱"
    account = service.accounts[0]
    dialog = CategoryDialog(catalog, [(service, account)])
    dialog._set_checks(Qt.CheckState.Checked)
    dialog.category.setCurrentText("邮箱")
    assert "将调整 0 个" in dialog.status.text()
    assert not dialog.save_button.isEnabled()
    dialog._set_checks(Qt.CheckState.Unchecked)
    assert "已选择 0 个" in dialog.status.text()
    assert not any(field.key == category_key for field in account.custom_fields)
