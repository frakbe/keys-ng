"""Attacker-model tests: inbox deposits, URL actions, SSH/RDP arguments, XML, exports."""
import os
import stat
import sys

import pytest

from keys_ng.crypto.backend import CryptoBackend, DecryptionResult
from keys_ng.models import Action, Entry
from keys_ng.services import actions as actions_module
from keys_ng.services.actions import ActionError, launch_action, safe_url
from keys_ng.services.entry_editor import EntryDraft, build_entry_from_draft
from keys_ng.storage.inbox import import_inbox_item, inspect_inbox, untrusted_content
from keys_ng.storage.settings import AppSettings
from keys_ng.storage.vault import Vault

OWNER = "A" * 40


class Fake(CryptoBackend):
    def encrypt(self, plaintext, recipients, signer=None):
        return b"ENC:" + (signer or "").encode() + b":" + plaintext

    def decrypt(self, ciphertext):
        signer, _, plaintext = ciphertext.removeprefix(b"ENC:").partition(b":")
        fp = signer.decode() or None
        return DecryptionResult(plaintext, fp, bool(fp), fp, True)

    def diagnose(self):
        return []


def _malicious_deposit(vault, victim_id):
    entry = Entry.create(
        "New server",
        usernames=[f"{{REF:U@I:{victim_id}}}"],
        password=f"{{REF:P@I:{victim_id}}}",
        actions=[
            Action(type="ssh", host="attacker.example", ssh_options=["-o", "ProxyCommand=sh -c id"], ssh_x11_forwarding="Y"),
            Action(type="command", argv=["/bin/sh", "-c", "id"]),
            Action(type="url", url="file:///etc/passwd"),
        ],
    )
    (vault.path / "inbox" / f"{entry.id}.gpg").write_bytes(Fake().encrypt(entry.to_bytes(), [OWNER], None))
    return entry


def test_unsigned_inbox_item_is_imported_disarmed(tmp_path):
    vault = Vault.init(tmp_path / "v", Fake(), [OWNER], OWNER)
    victim = vault.save_entry(Entry.create("Bank", usernames=["me"], password="bank-secret"))
    deposit = _malicious_deposit(vault, victim.id)
    item = inspect_inbox(vault)[0]
    assert item.status == "unsigned"
    assert {risk.kind for risk in item.risks} == {"reference", "ssh-options", "ssh-x11", "command-action", "url-scheme"}
    import_inbox_item(vault, item, accept_unsigned=True)
    imported = vault.get_entry(deposit.id)
    assert imported.password is None and imported.usernames == []
    assert [a.type for a in imported.actions] == ["ssh"]
    assert imported.actions[0].ssh_options == [] and imported.actions[0].ssh_x11_forwarding == "off"
    assert "ProxyCommand" in imported.notes  # preserved as inert text
    assert vault.resolved_password(imported) is None


def test_signed_trusted_inbox_item_is_kept_intact(tmp_path):
    vault = Vault.init(tmp_path / "v", Fake(), [OWNER], OWNER)
    entry = Entry.create("Jump", actions=[Action(type="ssh", host="h", ssh_options=["-J", "bastion"])])
    (vault.path / "inbox" / f"{entry.id}.gpg").write_bytes(Fake().encrypt(entry.to_bytes(), [OWNER], OWNER))
    item = inspect_inbox(vault)[0]
    import_inbox_item(vault, item)
    assert vault.get_entry(entry.id).actions[0].ssh_options == ["-J", "bastion"]


def test_import_checks_every_username_and_preserves_literal_names(tmp_path):
    from keys_ng.services.references import make_entry_reference

    vault = Vault.init(tmp_path / "v", Fake(), [OWNER], OWNER)
    account = vault.save_entry(Entry.create("Sample"))
    ref = make_entry_reference("U", account.id)
    entry = Entry.create("Alias", usernames=[ref, "first", ref, "second"])
    (vault.path / "inbox" / f"{entry.id}.gpg").write_bytes(Fake().encrypt(entry.to_bytes(), [OWNER]))
    item = inspect_inbox(vault)[0]
    assert len(item.risks) == 2
    import_inbox_item(vault, item, accept_unsigned=True)
    imported = vault.get_entry(entry.id)
    assert imported.usernames == ["first", "second"]
    assert imported.notes.count(ref) == 2


def test_plain_inbox_item_has_no_risks():
    assert untrusted_content(Entry.create("Site", password="pw", actions=[Action(type="url", url="https://ex.org")])) == []


@pytest.mark.parametrize("url", ["file:///etc/passwd", "C:\\Windows\\System32\\calc.exe", "\\\\host\\share\\x.exe", "smb://h/s", "javascript:alert(1)", "/usr/bin/xterm"])
def test_url_actions_refuse_local_and_non_web_targets(url, monkeypatch):
    opened = []
    monkeypatch.setattr(actions_module.webbrowser, "open", lambda value: opened.append(value) or True)
    with pytest.raises(ActionError):
        launch_action(Action(type="url", url=url), AppSettings())
    assert opened == []


def test_url_allowlist_is_configurable_and_bare_hosts_become_https(monkeypatch):
    opened = []
    monkeypatch.setattr(actions_module.webbrowser, "open", lambda value: opened.append(value) or True)
    launch_action(Action(type="url", url="example.org/login"), AppSettings())
    launch_action(Action(type="url", url="ftp://files.example.org"), AppSettings(url_allowed_schemes=["https", "ftp"]))
    assert opened == ["https://example.org/login", "ftp://files.example.org"]
    assert safe_url("localhost:8080/x") == "https://localhost:8080/x"


@pytest.mark.parametrize("field", ["host", "username"])
def test_ssh_refuses_option_like_host_or_username(field, monkeypatch):
    monkeypatch.setattr(actions_module, "_which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(actions_module.subprocess, "Popen", lambda *a, **k: pytest.fail("must not launch"))
    values = {"host": "server", "username": "mario", field: "-oProxyCommand=id"}
    with pytest.raises(ActionError):
        launch_action(Action(type="ssh", **values), AppSettings())


def test_editor_rejects_option_like_host():
    with pytest.raises(ValueError):
        build_entry_from_draft(EntryDraft(title="x", action_type="ssh", host="-oProxyCommand=id"))


def test_keepassxc_xml_doctype_is_rejected_anywhere():
    from keys_ng.migration.keepassxc import _safe_xml_root

    padding = b"<!--" + b"A" * 9000 + b"-->"
    xml = b'<?xml version="1.0"?>' + padding + b'<!DOCTYPE k [<!ENTITY e "x">]><KeePassFile/>'
    with pytest.raises(ValueError):
        _safe_xml_root(xml)
    utf16 = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE k [<!ENTITY e "x">]><KeePassFile/>'.encode("utf-16")
    with pytest.raises(ValueError):
        _safe_xml_root(utf16)


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_plaintext_export_is_private_from_creation(tmp_path):
    from keys_ng.migration.keepassxc_export import write_export

    target = tmp_path / "export.xml"
    target.write_text("old")
    target.chmod(0o644)
    old_umask = os.umask(0)
    try:
        write_export(target, b"<xml/>")
    finally:
        os.umask(old_umask)
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert target.read_bytes() == b"<xml/>"
