import sys

import pytest

from keys_ng.services import clipboard


def test_powershell_copy_uses_privacy_formats_and_stdin(monkeypatch):
    calls = []
    monkeypatch.setattr(clipboard, "_run_clipboard_command", lambda argv, input_bytes=None, timeout=3.0: calls.append((argv, input_bytes)) or b"")
    clipboard.set_native_clipboard("s3cret", backend="pwsh")
    argv, data = calls[0]
    assert "-STA" in argv and "CanIncludeInClipboardHistory" in argv[-1]
    assert data == b"s3cret" and all("s3cret" not in part for part in argv)


def test_powershell_copy_reports_failure_without_plain_copy(monkeypatch):
    calls = []

    def fake(argv, input_bytes=None, timeout=3.0):
        calls.append(argv)
        if "-STA" in argv:
            raise clipboard.ClipboardUnavailable("no forms")
        return b""

    monkeypatch.setattr(clipboard, "_run_clipboard_command", fake)
    with pytest.raises(clipboard.ClipboardUnavailable, match="no forms"):
        clipboard.set_native_clipboard("x", backend="powershell")
    assert len(calls) == 1


def test_gui_lock_clears_only_clipboard_content_owned_by_keys_ng(monkeypatch):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication([])
    board = app.clipboard()
    board.setText("user text")
    assert clipboard.clear_owned_qt_clipboard() is False
    assert board.text() == "user text"
    clipboard.copy_secret_qt("secret", 60_000)
    assert board.text() == "secret"
    assert clipboard.clear_owned_qt_clipboard() is True
    assert board.text() == ""
