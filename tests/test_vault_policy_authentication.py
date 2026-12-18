"""Attacker-model tests for the authenticated vault policy (vault.json)."""
import json

import pytest

from keys_ng.crypto.backend import CryptoBackend, DecryptionResult, KeyInfo
from keys_ng.errors import VaultError
from keys_ng.models import Entry
from keys_ng.services.trusted_signers import add_trusted_signer, remove_trusted_signer
from keys_ng.storage.policy import POLICY_SIGNATURE_FILE, PolicyPinStore, VaultPolicyChanged
from keys_ng.storage.vault import Vault

OWNER = "A" * 40
ATTACKER = "B" * 40
COLLEAGUE = "C" * 40


class SigningFake(CryptoBackend):
    """Fake OpenPGP: encryption is a prefix, signatures name the signer."""

    def __init__(self, me: str = OWNER) -> None:
        self.me = me
        self.forgotten: list[list[str]] = []

    def encrypt(self, plaintext, recipients, signer=None):
        return b"ENC:" + (signer or "").encode() + b":" + plaintext

    def decrypt(self, ciphertext):
        signer, _, plaintext = ciphertext.removeprefix(b"ENC:").partition(b":")
        fp = signer.decode() or None
        return DecryptionResult(plaintext, fp, bool(fp), fp, True)

    def sign_message(self, data, signer):
        return b"SIG:" + signer.encode() + b":" + data

    def verify_signed_message(self, message):
        signer, _, data = message.removeprefix(b"SIG:").partition(b":")
        return DecryptionResult(data, signer.decode(), True, signer.decode(), False)

    def list_keys(self, secret=False):
        return [KeyInfo(fp, (fp[:4],), True, True, secret) for fp in (OWNER, ATTACKER, COLLEAGUE)]

    def resolve_fingerprint(self, selector, secret=False):
        return selector.upper()

    def forget_cached_passphrases(self, fingerprints):
        self.forgotten.append(list(fingerprints))
        return len(fingerprints)

    def diagnose(self):
        return []


def _edit_config(root, **changes):
    path = root / "vault.json"
    data = json.loads(path.read_text())
    for key, value in changes.items():
        data[key] = value(data[key]) if callable(value) else value
    path.write_text(json.dumps(data))


@pytest.fixture()
def vault_root(tmp_path):
    root = tmp_path / "vault"
    vault = Vault.init(root, SigningFake(), [OWNER], OWNER)
    vault.save_entry(Entry.create("Bank", password="pw"))
    return root


def test_new_vault_has_signed_policy_statement(vault_root):
    assert (vault_root / POLICY_SIGNATURE_FILE).read_bytes().startswith(b"SIG:" + OWNER.encode())
    assert Vault(vault_root, SigningFake()).policy_status.pinned


def test_disabling_signatures_is_refused_until_accepted(vault_root):
    _edit_config(vault_root, require_signature=False)
    with pytest.raises(VaultPolicyChanged) as exc:
        Vault(vault_root, SigningFake())
    assert [c.kind for c in exc.value.changes] == ["signature-disabled"]
    vault = Vault(vault_root, SigningFake(), accept_policy_change=True)
    assert vault.config.require_signature is False
    Vault(vault_root, SigningFake())  # accepted once, now pinned


def test_injected_recipient_and_trusted_signer_are_refused(vault_root):
    _edit_config(vault_root, recipients=lambda r: r + [ATTACKER], trusted_signers=lambda t: t + [ATTACKER])
    with pytest.raises(VaultPolicyChanged) as exc:
        Vault(vault_root, SigningFake())
    assert {(c.kind, c.value) for c in exc.value.changes} == {
        ("recipient-added", ATTACKER),
        ("trusted-signer-added", ATTACKER),
    }


def test_signer_replacement_is_refused(vault_root):
    _edit_config(vault_root, signer=ATTACKER, trusted_signers=[OWNER])
    with pytest.raises(VaultPolicyChanged) as exc:
        Vault(vault_root, SigningFake())
    assert [c.kind for c in exc.value.changes] == ["signer-changed"]


def test_change_made_through_keys_ng_is_accepted_locally(vault_root):
    vault = Vault(vault_root, SigningFake())
    add_trusted_signer(vault, COLLEAGUE)
    assert COLLEAGUE in Vault(vault_root, SigningFake()).config.trusted_signers


def test_signed_change_from_another_computer_is_accepted(vault_root, tmp_path):
    other_computer = PolicyPinStore(tmp_path / "other" / "pins.json")
    Vault(vault_root, SigningFake(), policy_store=other_computer)  # first use pins the old policy
    add_trusted_signer(Vault(vault_root, SigningFake()), COLLEAGUE)  # owner's computer, signed
    vault = Vault(vault_root, SigningFake(), policy_store=other_computer)
    assert COLLEAGUE in vault.config.trusted_signers
    assert vault.policy_status.statement is not None


def test_replayed_old_signed_policy_is_refused(vault_root, tmp_path):
    vault = Vault(vault_root, SigningFake())
    add_trusted_signer(vault, COLLEAGUE)
    old_config = (vault_root / "vault.json").read_bytes()
    old_statement = (vault_root / POLICY_SIGNATURE_FILE).read_bytes()
    remove_trusted_signer(Vault(vault_root, SigningFake()), COLLEAGUE)
    # Attacker restores the older, weaker but genuinely signed policy.
    (vault_root / "vault.json").write_bytes(old_config)
    (vault_root / POLICY_SIGNATURE_FILE).write_bytes(old_statement)
    with pytest.raises(VaultPolicyChanged):
        Vault(vault_root, SigningFake())


def test_statement_signed_by_untrusted_key_is_ignored(vault_root):
    _edit_config(vault_root, require_signature=False)
    raw = (vault_root / "vault.json").read_bytes()
    from keys_ng.storage.policy import _statement_bytes
    (vault_root / POLICY_SIGNATURE_FILE).write_bytes(b"SIG:" + ATTACKER.encode() + b":" + _statement_bytes(99, raw))
    with pytest.raises(VaultPolicyChanged):
        Vault(vault_root, SigningFake())


def test_edit_by_older_release_requires_confirmation_elsewhere(vault_root, tmp_path):
    other_computer = PolicyPinStore(tmp_path / "other" / "pins.json")
    Vault(vault_root, SigningFake(), policy_store=other_computer)
    # An older release rewrites vault.json without updating the statement.
    _edit_config(vault_root, trusted_signers=lambda t: t + [COLLEAGUE])
    with pytest.raises(VaultPolicyChanged):
        Vault(vault_root, SigningFake(), policy_store=other_computer)


def test_removals_are_adopted_silently_and_cannot_be_reverted(vault_root):
    add_trusted_signer(Vault(vault_root, SigningFake()), COLLEAGUE)
    _edit_config(vault_root, trusted_signers=[OWNER])  # unsigned removal
    Vault(vault_root, SigningFake())
    _edit_config(vault_root, trusted_signers=[OWNER, COLLEAGUE])
    with pytest.raises(VaultPolicyChanged):
        Vault(vault_root, SigningFake())


def test_existing_vault_without_statement_or_pin_still_opens(vault_root):
    (vault_root / POLICY_SIGNATURE_FILE).unlink()
    PolicyPinStore().forget(vault_root.resolve())
    vault = Vault(vault_root, SigningFake())
    assert vault.list_items()[0].title == "Bank"
    assert not vault.policy_status.pinned


def test_unknown_vault_json_keys_are_rejected(vault_root):
    _edit_config(vault_root, require_signature=True)
    data = json.loads((vault_root / "vault.json").read_text())
    data["extra"] = 1
    (vault_root / "vault.json").write_text(json.dumps(data))
    with pytest.raises(VaultError):
        Vault(vault_root, SigningFake())


def test_reindex_refuses_record_renamed_to_another_uuid(vault_root):
    vault = Vault(vault_root, SigningFake())
    entry_id = vault.list_items()[0].id
    records = vault_root / "records"
    (records / f"{entry_id}.gpg").rename(records / "00000000-0000-4000-8000-000000000000.gpg")
    with pytest.raises(VaultError):
        vault.reindex()


def test_normal_lock_forgets_vault_key_passphrases(vault_root):
    crypto = SigningFake()
    vault = Vault(vault_root, crypto)
    vault.lock()
    assert crypto.forgotten == [[OWNER]]
    vault.unlock()
    vault.forget_passphrases_on_lock = False
    vault.lock()
    assert len(crypto.forgotten) == 1


def test_lock_succeeds_when_agent_cache_cannot_be_cleared(vault_root):
    class Broken(SigningFake):
        def forget_cached_passphrases(self, fingerprints):
            raise RuntimeError("no agent")

    vault = Vault(vault_root, Broken())
    vault.lock()
    assert vault.locked and vault.last_lock_warning == "no agent"


def test_reader_records_latest_revision_after_skipping_an_update(vault_root, tmp_path):
    reader = PolicyPinStore(tmp_path / "reader" / "pins.json")
    Vault(vault_root, SigningFake(), policy_store=reader)
    writer = Vault(vault_root, SigningFake())
    add_trusted_signer(writer, COLLEAGUE)
    remove_trusted_signer(writer, COLLEAGUE)
    Vault(vault_root, SigningFake(), policy_store=reader)
    assert reader.get(vault_root).revision == writer.policy_store.get(vault_root).revision


def test_policy_sign_failure_preserves_statement_config_and_pin(vault_root, monkeypatch):
    from argparse import Namespace
    from keys_ng.cli.main import _run_policy
    from keys_ng.errors import CryptoError

    def unavailable(*args):
        raise CryptoError("Signing key unavailable")

    backend = SigningFake()
    monkeypatch.setattr(backend, "sign_message", unavailable)
    files = [vault_root / "vault.json", vault_root / POLICY_SIGNATURE_FILE, PolicyPinStore().path]
    before = [path.read_bytes() for path in files]
    with pytest.raises(CryptoError, match="unavailable"):
        _run_policy(Namespace(vault=vault_root, policy_command="sign"), backend)
    assert [path.read_bytes() for path in files] == before
