"""Authentication of the cleartext vault policy (``vault.json``).

``vault.json`` must stay readable before any key is unlocked, and older Keys NG
releases reject unknown keys in it, so its format cannot change.  Its security
relevant fields (recipients, signer, trusted signers and the signature
requirement) are protected by two independent, backward-compatible mechanisms:

1. **Local policy pin (trust on first use).**  The first time a vault path is
   opened on a computer, its policy is recorded in a per-user state file outside
   the vault.  On every later open, a change that *weakens* the pinned policy is
   refused until it is authenticated or explicitly approved.  Weakening means:
   signature verification disabled, a trusted signer added, a recipient added,
   or the vault signer replaced by a key that was not already trusted.
   Removals and strengthening changes are adopted silently.

2. **Signed policy statement (``vault.json.sig``).**  Whenever Keys NG writes
   ``vault.json`` it also writes an OpenPGP-signed statement binding the SHA-256
   of the exact ``vault.json`` bytes to a monotonically increasing revision.
   Another computer accepts a weakening change without asking when the
   statement verifies, is signed by a key that the *pinned* policy already
   trusts, matches the current bytes and carries a newer revision than the pin
   (so an old, weaker signed policy cannot be replayed).

Older releases ignore ``vault.json.sig``.  If an older release edits
``vault.json`` the statement no longer matches; newer releases then fall back to
asking the user, exactly as for any unauthenticated change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
import json
import os

from keys_ng.crypto.backend import CryptoBackend
from keys_ng.errors import KeysNGError, VaultError
from keys_ng.storage.atomic import atomic_write_bytes
from keys_ng.storage.config import VaultConfig

POLICY_SIGNATURE_FILE = "vault.json.sig"
_STATEMENT_PURPOSE = "keys-ng-vault-policy"
_PIN_FILE = "vault-policy-pins.json"


class VaultPolicyChanged(VaultError):
    """The vault policy was weakened by an unauthenticated change."""

    def __init__(self, vault_path: Path, changes: list["PolicyChange"]) -> None:
        self.vault_path = vault_path
        self.changes = changes
        details = "; ".join(change.describe() for change in changes)
        super().__init__(
            "The vault security policy (vault.json) was changed outside Keys NG or by an "
            f"unverified computer: {details}. Review it before accepting "
            "(CLI: keys-ng policy accept VAULT)."
        )


@dataclass(slots=True, frozen=True)
class PolicyChange:
    kind: str  # signature-disabled | trusted-signer-added | recipient-added | signer-changed
    value: str = ""

    def describe(self) -> str:
        labels = {
            "signature-disabled": "signature verification disabled",
            "trusted-signer-added": "trusted signer added",
            "recipient-added": "encryption recipient added",
            "signer-changed": "vault signing key changed",
        }
        label = labels.get(self.kind, self.kind)
        return f"{label} {self.value}".strip()


@dataclass(slots=True)
class PolicyPin:
    require_signature: bool
    signer: str | None
    trusted_signers: list[str]
    recipients: list[str]
    revision: int = 0
    vault_json_sha256: str = ""

    @classmethod
    def from_config(cls, config: VaultConfig, raw: bytes, revision: int = 0) -> "PolicyPin":
        return cls(
            require_signature=bool(config.require_signature),
            signer=config.signer.upper() if config.signer else None,
            trusted_signers=sorted({fp.upper() for fp in config.trusted_signers}),
            recipients=sorted({fp.upper() for fp in config.recipients}),
            revision=revision,
            vault_json_sha256=sha256(raw).hexdigest(),
        )

    @classmethod
    def from_json(cls, data: dict) -> "PolicyPin":
        return cls(
            require_signature=bool(data.get("require_signature", True)),
            signer=data.get("signer"),
            trusted_signers=[str(v).upper() for v in data.get("trusted_signers", [])],
            recipients=[str(v).upper() for v in data.get("recipients", [])],
            revision=int(data.get("revision", 0)),
            vault_json_sha256=str(data.get("vault_json_sha256", "")),
        )

    def to_json(self) -> dict:
        return {
            "require_signature": self.require_signature,
            "signer": self.signer,
            "trusted_signers": self.trusted_signers,
            "recipients": self.recipients,
            "revision": self.revision,
            "vault_json_sha256": self.vault_json_sha256,
        }

    @property
    def authorized_signers(self) -> set[str]:
        keys = set(self.trusted_signers)
        if self.signer:
            keys.add(self.signer)
        return keys


def weakening_changes(pinned: PolicyPin, current: VaultConfig) -> list[PolicyChange]:
    """Return the changes from ``pinned`` to ``current`` that reduce security."""
    changes: list[PolicyChange] = []
    if pinned.require_signature and not current.require_signature:
        changes.append(PolicyChange("signature-disabled"))
    trusted = set(pinned.trusted_signers)
    for fp in sorted({fp.upper() for fp in current.trusted_signers} - trusted):
        changes.append(PolicyChange("trusted-signer-added", fp))
    recipients = set(pinned.recipients)
    for fp in sorted({fp.upper() for fp in current.recipients} - recipients):
        changes.append(PolicyChange("recipient-added", fp))
    signer = current.signer.upper() if current.signer else None
    if signer and signer != pinned.signer and signer not in pinned.authorized_signers:
        changes.append(PolicyChange("signer-changed", signer))
    return changes


def state_dir() -> Path:
    """Per-user directory for local security state (outside every vault)."""
    override = os.environ.get("KEYS_NG_STATE_DIR", "").strip()
    if override:
        path = Path(override).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path
    from keys_ng.platform.paths import data_dir

    return data_dir()


class PolicyPinStore:
    """JSON map ``resolved vault path -> PolicyPin`` stored with mode 0600."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (state_dir() / _PIN_FILE)

    def _load_all(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"schema": 1, "vaults": {}}
        except (OSError, json.JSONDecodeError) as exc:
            raise VaultError(f"Cannot read the local vault policy pins ({self.path}): {exc}") from exc
        if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("vaults"), dict):
            raise VaultError(f"Unsupported local vault policy pin file: {self.path}")
        return data

    def get(self, vault_path: Path) -> PolicyPin | None:
        entry = self._load_all()["vaults"].get(str(vault_path))
        return PolicyPin.from_json(entry) if isinstance(entry, dict) else None

    def put(self, vault_path: Path, pin: PolicyPin) -> None:
        data = self._load_all()
        data["vaults"][str(vault_path)] = pin.to_json()
        if os.name != "nt":
            try:
                os.chmod(self.path.parent, 0o700)
            except OSError:
                pass
        atomic_write_bytes(self.path, (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8"))

    def forget(self, vault_path: Path) -> None:
        data = self._load_all()
        if data["vaults"].pop(str(vault_path), None) is not None:
            atomic_write_bytes(self.path, (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8"))


@dataclass(slots=True)
class PolicyStatement:
    """A verified ``vault.json.sig`` statement."""

    revision: int
    vault_json_sha256: str
    signer: str


@dataclass(slots=True)
class PolicyStatus:
    """What Keys NG knows about the authenticity of a vault policy."""

    pinned: bool
    statement: PolicyStatement | None
    statement_error: str | None
    pending_changes: list[PolicyChange] = field(default_factory=list)

    @property
    def signed_current(self) -> bool:
        return self.statement is not None


def _statement_bytes(revision: int, raw_config: bytes) -> bytes:
    statement = {
        "purpose": _STATEMENT_PURPOSE,
        "revision": revision,
        "schema": 1,
        "vault_json_sha256": sha256(raw_config).hexdigest(),
    }
    return json.dumps(statement, sort_keys=True, separators=(",", ":")).encode("utf-8")


def read_policy_statement(vault_path: Path, crypto: CryptoBackend, raw_config: bytes) -> tuple[PolicyStatement | None, str | None]:
    """Verify ``vault.json.sig`` against the current ``vault.json`` bytes.

    Returns ``(statement, None)`` when the signature verifies and matches, or
    ``(None, reason)``.  The caller still has to decide whether the signer is
    authorized; this function only proves who signed what.
    """
    path = vault_path / POLICY_SIGNATURE_FILE
    if not path.exists():
        return None, "missing"
    verify = getattr(crypto, "verify_signed_message", None)
    if verify is None:
        return None, "unsupported by crypto backend"
    try:
        result = verify(path.read_bytes())
    except NotImplementedError:
        return None, "unsupported by crypto backend"
    except (KeysNGError, OSError) as exc:
        return None, f"invalid signature: {exc}"
    if not result.signature_valid or not result.signer_fingerprint:
        return None, "invalid signature"
    try:
        data = json.loads(result.plaintext.decode("utf-8"))
        revision = int(data["revision"])
        digest = str(data["vault_json_sha256"])
        if data.get("purpose") != _STATEMENT_PURPOSE or data.get("schema") != 1 or revision < 1:
            raise ValueError("wrong statement type")
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return None, "malformed statement"
    if digest != sha256(raw_config).hexdigest():
        return None, "statement does not match vault.json (edited by another tool or an older release)"
    signer = (result.primary_signer_fingerprint or result.signer_fingerprint).upper()
    return PolicyStatement(revision, digest, signer), None


def _signed_policy_bytes(crypto: CryptoBackend, config: VaultConfig, raw: bytes, revision: int) -> bytes | None:
    sign = getattr(crypto, "sign_message", None)
    if not config.signer or sign is None:
        return None
    try:
        return sign(_statement_bytes(revision, raw), config.signer)
    except NotImplementedError:
        return None



def check_vault_policy(
    vault_path: Path,
    config: VaultConfig,
    raw_config: bytes,
    crypto: CryptoBackend,
    *,
    store: PolicyPinStore | None = None,
    accept_changes: bool = False,
) -> PolicyStatus:
    """Compare the vault policy with the local pin and update the pin.

    Raises :class:`VaultPolicyChanged` for an unauthenticated weakening change
    unless ``accept_changes`` is true (explicit user approval).
    """
    store = store or PolicyPinStore()
    pinned = store.get(vault_path)
    if pinned is None:
        # First use on this computer: nothing to compare with.  The statement,
        # if any, only seeds the replay counter; it cannot vouch for itself.
        statement, error = read_policy_statement(vault_path, crypto, raw_config)
        initial = PolicyPin.from_config(config, raw_config)
        if statement and statement.signer in initial.authorized_signers:
            initial.revision = statement.revision
        store.put(vault_path, initial)
        return PolicyStatus(False, statement, error)

    digest = sha256(raw_config).hexdigest()
    changes = weakening_changes(pinned, config)
    statement, error = read_policy_statement(vault_path, crypto, raw_config)
    if statement and statement.signer not in pinned.authorized_signers:
        statement, error = None, f"signed by a key that this computer does not trust: {statement.signer}"
    if not changes:
        revision = max(pinned.revision, statement.revision if statement else 0)
        if digest != pinned.vault_json_sha256 or revision != pinned.revision:
            store.put(vault_path, PolicyPin.from_config(config, raw_config, revision))
        return PolicyStatus(True, statement, error)

    if statement and statement.revision <= pinned.revision:
        statement, error = None, "signed policy is not newer than the one already accepted (possible replay)"
    if statement is not None:
        store.put(vault_path, PolicyPin.from_config(config, raw_config, statement.revision))
        return PolicyStatus(True, statement, None)
    if accept_changes:
        store.put(vault_path, PolicyPin.from_config(config, raw_config, pinned.revision))
        return PolicyStatus(True, None, error, changes)
    raise VaultPolicyChanged(vault_path, changes)


def sign_current_policy(vault_path: Path, crypto: CryptoBackend, store: PolicyPinStore) -> None:
    raw = VaultConfig.read_raw(vault_path)
    config = VaultConfig.from_bytes(raw)
    check_vault_policy(vault_path, config, raw, crypto, store=store)
    pin = store.get(vault_path)
    if pin is None or pin.vault_json_sha256 != sha256(raw).hexdigest():
        raise VaultError("Vault policy changed while preparing to sign")
    if not config.signer:
        raise VaultError("The vault has no configured signing key")
    revision = pin.revision + 1
    signed = _signed_policy_bytes(crypto, config, raw, revision)
    if not signed:
        raise VaultError("The crypto backend cannot sign the vault policy")
    atomic_write_bytes(vault_path / POLICY_SIGNATURE_FILE, signed)
    store.put(vault_path, PolicyPin.from_config(config, raw, revision))


def save_vault_config(vault_path: Path, config: VaultConfig, crypto: CryptoBackend, *, store: PolicyPinStore | None = None) -> None:
    """Write ``vault.json`` atomically, sign it when possible and re-pin it."""
    store = store or PolicyPinStore()
    raw = config.to_json().encode("utf-8")
    pinned = store.get(vault_path)
    previous_revision = pinned.revision if pinned else 0
    existing = None
    config_path = vault_path / "vault.json"
    if config_path.exists() and (vault_path / POLICY_SIGNATURE_FILE).exists():
        existing, _error = read_policy_statement(vault_path, crypto, config_path.read_bytes())
    if existing is not None:
        previous_revision = max(previous_revision, existing.revision)
    revision = previous_revision + 1
    signed = _signed_policy_bytes(crypto, config, raw, revision)
    signature_path = vault_path / POLICY_SIGNATURE_FILE
    if signed is None and config.signer and signature_path.exists():
        raise VaultError("Cannot replace a signed vault policy without a new signature")
    if signed:
        atomic_write_bytes(signature_path, signed)
    atomic_write_bytes(config_path, raw)
    if not signed:
        signature_path.unlink(missing_ok=True)
    store.put(vault_path, PolicyPin.from_config(config, raw, revision if signed else previous_revision))
