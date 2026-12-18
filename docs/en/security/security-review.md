# Security reviews

This document records the security reviews of Keys NG, what was fixed, and the risks that remain. None of them is an independent audit: they are internal engineering reviews. The external review package is in [external-review.md](external-review.md).

## Status

| Release | Review | Result |
| --- | --- | --- |
| 0.1.18 (M1.18) | Internal review of crypto invocation, integrity, file writes, parsers, launchers | SR-117-01…04 fixed |
| 0.2.2 / 0.2.3 | Assisted code review (December 2026) | 1 high, 4 medium, 5 low, 3 informational findings |
| 0.3.0 | Fixes for the 0.2.2/0.2.3 review, with attacker-model tests | All findings fixed or documented as accepted risk (below) |

## Review of 0.2.2/0.2.3 and fixes in 0.3.0

Method: manual reading of the whole source tree, Bandit and the project's AST check, and proofs of concept against real GnuPG 2.4 with disposable keys. Each fix has regression tests: `tests/test_vault_policy_authentication.py`, `tests/test_untrusted_input_hardening.py`, `tests/test_gpg_backend_real.py`, `tests/test_tui_pilot_security.py`, `tests/test_clipboard_privacy.py`, and `tools/smoke_gpg.py`.

### SR-030-01 (High) — vault policy was not authenticated

**Problem.** `vault.json` is clear text and decides whether signatures are checked (`require_signature`) and whose signatures count (`trusted_signers`). Anyone able to write to a synchronized vault could:

1. set `require_signature` to false;
2. replace a record with an unsigned one encrypted to the owner's public key (for example an SSH entry with `ProxyCommand`).

The owner then saw a hash mismatch and ran the documented `reindex`, which adopted the forged record. Verified with a proof of concept.

**Fix.** Added `storage/policy.py`:

- **Per-computer pin.** Each computer pins the policy it has accepted for each vault (trust on first use).
- **Signed statement.** `vault.json.sig` is a statement signed by the vault signer that binds the exact bytes of `vault.json` to an increasing revision.
- **Weakening requires proof.** A weakening change is accepted only with a valid, newer statement from an already trusted key, or with explicit user approval.
- **Safer reindex.** `reindex` applies the same verification as normal reads and refuses records whose UUID does not match the file name.

The `vault.json` format is unchanged, so earlier releases still open the vault.

### SR-030-02 (Medium) — recipients could be added to `vault.json`

**Problem.** Adding a fingerprint to `recipients` made every later save readable by that key. `encrypt()` uses `--trust-model always`, so any key in the user's keyring was accepted. Verified with a proof of concept.

**Fix.** Covered by SR-030-01: a new recipient is a weakening change. `import_public_key` now returns only the keys GnuPG reports as imported (`IMPORT_OK`), so the standalone-export dialog no longer pre-selects an unrelated key.

### SR-030-03 (Medium) — unsigned inbox items could carry executable content and cross-entry references

**Problem.** An unsigned deposit could contain:

- `ProxyCommand`/`LocalCommand` SSH options;
- command actions;
- X11 forwarding;
- non-web URLs;
- `{REF:P@I:<uuid>}` together with an RDP action to an attacker host. On Linux, FreeRDP would send the resolved password of another entry to that host.

Before import the GUI showed only title, username, status and signer.

**Fix.**

- GUI and TUI show the full item, including actions, options, references and a risk list.
- Unsigned items are imported disarmed: those parts are removed and kept as text in Notes. Signed items from trusted signers are unchanged.
- Inbox text is rendered as plain text. Qt `PlainText` is used, and Rich markup is escaped in the TUI, for entry titles, notes and folder names too.

### SR-030-04 (Medium) — URL scheme and launcher arguments were not validated

**Problem.**

- `webbrowser.open()` received any string. On Windows it uses `os.startfile`, so local paths or UNC paths could be executed.
- SSH hosts or usernames starting with `-` were passed before the destination, with no `--` separator.

**Fix.**

- URL actions open only allow-listed schemes (`[launchers.url] allowed_schemes`, default `http`/`https`). Local and UNC paths are refused, and bare hosts become `https://`.
- SSH and RDP refuse hosts or usernames that start with `-` or contain whitespace or control characters. The editor validates hosts too.
- `ssh` receives `--` before the destination.

### SR-030-05 (Medium) — normal lock and auto-lock did not require the passphrase

**Problem.** `Vault.lock(False)` only cleared Keys NG's caches, and unlocking reused `gpg-agent`'s cached passphrase, so a walk-up attacker could press `Ctrl+P`. The TUI saved `auto_lock_timeout` but never applied it.

**Fix.**

- A normal lock now sends `CLEAR_PASSPHRASE --mode=normal <keygrip>` to `gpg-agent` for the vault's recipient and signer keys only. This is setting `lock_clears_passphrase_cache`, on by default.
- The TUI implements auto-lock: it closes editors and dialogs, then locks every open vault.
- Failures to clear the cache are shown in the status bar.

### SR-030-06 (Low) — Windows clipboard history and cloud sync

**Problem.** Copied secrets entered `Win+V` history and could be uploaded to the cloud clipboard.

**Fix.**

- Qt copies add `ExcludeClipboardContentFromMonitorProcessing`, `CanIncludeInClipboardHistory=0` and `CanUploadToCloudClipboard=0`. The PowerShell helper builds an equivalent `DataObject` and the helper can retry through protected Qt clipboard formats.
- Locking clears the clipboard only if it still holds a Keys NG secret.

### SR-030-07 (Low) — DOCTYPE filter bypass in KeePassXC XML import

**Problem.** Only the first 8 KiB were searched for `<!DOCTYPE`, so padding or UTF-16 bypassed the check. A proof of concept expanded an internal entity.

**Fix.** The XML is pre-scanned with expat. Handlers reject DOCTYPE, entity, unparsed-entity and notation declarations anywhere, in any encoding.

### SR-030-08 (Low) — GnuPG status parsing

**Problem.**

- `--status-fd 2` mixed status lines with diagnostics.
- The last `VALIDSIG` won.
- Signed-but-unencrypted data was accepted by `decrypt()`.
- `REVKEYSIG` was not considered.

GnuPG 2.4 escaped the injection attempts tested, so this is defense in depth.

**Fix.**

- On POSIX, status lines arrive on a dedicated pipe (`--forward-fd` under Flatpak).
- Exactly one signing identity must produce `VALIDSIG`; `BADSIG`, `ERRSIG` and `REVKEYSIG` invalidate the result.
- `decrypt()` requires `DECRYPTION_OKAY`, and the new `verify_signed_message()` requires its absence.
- Key capabilities are read from the usable (upper-case) flags.

### SR-030-09 (Low) — public-key import pre-selected the wrong key

**Problem.** The standalone-export dialog listed every key in the keyring as "imported" and pre-selected the first one.

**Fix.** Covered by SR-030-02 (`IMPORT_OK`).

### SR-030-10 (Low) — non-atomic or briefly readable writes

**Problem.**

- Plaintext XML exports were written with umask permissions and only then `chmod 0600`.
- `trusted_signers` rewrote `vault.json` non-atomically.

**Fix.**

- Exports are opened `0600` (and re-chmodded if the file existed) before the first byte.
- `vault.json` is written with the atomic helper.

### Informational

- **Flatpak.** `--talk-name=org.freedesktop.Flatpak` and `--filesystem=home` mean the sandbox is not a security boundary. This is now stated in the threat model and packaging guide.
- **Supply chain.**
  - Actions are pinned to commit SHAs and checkout does not persist credentials.
  - One tag-driven release workflow replaces nine per-version copies and publishes SLSA build-provenance attestations.
  - A CI workflow runs the full suite on every push and pull request.
  - Generated `*.egg-info` was removed from version control.
- **Rollback.** A coordinated rollback of the whole vault remains undetected (see below).

### Other defects found while fixing

- 0.2.3 called `VaultPane.reset_auto_lock_timer()` after saving preferences, but the method existed only on `main`. The two commits from `main` (`c2a56d9`, `e3ff714`) were merged.
- 186 of the 453 interface strings of 0.2.3 had no Italian translation (Inbox, generator, KeePassXC import, trusted signers, most TUI screens); they are now translated, together with the 52 new strings of 0.3.0.

## M1.18 internal review (historical)

- **SR-117-01:** `get_entry()` now binds each record to the signed catalog (payload UUID, catalog presence, ciphertext SHA-256, revision).
- **SR-117-02:** vault directories are created `0700` regardless of umask.
- **SR-117-03:** `require_signature` requires a signer and at least one trusted signer.
- **SR-117-04:** the GnuPG backend accepts only 40- or 64-hex full fingerprints.

## Secret lifetime in memory

Decryption necessarily creates plaintext in process memory. Secret-bearing objects:

- `DecryptionResult.plaintext` (bytes);
- `Entry.password` and `TotpConfig.secret` (str);
- resolved references;
- generated passwords and TOTP codes;
- Qt/Textual widget text, including a password shown with *Show* and editor fields;
- clipboard MIME data;
- the stdin pipe of the clipboard helper.

What Keys NG does:

- no decrypted record is written to disk;
- the catalog never contains passwords or TOTP seeds;
- catalog and folder caches are dropped on lock, and entries are not cached by the core;
- editors are closed and revealed passwords hidden on lock;
- secrets never appear in process arguments or the environment;
- passphrases stay in GnuPG.

What Python cannot do: immutable `str`/`bytes` cannot be wiped in place. JSON decoding and widgets create copies whose lifetime is controlled by CPython and Qt. No `secure_zero()` guarantee is claimed; a same-user memory reader is outside the confidentiality guarantee.

Possible future work:

- fewer `bytes`↔`str` conversions;
- a narrowly scoped mutable secret buffer where it measurably reduces copies;
- empirical memory experiments per operating system, kept separate from formal guarantees.

## Accepted risks

| Risk | Why it remains | Mitigation |
| --- | --- | --- |
| Coordinated rollback of the entire vault | Signatures prove authenticity, not freshness | Needs a trusted monotonic counter outside the vault; offline recovery must keep working |
| Trust on first use of the policy | A computer cannot know the policy before seeing it | First open of a vault from a trusted copy; `keys-ng policy show` |
| Same-user compromise | Shared memory, clipboard, agent | Lock, auto-lock, hard lock; out of scope |
| Clipboard managers on Linux/macOS | No standard privacy hint for native helpers | Short timeouts; disable history |
| Trusted executable actions | `ProxyCommand`, command actions are features | Only trusted signers can write them; unsigned items are disarmed |
| Flatpak host access | Needed for host GnuPG/SSH/RDP | Documented; prefer the wheel where a real sandbox is required |

## 0.3.1

Each computer now remembers the highest verified policy revision, including after a restriction or a new signature over identical policy bytes. A missed intermediate revision cannot restore an older permission after the computer has seen its removal. Explicit policy signing reports missing keys and signing errors.

Unsigned Inbox imports move references in every username into Notes. Terminal locking clears entry and folder titles from the tree. Windows clipboard helpers require a copy method that sets the history and cloud exclusion formats.
