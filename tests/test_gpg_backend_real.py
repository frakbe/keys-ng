"""Real-GnuPG regression tests for the process backend (skipped without gpg)."""
import shutil
import subprocess

import pytest

from keys_ng.crypto.gpg_process import GPGProcessBackend, parse_signature_status
from keys_ng.errors import CryptoError

pytestmark = pytest.mark.skipif(not shutil.which("gpg"), reason="GnuPG is not installed")


def _make_key(home, name):
    base = ["gpg", "--homedir", str(home), "--batch", "--pinentry-mode", "loopback", "--passphrase", ""]
    subprocess.run([*base, "--quick-gen-key", f"{name} <{name}@example.test>", "ed25519", "sign", "0"], check=True, capture_output=True)
    out = subprocess.run(["gpg", "--homedir", str(home), "--with-colons", "--list-keys", f"{name}@example.test"], check=True, capture_output=True).stdout.decode()
    fpr = next(line.split(":")[9] for line in out.splitlines() if line.startswith("fpr"))
    subprocess.run([*base, "--quick-add-key", fpr, "cv25519", "encr", "0"], check=True, capture_output=True)
    return fpr


@pytest.fixture()
def gpg_home(tmp_path):
    home = tmp_path / "gnupg"
    home.mkdir(mode=0o700)
    yield home
    subprocess.run(["gpgconf", "--homedir", str(home), "--kill", "all"], capture_output=True)


def test_status_channel_signature_and_encryption_flags(gpg_home):
    fpr = _make_key(gpg_home, "owner")
    crypto = GPGProcessBackend(homedir=str(gpg_home))
    result = crypto.decrypt(crypto.encrypt(b"secret", [fpr], fpr))
    assert result.plaintext == b"secret"
    assert result.signature_valid and result.primary_signer_fingerprint == fpr
    assert result.encrypted is True


def test_decrypt_rejects_signed_but_unencrypted_message(gpg_home):
    fpr = _make_key(gpg_home, "owner")
    crypto = GPGProcessBackend(homedir=str(gpg_home))
    signed_only = crypto.sign_message(b'{"title":"x"}', fpr)
    with pytest.raises(CryptoError):
        crypto.decrypt(signed_only)
    verified = crypto.verify_signed_message(signed_only)
    assert verified.signature_valid and verified.plaintext == b'{"title":"x"}'
    with pytest.raises(CryptoError):
        crypto.verify_signed_message(crypto.encrypt(b"x", [fpr], fpr))


def test_import_public_key_returns_only_the_imported_key(gpg_home, tmp_path):
    _make_key(gpg_home, "owner")
    other_home = tmp_path / "other"
    other_home.mkdir(mode=0o700)
    try:
        other = _make_key(other_home, "colleague")
        exported = subprocess.run(["gpg", "--homedir", str(other_home), "--export", other], check=True, capture_output=True).stdout
    finally:
        subprocess.run(["gpgconf", "--homedir", str(other_home), "--kill", "all"], capture_output=True)
    assert GPGProcessBackend(homedir=str(gpg_home)).import_public_key(exported) == [other.upper()]


def test_forget_cached_passphrases_targets_vault_keys(gpg_home):
    if not shutil.which("gpg-connect-agent"):
        pytest.skip("gpg-connect-agent is not installed")
    fpr = _make_key(gpg_home, "owner")
    crypto = GPGProcessBackend(homedir=str(gpg_home))
    assert crypto.forget_cached_passphrases([fpr]) == 2  # primary + encryption subkey


def test_status_parser_rejects_ambiguous_or_revoked_signatures():
    a, b = "A" * 40, "B" * 40
    assert parse_signature_status([f"VALIDSIG {a} x x x x x x x x {a}", "DECRYPTION_OKAY"])[2:] == (True, True)
    assert parse_signature_status([f"VALIDSIG {a} x x x x x x x x {a}", f"VALIDSIG {b} x x x x x x x x {b}"])[2] is False
    assert parse_signature_status([f"VALIDSIG {a} x x x x x x x x {a}", f"REVKEYSIG {a} name"])[2] is False
    assert parse_signature_status(["ERRSIG 1 2 3 4 5 6"])[2] is False
