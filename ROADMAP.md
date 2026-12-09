# Roadmap

*[Italiano](ROADMAP.it.md)* · What has shipped is in the [changelog](CHANGELOG.md).

## Where Keys NG is (0.3.0)

Usable alpha with the full feature set:

- per-entry OpenPGP records, encrypted catalog and folders, signed vault policy;
- GUI, TUI and CLI with feature parity;
- Inbox, references, TOTP, launchers;
- KeePassXC import/export;
- English and Italian.

The December 2026 review findings are fixed. The remaining work is mainly validation and assurance rather than features.

## Next: towards a beta

- [ ] Independent external code review and security audit ([package](docs/en/security/external-review.md)).
- [ ] Clean-machine validation of the Flatpak, Windows MSI and macOS DMG; signed Windows installer; signed and notarized macOS app.
- [ ] CI on Windows and macOS runners in addition to Linux.
- [ ] Smartcard / YubiKey test matrix (including how lock interacts with `scdaemon`).
- [ ] Split `gui/main.py` and `tui/main.py` into modules; replace remaining source-text tests with behavioural tests.
- [ ] Fuzzing of JSON, catalog, URI, XML and legacy parsers.
- [ ] Ruff, Bandit, pip-audit and Semgrep in CI.

## Later

- [ ] Rollback protection for whole-vault snapshots (trusted monotonic state outside the vault, without breaking offline recovery).
- [ ] Conflict detection and reconciliation for multi-writer synchronized vaults.
- [ ] Optional native GPGME backend once packaging is validated on all platforms.
- [ ] Clipboard privacy hints for native Linux/macOS helpers where the platform supports them.
- [ ] Localization QA (pseudo-locale, layout checks), more languages.
- [ ] Reproducible release procedure.

## Not planned

- Generating OpenPGP keys inside Keys NG (use GnuPG or Kleopatra).
- Browser auto-fill or auto-type.
