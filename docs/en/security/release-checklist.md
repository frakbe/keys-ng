# Release security checklist

Complete this list for every release; record exceptions in the release notes. Items marked *external* cannot be satisfied by the maintainer alone.

## Automated (CI must be green)

- [ ] Version identical in `keys_ng/__init__.py`, `[tool.briefcase]`, Flatpak metainfo and the `vX.Y.Z` tag.
- [ ] `docs/release-notes/X.Y.Z.md` exists (English and Italian sections).
- [ ] `python -m pytest -q` passes on Python 3.11–3.13, including real-GnuPG (`test_gpg_backend_real.py`) and headless TUI/GUI tests.
- [ ] `python tools/security_static_check.py` passes (no `shell=True`, `eval`/`exec`/`compile`, `os.system`, `os.popen`).
- [ ] `tools/smoke_gui.py` and `tools/smoke_gpg.py` pass against the built wheel.
- [ ] Code-review manuals regenerated (`python tools/generate_code_review_manual.py`); coverage test passes.
- [ ] Italian catalog complete: `pybabel extract/update`, then no empty `msgstr` (`tools/it_translations_0_3.py` shows the expected format), `.mo` compiled and copied to `src/keys_ng/i18n/locales/`.
- [ ] Bundled help regenerated (`python tools/sync_help.py`).
- [ ] Release built by `release.yml` with provenance attestation and `SHA256SUMS`.

## Security properties to re-check when the related code changes

- [ ] Vault policy: unsigned weakening of `vault.json` refused; signed newer statement accepted; replayed older statement refused (`test_vault_policy_authentication.py`).
- [ ] Records bound to the signed catalog (UUID, SHA-256, revision); `reindex` never lowers verification.
- [ ] Unsigned Inbox items disarmed; trusted items unchanged.
- [ ] URL allow-list, SSH `--` separator, option-like hosts/usernames refused.
- [ ] Normal lock clears the vault keys' passphrases; TUI auto-lock works.
- [ ] Plaintext exports created `0600`; atomic writes for all vault files and settings that matter.
- [ ] XML import rejects DOCTYPE/entities anywhere.
- [ ] Untrusted text rendered as plain text (Qt `PlainText`, Rich markup escaped).

## Manual and external

- [ ] Ruff, Bandit, pip-audit and Semgrep run and archived.
- [ ] Windows MSI and macOS DMG built and smoke-tested on clean machines (see [../development/packaging.md](../development/packaging.md)).
- [ ] Windows clipboard history exclusion verified on Windows 10/11.
- [ ] Hardware-token matrix (YubiKey/OpenPGP card).
- [ ] *External:* independent code review and security audit ([external-review.md](external-review.md)).
