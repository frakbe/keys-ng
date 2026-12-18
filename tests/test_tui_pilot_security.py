"""Headless Textual tests: auto-lock and markup-safe rendering of hostile data."""
import asyncio
import sys

import pytest

textual = pytest.importorskip("textual")

from keys_ng.crypto.backend import CryptoBackend, DecryptionResult
from keys_ng.models import Entry
from keys_ng.storage.settings import AppSettings
from keys_ng.storage.vault import Vault

OWNER = "A" * 40


class Fake(CryptoBackend):
    def encrypt(self, plaintext, recipients, signer=None):
        return b"ENC:" + plaintext

    def decrypt(self, ciphertext):
        return DecryptionResult(ciphertext.removeprefix(b"ENC:"), OWNER, True, OWNER, True)

    def diagnose(self):
        return []


def _run_tui(monkeypatch, vault_path, script, **settings):
    import keys_ng.tui.main as tui
    from textual.app import App

    monkeypatch.setattr(tui, "create_crypto_backend", lambda *a, **k: Fake())
    monkeypatch.setattr(tui.AppSettings, "load", classmethod(lambda cls, path=None: AppSettings(**settings)))
    monkeypatch.setattr(tui.AppSettings, "save", lambda self, path=None: None)
    monkeypatch.setattr(sys, "argv", ["keys-ng-tui", str(vault_path)])
    outcome = {}

    def fake_run(self, *args, **kwargs):
        async def drive():
            async with self.run_test(size=(120, 40)) as pilot:
                await pilot.pause()
                await script(self, pilot, outcome)
        asyncio.run(drive())
        return None

    monkeypatch.setattr(App, "run", fake_run)
    tui.main()
    return outcome


def test_tui_auto_lock_locks_after_inactivity(tmp_path, monkeypatch):
    vault = Vault.init(tmp_path / "v", Fake(), [OWNER], OWNER)
    vault.save_entry(Entry.create("Bank", password="pw"))

    async def script(app, pilot, outcome):
        app._check_auto_lock()
        outcome["locked_early"] = any(v.locked for v in _vaults)
        app._last_activity -= 120
        app._check_auto_lock()
        await pilot.pause()
        outcome["locked"] = all(v.locked for v in _vaults)
        from textual.widgets import Tree
        assert not app.query_one("#tree", Tree).root.children

    _vaults = []
    real_init = Vault.__init__

    def tracking_init(self, *a, **k):
        real_init(self, *a, **k)
        _vaults.append(self)

    monkeypatch.setattr(Vault, "__init__", tracking_init)
    outcome = _run_tui(monkeypatch, tmp_path / "v", script, auto_lock_timeout=60)
    assert outcome == {"locked_early": False, "locked": True}


def test_tui_renders_markup_in_titles_and_notes_as_text(tmp_path, monkeypatch):
    vault = Vault.init(tmp_path / "v", Fake(), [OWNER], OWNER)
    entry = vault.save_entry(Entry.create("[b]broken[/i] [link=file:///etc]x", notes="[/] [red]notes"))

    async def script(app, pilot, outcome):
        from textual.widgets import Static, Tree

        tree = app.query_one("#tree", Tree)
        node = next(n for n in tree.root.children if n.data == ("entry", entry.id))
        outcome["label"] = str(node.label)
        tree.select_node(node)
        await pilot.pause()
        detail = app.query_one("#entry-detail", Static)
        outcome["detail"] = str(detail.render())

    outcome = _run_tui(monkeypatch, tmp_path / "v", script)
    assert outcome["label"] == "[b]broken[/i] [link=file:///etc]x"
    assert "[b]broken[/i] [link=file:///etc]x" in outcome["detail"]
    assert "[/] [red]notes" in outcome["detail"]


def test_tui_preferences_expose_lock_passphrase_option(tmp_path, monkeypatch):
    Vault.init(tmp_path / "v", Fake(), [OWNER], OWNER)

    async def script(app, pilot, outcome):
        from textual.widgets import Checkbox

        await pilot.press("f2")
        await pilot.pause()
        outcome["value"] = app.screen.query_one("#pref-lock-forget", Checkbox).value

    outcome = _run_tui(monkeypatch, tmp_path / "v", script, lock_clears_passphrase_cache=False)
    assert outcome["value"] is False
