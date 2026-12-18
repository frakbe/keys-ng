# Developer guide

This guide explains how Keys NG is built, which rules keep it secure, and how to change it safely. The function-by-function reference is the generated [code-review manual](../reference/code-review-manual.md); the on-disk format is in [../security/vault-format.md](../security/vault-format.md).

## Contents

1. [Mental model](#1-mental-model)
2. [Repository map](#2-repository-map)
3. [Core: models, vault, policy](#3-core-models-vault-policy)
4. [Crypto backend](#4-crypto-backend)
5. [Services](#5-services)
6. [Front ends](#6-front-ends)
7. [Import, export, inbox](#7-import-export-inbox)
8. [Security invariants](#8-security-invariants)
9. [Testing](#9-testing)
10. [Internationalization and documentation](#10-internationalization-and-documentation)
11. [Releasing](#11-releasing)
12. [Recipes](#12-recipes)

## 1. Mental model

> A vault is a directory of independent OpenPGP objects. Python never holds a private key or passphrase: it builds JSON, asks GnuPG to encrypt/sign or decrypt/verify through pipes, and refuses anything whose signature, binding or policy does not check out.

Three front ends (CLI, Textual TUI, PySide6 GUI) share one core. Front ends render and collect input; validation and persistence live in `services/` and `storage/`, so GUI and TUI cannot drift apart.

## 2. Repository map

```text
src/keys_ng/
  models.py               Entry, Action, TotpConfig, Folder(Store), Catalog(Item) + validation
  errors.py               KeysNGError hierarchy
  storage/
    vault.py              Vault: open, lock, CRUD, folders, catalog, references, reindex, health
    policy.py             vault.json authentication: local pins + vault.json.sig (0.3.0)
    config.py             VaultConfig (vault.json), frozen key set
    settings.py           AppSettings (config.toml)
    atomic.py             atomic_write_bytes / atomic_write_ciphertext / write_private_file
    inbox.py              inspect, classify, disarm and import inbox deposits
  crypto/
    backend.py            CryptoBackend interface, DecryptionResult, KeyInfo
    gpg_process.py        GnuPG via argv + pipes, dedicated status channel
    discovery.py          gpg/gpgconf/gpg-connect-agent discovery (PATH, Flatpak host, Gpg4win)
    factory.py            backend selection (GPGME adapter gated off)
  services/               actions (launchers), clipboard(+helper), entry_editor, passwords, totp,
                          qr, references, reference_info, ssh_options, standalone_export,
                          trusted_signers, vault_init, vault_sessions, policy_text, doctor, diagnostics
  migration/              keepassxc (import), keepassxc_export, legacy_parser, migrator
  platform/               host (Flatpak host spawn), paths, app_identity, desktop_integration
  cli/main.py  tui/main.py  gui/main.py (+ reference_widget.py, tag_selector.py)
  i18n/                   gettext manager and compiled catalogs
  help/{en,it}/           help bundled in the app (generated, see §10)
tests/                    pytest suite (unit, attacker-model, real GnuPG, headless TUI)
tools/                    smoke tests, static check, manual generator, help sync, translations
docs/{en,it}/             documentation; docs/release-notes/ per version
packaging/                Flatpak manifest, Windows/macOS build scripts
```

## 3. Core: models, vault, policy

**Models** (`models.py`) are dataclasses with `validate()`. `Entry.from_bytes()` validates on load. A schema other than `1` is rejected. `Action.validate()` forbids `shell=True`, unknown types and SSH options that override dedicated fields. Launch-time checks (URL scheme, option-like hosts) live in `services/actions.py`, so old records with odd values still load.

**Opening a vault** (`Vault.__init__`):

1. `VaultConfig.read_raw()` / `from_bytes()` parse `vault.json` (unknown keys are rejected).
2. `check_vault_policy()` compares it with the local pin and `vault.json.sig`. It raises `VaultPolicyChanged` for an unauthenticated weakening unless `accept_policy_change=True`.
3. Stale atomic-write temporaries are removed.

**Reading**: `get_entry()` reads the file, `_decrypt()` (GnuPG + `_verify()` against `require_signature`/`trusted_signers`), `Entry.from_bytes()`, then `_verify_record_binding()` (payload UUID = filename, present in catalog, ciphertext SHA-256 and revision match).

**Writing**: `save_entry()` validates, encrypts and signs, writes the record atomically, then rewrites the catalog. Multi-file updates are not one transaction; `catalog_health()` and `reindex()` exist for recovery. `reindex()` uses the same `_decrypt()` and refuses UUID/filename mismatches.

**Locking**: `lock()` drops the catalog/folder caches. If `forget_passphrases_on_lock` is set, it also calls `crypto.forget_cached_passphrases(recipients + signer)`, and failures go to `last_lock_warning`. `lock(hard=True)` calls `crypto.hard_lock()` (stops gpg-agent). `unlock()` reloads catalog and folders.

**Policy** (`storage/policy.py`):

- `PolicyPinStore` is a 0600 JSON file under `state_dir()`; `KEYS_NG_STATE_DIR` overrides the location.
- `weakening_changes()` defines what counts as weakening.
- `read_policy_statement()` / `sign_current_policy()` handle the signed statement.
- `save_vault_config()` is the only way to write `vault.json`: atomic write, signed statement, re-pin. Use `Vault.save_config()`.

## 4. Crypto backend

`CryptoBackend` defines:

- `encrypt`, `decrypt`, `diagnose`;
- optional `list_keys`, `resolve_fingerprint`, `import_public_key`;
- `sign_message` / `verify_signed_message` (signed, not encrypted);
- `forget_cached_passphrases`, `hard_lock`.

Optional methods are looked up with `getattr`, so simple test doubles keep working.

`GPGProcessBackend`:

- Always passes argv lists with `shell=False`, data on stdin, `--batch --no-tty`, and full fingerprints only.
- Reads status lines from a dedicated pipe (`--status-fd N` with `pass_fds`; `flatpak-spawn --forward-fd=N` under Flatpak). On Windows they are read from stderr.
- `parse_signature_status()` requires exactly one signing identity, rejects `BADSIG`/`ERRSIG`/`REVKEYSIG`, and reports `DECRYPTION_OKAY`.
- `decrypt()` requires encryption; `verify_signed_message()` requires its absence.
- `forget_cached_passphrases()` finds keygrips with `--with-keygrip --list-secret-keys` and sends `CLEAR_PASSPHRASE --mode=normal` to `gpg-connect-agent`.
- `encrypt()` uses `--trust-model always` because recipients come from the authenticated policy, never from user input at encryption time.

## 5. Services

- `actions.py`: `launch_action()` and the per-platform SSH/RDP launchers. `safe_url()` enforces `[launchers.url] allowed_schemes` and refuses local/UNC paths; `_check_argument()` refuses option-like hosts and usernames; SSH gets `--` before the destination; the Linux RDP password goes to FreeRDP's stdin.
- `clipboard.py` / `clipboard_helper.py`:
  - The Qt path tags the clipboard with an ownership token, the KDE hint and the Windows privacy formats; `clear_owned_qt_clipboard()` clears only Keys NG content.
  - The CLI/TUI path starts a detached helper that writes through native tools (`wl-copy`, `xclip`, `xsel`, `pbcopy`, PowerShell `DataObject`), verifies by reading back, and clears after the timeout only if the value is unchanged.
- `entry_editor.py`: `EntryDraft` ↔ `Entry`, shared by GUI and TUI; validates hosts and ports.
- `references.py` / `reference_info.py`: parse `{REF:…}`; describe reference chains without returning secrets.
- `policy_text.py`: localized descriptions of policy changes and Inbox review text.
- `vault_init.py`: shared vault creation with a crypto self-test; `vault_sessions.py`: multiple open vaults in the TUI.

## 6. Front ends

- **CLI** (`cli/main.py`): `build_parser()` + `run()`. Stateless: each command opens the vault. `keys-ng policy show|accept|sign` handles policy changes.
- **TUI** (`tui/main.py`): everything is defined inside `main()` because Textual is optional. `open_vault_in_terminal()` asks for policy confirmation before the app starts; `_finish_open_vault()` uses a `ConfirmScreen` inside it. `KeysApp.on_event` records input activity and `_check_auto_lock()` runs every 5 s. Dynamic text goes through `escape_markup()` or `Static(..., markup=False)`.
- **GUI** (`gui/main.py`): classes are defined inside `main()` so PySide6 stays optional. `Window.open_vault()` handles `VaultPolicyChanged` with `confirm_policy_change()`. `VaultPane` holds one vault, its auto-lock timer and the detail pane, including the *Show* password button (`toggle_password_visibility`, `_mask_password`, `_reveal_timer`). Labels that show vault data use `Qt.TextFormat.PlainText`.

Splitting `gui/main.py` (≈2,400 lines) and `tui/main.py` (≈1,800) into modules is the main pending maintainability task.

## 7. Import, export, inbox

- **KeePassXC import:**
  - `_reject_dtd()` pre-scans the XML with expat, then ElementTree parses it.
  - Import has two passes: first collect the tree and the UUIDs, then assign target UUIDs, rewrite references and validate them.
  - Command-like URLs and fields go to Notes.
  - KDBX is read through `keepassxc-cli export --format xml` on a pipe.
- **Exports:** `write_export()` uses `write_private_file()`, which creates the file 0600 before the first byte.
- **Inbox:**
  - `inspect_inbox_item()` decrypts and classifies each item and fills `risks` with `untrusted_content()`.
  - `import_inbox_item()` refuses invalid or unauthorized signatures, calls `neutralize_untrusted_content()` for approved unsigned items, saves through `Vault.save_entry()` and only then deletes the source.

## 8. Security invariants

Every change must keep these. Reviewers should reject a pull request that breaks one.

1. No `shell=True`, `eval`/`exec`/`compile`, `os.system`, `os.popen` (`tools/security_static_check.py`).
2. No secret in argv, environment variables, logs, tooltips or exception messages.
3. No plaintext secret on disk except explicit, user-confirmed exports created 0600.
4. Every vault file write goes through `storage/atomic.py`; `vault.json` only through `save_vault_config()`.
5. Everything decrypted from the vault passes `_verify()`. Nothing may lower verification, including `reindex`, import paths and recovery tools.
6. New per-vault security metadata never goes into `vault.json` (older releases would reject it).
7. Data from outside the vault's trust (unsigned inbox, imports, QR, clipboard) is validated, and any executable or cross-reference parts are disarmed or shown to the user first.
8. External programs get argv lists; values that could be parsed as options are refused or follow `--`.
9. Untrusted text is rendered as plain text (Qt `PlainText`, Rich markup escaped).
10. GUI and TUI behaviour comes from shared services, not duplicated logic.

## 9. Testing

```bash
pip install -e '.[gui,tui]' pytest
QT_QPA_PLATFORM=offscreen python -m pytest -q
python tools/security_static_check.py
QT_QPA_PLATFORM=offscreen python tools/smoke_gui.py
python tools/smoke_gpg.py
```

- `tests/conftest.py` isolates `KEYS_NG_STATE_DIR` for every test.
- **Attacker-model tests:** `test_vault_policy_authentication.py`, `test_untrusted_input_hardening.py`.
- **Real GnuPG:** `test_gpg_backend_real.py` generates disposable keys and is skipped when `gpg` is missing.
- **Headless TUI:** `test_tui_pilot_security.py` drives the real app with Textual's pilot.
- **GUI:** `tools/smoke_gui.py` drives the real window offscreen.
- Older milestone tests (`test_m1*.py`) partly assert on source text. Prefer behavioural tests for new work.
- CI (`.github/workflows/ci.yml`) runs all of the above on Python 3.11–3.13 for every push and pull request.

## 10. Internationalization and documentation

English is the source language. After changing user-visible strings:

```bash
pybabel extract -F babel.cfg -o locales/keys-ng.pot src
pybabel update -i locales/keys-ng.pot -d locales -D keys-ng --no-fuzzy-matching
# translate empty msgstr entries (see tools/it_translations_0_3.py for a scripted example)
pybabel compile -d locales -D keys-ng
cp locales/it/LC_MESSAGES/keys-ng.{po,mo} src/keys_ng/i18n/locales/it/LC_MESSAGES/
cp locales/keys-ng.pot src/keys_ng/i18n/locales/
```

Documentation exists in English and Italian with the same structure (`docs/en`, `docs/it`). Keep both in step in the same pull request. The in-app help (`src/keys_ng/help/{en,it}/README.md`, `SECURITY.md`) is generated from `docs/<lang>/user-guide.md` and the root `SECURITY*.md` by `python tools/sync_help.py`; a test fails if they drift. The code-review manuals are generated by `python tools/generate_code_review_manual.py`, and a test fails if a Python symbol is undocumented.

## 11. Releasing

1. Bump `__version__`, `[tool.briefcase] version` and the Flatpak metainfo.
2. Write `docs/release-notes/X.Y.Z.md` (English and Italian) and update `CHANGELOG*.md`.
3. Regenerate the manuals and the help; complete the Italian catalog.
4. Work through [../security/release-checklist.md](../security/release-checklist.md).
5. Tag `vX.Y.Z` and push the tag. `release.yml` tests, builds, smoke-tests, attests and publishes.

## 12. Recipes

**New entry field.** Add it to `Entry` (with a default so old records load), `validate()`, `EntryDraft` and `build_entry_from_draft()`, both editors, KeePassXC import/export if applicable, `vault-format.md` and tests. Put it in the catalog only if it is not secret.

**New action type.** Extend `Action.validate()`, add a launcher in `actions.py` with argv-only execution and argument checks, decide how `untrusted_content()` treats it, and add tests that try to make it run a program.

**New setting.** Add it to `AppSettings` (field, `load()`, `save()`), `config.example.toml`, both preference dialogs, `configuration.md` in both languages, and a round-trip test.

**Changing cryptography.** Keep `CryptoBackend` semantics: `decrypt()` only for encrypted data, signer reported as primary-key fingerprint, no passphrase in Python. Run `test_gpg_backend_real.py` and `smoke_gpg.py`.

A push of a matching version tag starts the release workflow. Alternatively, a push to main that updates the Python version file and has the exact commit subject `Release vX.Y.Z` publishes that commit after the same tests and creates its tag.
