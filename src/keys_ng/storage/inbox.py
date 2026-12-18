from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import time
import uuid

from keys_ng.crypto.backend import CryptoBackend
from keys_ng.models import Entry
from keys_ng.services.references import parse_entry_reference
from keys_ng.services.diagnostics import elapsed_ms, get_logger
from keys_ng.storage.atomic import atomic_write_ciphertext
from keys_ng.storage.vault import INBOX_DIR, Vault

_LOG = get_logger("storage.inbox")


_SAFE_URL_SCHEMES = {"http", "https"}


@dataclass(slots=True, frozen=True)
class InboxRisk:
    """Executable or credential-reaching content found in an inbox entry."""

    kind: str  # command-action | ssh-options | ssh-x11 | url-scheme | reference
    detail: str


def untrusted_content(entry: Entry) -> list[InboxRisk]:
    """List content that an unauthenticated sender must not be able to plant.

    * command actions and advanced SSH options can run programs
      (``ProxyCommand``, ``LocalCommand``, ``-F``...);
    * SSH X11 forwarding gives the remote host access to the local display;
    * non-web URL schemes can start local handlers;
    * ``{REF:...}`` fields resolve *other* entries' usernames/passwords and
      would hand them to a host chosen by the sender.
    """
    risks: list[InboxRisk] = []
    for value in [*entry.usernames, entry.password]:
        if parse_entry_reference(value):
            risks.append(InboxRisk("reference", str(value)))
    for action in entry.actions:
        if action.type == "command":
            risks.append(InboxRisk("command-action", " ".join(action.argv)))
        if action.type == "ssh" and action.ssh_options:
            risks.append(InboxRisk("ssh-options", " ".join(action.ssh_options)))
        if action.type == "ssh" and action.ssh_x11_forwarding != "off":
            risks.append(InboxRisk("ssh-x11", f"-{action.ssh_x11_forwarding}"))
        if action.type == "url":
            from urllib.parse import urlsplit
            scheme = urlsplit((action.url or "").strip()).scheme.lower()
            if scheme and scheme not in _SAFE_URL_SCHEMES:
                risks.append(InboxRisk("url-scheme", str(action.url)))
        if parse_entry_reference(action.username):
            risks.append(InboxRisk("reference", str(action.username)))
    return risks


def neutralize_untrusted_content(entry: Entry) -> list[InboxRisk]:
    """Disarm :func:`untrusted_content` in place, preserving it as text in Notes."""
    risks = untrusted_content(entry)
    if not risks:
        return []
    entry.usernames = [name for name in entry.usernames if not parse_entry_reference(name)]
    if parse_entry_reference(entry.password):
        entry.password = None
    kept = []
    for action in entry.actions:
        if action.type == "command":
            continue
        if action.type == "url":
            from urllib.parse import urlsplit
            scheme = urlsplit((action.url or "").strip()).scheme.lower()
            if scheme and scheme not in _SAFE_URL_SCHEMES:
                continue
        if action.type == "ssh":
            action.ssh_options = []
            action.ssh_x11_forwarding = "off"
        if parse_entry_reference(action.username):
            action.username = None
        kept.append(action)
    entry.actions = kept
    block = "\n".join(f"- {risk.kind}: {risk.detail}" for risk in risks)
    note = "[Keys NG: content from an unsigned Inbox item was disabled and kept here as text]\n" + block
    entry.notes = f"{entry.notes.rstrip()}\n\n{note}" if entry.notes.strip() else note
    return risks


@dataclass(slots=True)
class InboxInspection:
    path: Path
    entry: Entry | None
    decryptable: bool
    signed: bool
    signature_valid: bool
    signer_fingerprint: str | None
    signer_authorized: bool
    error: str | None = None
    risks: list[InboxRisk] = field(default_factory=list)

    @property
    def importable(self) -> bool:
        return self.decryptable and self.entry is not None and self.signature_valid and self.signer_authorized

    @property
    def status(self) -> str:
        if not self.decryptable:
            return "cannot-decrypt"
        if self.error:
            return "malformed"
        if not self.signed:
            return "unsigned"
        if not self.signature_valid:
            return "invalid-signature"
        if not self.signer_authorized:
            return "untrusted-signer"
        return "trusted"


def write_encrypted_entry(output_path: str | Path, entry: Entry, crypto: CryptoBackend, recipients: list[str], signer: str | None = None) -> Path:
    """Encrypt one standalone entry to an arbitrary ciphertext path."""
    entry.validate()
    destination = Path(output_path).expanduser().resolve()
    ciphertext = crypto.encrypt(entry.to_bytes(), recipients, signer)
    atomic_write_ciphertext(destination, ciphertext)
    return destination


def deposit_entry(vault_path: str | Path, entry: Entry, crypto: CryptoBackend, recipients: list[str], signer: str | None = None) -> Path:
    """Write a new encrypted inbox item without requiring access to the vault catalog."""
    root = Path(vault_path).expanduser().resolve()
    return write_encrypted_entry(root / INBOX_DIR / f"{uuid.uuid4()}.gpg", entry, crypto, recipients, signer)


def pending_inbox_paths(vault: Vault) -> list[Path]:
    """Return pending ciphertexts without decrypting them."""
    return sorted((vault.path / INBOX_DIR).glob("*.gpg"))


def inspect_inbox_item(vault: Vault, path: Path) -> InboxInspection:
    """Decrypt and classify one inbox item without modifying the vault."""
    started = time.perf_counter()
    _LOG.debug("inbox.inspect.start")
    try:
        result = vault.crypto.decrypt(path.read_bytes())
    except Exception as exc:
        _LOG.info("inbox.inspect.end status=cannot-decrypt duration_ms=%.1f", elapsed_ms(started))
        return InboxInspection(path, None, False, False, False, None, False, type(exc).__name__)
    signed = bool(result.signer_fingerprint)
    signer = (result.primary_signer_fingerprint or result.signer_fingerprint)
    authorized = bool(signer and signer.upper() in {fp.upper() for fp in vault.config.trusted_signers})
    try:
        entry = Entry.from_bytes(result.plaintext)
    except Exception as exc:
        _LOG.info("inbox.inspect.end status=malformed duration_ms=%.1f", elapsed_ms(started))
        return InboxInspection(path, None, True, signed, result.signature_valid, signer, authorized, type(exc).__name__)
    inspection = InboxInspection(path, entry, True, signed, result.signature_valid, signer, authorized, risks=untrusted_content(entry))
    _LOG.info(
        "inbox.inspect.end status=%s signed=%s signature_valid=%s signer_authorized=%s duration_ms=%.1f",
        inspection.status, signed, result.signature_valid, authorized, elapsed_ms(started),
    )
    return inspection


def inspect_inbox(vault: Vault) -> list[InboxInspection]:
    paths = pending_inbox_paths(vault)
    _LOG.info("inbox.scan count=%d", len(paths))
    return [inspect_inbox_item(vault, path) for path in paths]


def import_inbox_item(vault: Vault, inspection: InboxInspection, *, delete_after: bool = True, accept_unsigned: bool = False) -> str:
    """Import one already inspected item and re-encrypt/sign it with vault policy."""
    started = time.perf_counter()
    _LOG.debug("inbox.import.start status=%s", inspection.status)
    if not inspection.decryptable or inspection.entry is None:
        raise ValueError("inbox item cannot be decrypted or parsed")
    if inspection.signed:
        if not inspection.signature_valid:
            raise ValueError("inbox item has an invalid signature")
        if not inspection.signer_authorized:
            raise ValueError("inbox signature is valid, but the signer is not authorized by this vault")
    elif not accept_unsigned:
        raise ValueError("unsigned inbox item; explicit unsigned approval is required")
    else:
        # The sender cannot be authenticated: keep the data, never its
        # executable parts or links to other entries' credentials.
        neutralize_untrusted_content(inspection.entry)
        if untrusted_content(inspection.entry):
            raise ValueError("Unsigned Inbox item still contains active content")
    target = vault.path / "records" / f"{inspection.entry.id}.gpg"
    if target.exists():
        raise ValueError(f"entry id already exists: {inspection.entry.id}")
    vault.save_entry(inspection.entry)
    if delete_after:
        inspection.path.unlink()
    _LOG.info("inbox.import.end duration_ms=%.1f", elapsed_ms(started))
    return inspection.entry.id


def delete_inbox_item(vault: Vault, path: Path) -> None:
    resolved = path.resolve()
    inbox = (vault.path / INBOX_DIR).resolve()
    if resolved.parent != inbox or resolved.suffix.lower() != ".gpg":
        raise ValueError("refusing to delete a path outside the vault inbox")
    resolved.unlink()


def import_inbox(vault: Vault, *, delete_after: bool = True, accept_unsigned: bool = False) -> list[tuple[Path, str]]:
    """Import all inbox records, preserving failed source files."""
    results: list[tuple[Path, str]] = []
    for inspection in inspect_inbox(vault):
        try:
            import_inbox_item(vault, inspection, delete_after=delete_after, accept_unsigned=accept_unsigned)
            results.append((inspection.path, "ok"))
        except Exception as exc:
            results.append((inspection.path, f"error: {exc}"))
    return results
