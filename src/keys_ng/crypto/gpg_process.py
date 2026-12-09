from __future__ import annotations

from dataclasses import dataclass
import os
import subprocess
import threading
import time
from typing import Iterable

from keys_ng.crypto.backend import CryptoBackend, DecryptionResult, KeyInfo
from keys_ng.crypto.discovery import discover_gnupg_executable
from keys_ng.errors import CryptoError
from keys_ng.services.diagnostics import elapsed_ms, get_logger, safe_operation_args
from keys_ng.platform.host import host_argv, host_prefix

_STATUS_PREFIX = "[GNUPG:] "
_LOG = get_logger("crypto.gpg_process")


def _windows_creationflags() -> int:
    """Suppress transient console windows for GnuPG helpers on Windows."""
    if os.name == "nt":
        return int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return 0


@dataclass(slots=True)
class _GpgResult:
    returncode: int
    stdout: bytes
    stderr: bytes
    status: list[str]


def parse_signature_status(status_lines: Iterable[str]) -> tuple[str | None, str | None, bool, bool]:
    """Interpret GnuPG status lines for one decrypt/verify operation.

    Returns ``(signer, primary_signer, signature_valid, decrypted)``.

    A signature is valid only when exactly one signing identity produced a
    ``VALIDSIG`` and no ``BADSIG``/``ERRSIG``/``REVKEYSIG`` was reported.  The
    primary-key fingerprint (field 10 of ``VALIDSIG``) is used for
    authorization so that signing subkeys can be rotated.
    """
    signers: list[tuple[str, str]] = []
    rejected = False
    decrypted = False
    for status in status_lines:
        keyword, _, rest = status.partition(" ")
        if keyword == "VALIDSIG":
            parts = rest.split()
            if not parts:
                rejected = True
                continue
            signer = parts[0].upper()
            primary = parts[9].upper() if len(parts) >= 10 and len(parts[9]) in {40, 64} else signer
            signers.append((signer, primary))
        elif keyword in {"BADSIG", "ERRSIG", "REVKEYSIG"}:
            rejected = True
        elif keyword == "DECRYPTION_OKAY":
            decrypted = True
        elif keyword == "DECRYPTION_FAILED":
            decrypted = False
    distinct = {primary for _signer, primary in signers}
    if rejected or len(distinct) != 1:
        first = signers[0] if signers else (None, None)
        return first[0], first[1], False, decrypted
    signer, primary = signers[-1]
    return signer, primary, True, decrypted


class GPGProcessBackend(CryptoBackend):
    """GnuPG backend using argv arrays and pipes only; never invokes a shell.

    Machine-readable status lines are read from a dedicated pipe on POSIX
    (``--status-fd N``) so that they can never be mixed with human-readable
    diagnostics.  Windows cannot pass extra descriptors to a child process,
    so there the status channel is stderr; GnuPG escapes untrusted strings in
    both channels.
    """

    def __init__(
        self,
        executable: str | None = None,
        gpgconf_executable: str | None = None,
        homedir: str | None = None,
    ) -> None:
        gpg = discover_gnupg_executable("gpg", executable or "")
        gpgconf = discover_gnupg_executable("gpgconf", gpgconf_executable or "")
        self.executable = gpg.path or executable or "gpg"
        self.executable_discovery = gpg
        self.gpgconf_executable = gpgconf.path or gpgconf_executable or "gpgconf"
        self.gpgconf_discovery = gpgconf
        self.homedir = homedir
        _LOG.debug(
            "gpg.backend.init gpg_method=%s gpgconf_method=%s gpg_found=%s gpgconf_found=%s",
            gpg.method, gpgconf.method, bool(gpg.path), bool(gpgconf.path),
        )

    def _base_args(self) -> list[str]:
        return ["--homedir", self.homedir] if self.homedir else []

    def _execute(self, args: list[str], data: bytes, *, status: bool) -> _GpgResult:
        operation = safe_operation_args(args)
        started = time.perf_counter()
        _LOG.debug("gpg.run.start operation=%s input_bytes=%d discovery=%s", operation, len(data), self.executable_discovery.method)
        use_pipe = status and os.name != "nt"
        read_fd = write_fd = -1
        prefix = host_prefix()
        if use_pipe:
            read_fd, write_fd = os.pipe()
            status_args = ["--status-fd", str(write_fd)]
            if prefix:
                prefix = [prefix[0], f"--forward-fd={write_fd}", *prefix[1:]]
        elif status:
            status_args = ["--status-fd", "2"]
        else:
            status_args = []
        argv = [*prefix, self.executable, *self._base_args(), *status_args, *args]
        chunks: list[bytes] = []
        reader: threading.Thread | None = None
        try:
            proc = subprocess.Popen(
                argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                env=os.environ.copy(),
                creationflags=_windows_creationflags(),
                pass_fds=(write_fd,) if use_pipe else (),
            )
        except OSError as exc:
            if use_pipe:
                os.close(read_fd)
                os.close(write_fd)
            _LOG.exception("gpg.run.os_error operation=%s duration_ms=%.1f", operation, elapsed_ms(started))
            raise CryptoError(f"Unable to execute GnuPG ({self.executable_discovery.method}): {exc}") from exc
        if use_pipe:
            os.close(write_fd)

            def drain() -> None:
                with os.fdopen(read_fd, "rb") as handle:
                    chunks.append(handle.read())

            reader = threading.Thread(target=drain, daemon=True)
            reader.start()
        stdout, stderr = proc.communicate(data)
        if reader is not None:
            reader.join(timeout=10)
        raw_status = b"".join(chunks) if use_pipe else (stderr if status else b"")
        lines = [
            line[len(_STATUS_PREFIX):]
            for line in raw_status.decode("utf-8", "replace").splitlines()
            if line.startswith(_STATUS_PREFIX)
        ]
        _LOG.debug(
            "gpg.run.end operation=%s duration_ms=%.1f returncode=%d stdout_bytes=%d stderr_bytes=%d",
            operation, elapsed_ms(started), proc.returncode, len(stdout or b""), len(stderr or b""),
        )
        return _GpgResult(proc.returncode, stdout or b"", stderr or b"", lines)

    @staticmethod
    def _fail(result: _GpgResult) -> CryptoError:
        human = [line for line in result.stderr.decode("utf-8", "replace").splitlines() if not line.startswith(_STATUS_PREFIX)]
        return CryptoError(f"GnuPG failed with status {result.returncode}: {chr(10).join(human).strip()}")

    def _run(self, args: Iterable[str], data: bytes = b"", *, check: bool = True, status: bool = False) -> _GpgResult:
        result = self._execute(list(args), data, status=status)
        if check and result.returncode != 0:
            raise self._fail(result)
        return result

    def encrypt(self, plaintext: bytes, recipients: list[str], signer: str | None = None) -> bytes:
        if not recipients:
            raise CryptoError("At least one recipient is required")
        # Recipients are always full fingerprints taken from an authenticated
        # vault policy (see storage.policy), so the web-of-trust is bypassed.
        args = ["--batch", "--yes", "--no-tty", "--trust-model", "always", "--output", "-"]
        for recipient in recipients:
            args.extend(["--recipient", recipient])
        if signer:
            args.extend(["--local-user", signer, "--sign"])
        args.append("--encrypt")
        return self._run(args, plaintext).stdout

    def _open_message(self, message: bytes, *, require_encryption: bool) -> DecryptionResult:
        result = self._run(["--batch", "--yes", "--no-tty", "--decrypt", "--output", "-"], message, status=True)
        signer, primary, valid, decrypted = parse_signature_status(result.status)
        if require_encryption and not decrypted:
            raise CryptoError("The OpenPGP data is not an encrypted message")
        if not require_encryption and decrypted:
            raise CryptoError("Expected a signed message, got an encrypted one")
        return DecryptionResult(result.stdout, signer, valid, primary, decrypted)

    def decrypt(self, ciphertext: bytes) -> DecryptionResult:
        return self._open_message(ciphertext, require_encryption=True)

    def sign_message(self, data: bytes, signer: str) -> bytes:
        return self._run(["--batch", "--yes", "--no-tty", "--local-user", signer, "--output", "-", "--sign"], data).stdout

    def verify_signed_message(self, message: bytes) -> DecryptionResult:
        return self._open_message(message, require_encryption=False)

    def list_keys(self, secret: bool = False, *, keygrips: bool = False, selectors: list[str] | None = None) -> list[KeyInfo]:
        command = "--list-secret-keys" if secret else "--list-keys"
        args = ["--batch", "--with-colons", "--fixed-list-mode", "--fingerprint", "--fingerprint", command, *(selectors or [])]
        proc = self._run(args)
        keys: list[KeyInfo] = []
        current: dict | None = None
        for line in proc.stdout.decode("utf-8", "replace").splitlines():
            fields = line.split(":")
            kind = fields[0]
            if kind in {"pub", "sec"}:
                if current and current.get("fingerprint"):
                    keys.append(KeyInfo(**current))
                validity = fields[1]
                caps = fields[11] if len(fields) > 11 else ""
                current = {
                    "fingerprint": "",
                    "user_ids": (),
                    # Upper-case letters in field 12 are the usable capabilities
                    # of the whole key (primary + valid subkeys).
                    "can_encrypt": "E" in caps,
                    "can_sign": "S" in caps,
                    "secret": kind == "sec",
                    "revoked": validity == "r",
                    "expired": validity == "e",
                }
            elif kind == "fpr" and current is not None and not current["fingerprint"]:
                current["fingerprint"] = fields[9].upper()
            elif kind == "uid" and current is not None:
                current["user_ids"] = (*current["user_ids"], fields[9])
        if current and current.get("fingerprint"):
            keys.append(KeyInfo(**current))
        return keys

    def import_public_key(self, key_data: bytes) -> list[str]:
        result = self._run(["--batch", "--yes", "--import"], key_data, status=True)
        imported: list[str] = []
        for status in result.status:
            keyword, _, rest = status.partition(" ")
            if keyword == "IMPORT_OK":
                parts = rest.split()
                if len(parts) >= 2:
                    imported.append(parts[1].upper())
        imported = list(dict.fromkeys(imported))
        usable = {key.fingerprint: key for key in self.list_keys(secret=False) if key.can_encrypt and not key.revoked and not key.expired}
        return [fp for fp in imported if fp in usable]

    def resolve_fingerprint(self, selector: str, secret: bool = False) -> str:
        needle = selector.strip().upper()
        if len(needle) not in {40, 64} or any(ch not in "0123456789ABCDEF" for ch in needle):
            raise CryptoError("Keys NG requires a full OpenPGP fingerprint (40 or 64 hexadecimal characters), not a name or key ID")
        matches = [key for key in self.list_keys(secret=secret) if key.fingerprint == needle]
        if len(matches) != 1:
            raise CryptoError(f"OpenPGP fingerprint not found: {selector}")
        return matches[0].fingerprint

    def _keygrips(self, fingerprints: list[str]) -> list[str]:
        if not fingerprints:
            return []
        result = self._run(
            ["--batch", "--with-colons", "--with-keygrip", "--list-secret-keys", *fingerprints],
            check=False,
        )
        grips: list[str] = []
        for line in result.stdout.decode("utf-8", "replace").splitlines():
            fields = line.split(":")
            if fields[0] == "grp" and len(fields) > 9 and fields[9]:
                grips.append(fields[9].upper())
        return list(dict.fromkeys(grips))

    def forget_cached_passphrases(self, fingerprints: list[str]) -> int:
        """Clear gpg-agent's passphrase cache for the given keys only.

        Unlike :meth:`hard_lock` this does not stop the agent, so other
        applications and unrelated keys are unaffected.  Smartcard PINs are
        cached by scdaemon and are not cleared by this call.
        """
        grips = self._keygrips(fingerprints)
        if not grips:
            return 0
        connect = discover_gnupg_executable("gpg-connect-agent", "")
        if not connect.path:
            raise CryptoError("gpg-connect-agent is not available; cannot clear the passphrase cache")
        script = "".join(f"CLEAR_PASSPHRASE --mode=normal {grip}\n" for grip in grips) + "/bye\n"
        args = [connect.path, *self._base_args()]
        try:
            proc = subprocess.run(
                host_argv(args), input=script.encode("ascii"), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                check=False, shell=False, creationflags=_windows_creationflags(),
            )
        except OSError as exc:
            raise CryptoError(f"Unable to execute gpg-connect-agent: {exc}") from exc
        if proc.returncode != 0 or b"ERR" in proc.stdout:
            raise CryptoError(proc.stderr.decode("utf-8", "replace").strip() or "gpg-agent refused to clear the passphrase cache")
        return len(grips)

    def hard_lock(self) -> None:
        if not self.gpgconf_discovery.path and self.gpgconf_executable == "gpgconf":
            raise CryptoError("gpgconf is not available; cannot hard-lock gpg-agent")
        args = [self.gpgconf_executable]
        if self.homedir:
            args += ["--homedir", self.homedir]
        args += ["--kill", "gpg-agent"]
        try:
            proc = subprocess.run(
                host_argv(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                check=False, shell=False, creationflags=_windows_creationflags(),
            )
        except OSError as exc:
            raise CryptoError(f"Unable to execute gpgconf ({self.gpgconf_discovery.method}): {exc}") from exc
        if proc.returncode != 0:
            raise CryptoError(proc.stderr.decode("utf-8", "replace").strip() or "Unable to stop gpg-agent")

    def diagnose(self) -> list[tuple[str, bool, str]]:
        exe = self.executable_discovery.path
        checks = [("gpg", bool(exe), f"{exe or 'not found'} ({self.executable_discovery.method})")]
        agent = self.gpgconf_discovery.path
        checks.append(("gpgconf", bool(agent), f"{agent or 'not found'} ({self.gpgconf_discovery.method})"))
        if exe:
            try:
                proc = self._run(["--version"], check=False)
                first = proc.stdout.decode("utf-8", "replace").splitlines()[0] if proc.stdout else "unknown version"
                checks.append(("gpg-version", proc.returncode == 0, first))
                public = self.list_keys(secret=False)
                secret = self.list_keys(secret=True)
                checks.append(("public-keys", bool(public), f"{len(public)} usable/listed"))
                checks.append(("secret-keys", bool(secret), f"{len(secret)} usable/listed"))
            except (OSError, CryptoError) as exc:
                checks.append(("gpg-version", False, str(exc)))
        return checks
