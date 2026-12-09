# Manual validation

Automated tests cannot cover every desktop. This page lists the manual checks performed for GUI releases, newest first; add a section for each release.

## 0.3.0

- [ ] *Show*/*Hide* password, `Ctrl+Shift+H`, auto-hide after the configured time, hidden on lock and selection change.
- [ ] Policy-change dialog appears after editing `vault.json` by hand; *Cancel* leaves the vault closed, *Accept change* opens it.
- [ ] Lock then unlock asks for the GnuPG passphrase (pinentry).
- [ ] TUI auto-lock after the configured inactivity.
- [ ] Unsigned Inbox item: full details and risk list shown; imported entry has no command/SSH options/references.
- [ ] Windows: copied password absent from `Win+V` history.

## 0.2.01–0.2.2

### Automated release gate

The `Release 0.2.01` workflow runs on the staging branch `release/0.2.01` and
on the final `Release 0.2.01` commit on main. Both Python 3.11 and 3.12 must pass
before the main-branch publish job creates tag `v0.2.01` and uploads the wheel,
source archive and SHA-256 sums. Staging runs never create a release.

Commands used:

```sh
python -m pytest -q
python tools/security_static_check.py
python -m build
python -m venv .release-venv
.release-venv/bin/python -m pip install 'dist/keys_ng-0.2.1-py3-none-any.whl[gui,tui]'
.release-venv/bin/keys-ng --version
.release-venv/bin/keys-ng-tui version
QT_QPA_PLATFORM=offscreen .release-venv/bin/python tools/smoke_gui.py
.release-venv/bin/python tools/smoke_gpg.py
```

The GUI smoke exercises real Qt widgets against synthetic test records: folder
and vault search, selection, reference identity, clipboard expiry, source
navigation, read-only preview preserving a draft, editor clearing at lock,
editing/saving, moving, protected cross-field references, persisted layout,
independent multi-vault lock and global hard lock. It does not launch SSH/RDP.
The GnuPG smoke creates an isolated temporary keyring and validates signed,
encrypted records, reference inspection, lock/unlock and reopening. It never
uses the user's keyring. The temporary agent/keyring are removed afterwards.

Local preparation: 181 regression tests and security static check passed;
offscreen GUI smoke passed on Linux/Python 3.11 and 3.12. Real GnuPG could not run locally
because the execution environment forbids agent sockets (`Operation not
permitted`). Real OpenPGP checks are mandatory in GitHub Actions,
not inferred from the local GUI test. See the workflow run for final results.
Ruff reports existing module-wide lint findings; a clean full-project Ruff run
is not claimed. The introduced reference modules pass their targeted check.

### Manual desktop checklist still required

- [ ] Linux Wayland/X11: native clipboard ownership/expiry, pinentry and HiDPI.
- [ ] Windows and macOS: startup, text/controls at 100–200% scale, light/dark theme,
      keyboard focus, column/splitter restoration and native packaging.
- [ ] Drag entries between folders and nested folders; verify contents after reopening.
- [ ] Test the translated Italian editor with long names, paths and reference chains.
- [ ] Launch configured SSH/RDP clients and browser using test accounts.
- [ ] Verify unavailable/trust-failed sources and real agent prompts.
- [ ] Complete independent security review; this release does not replace it.

### Release 0.2.2 validation

The release workflow `.github/workflows/release-0.2.2.yml` runs all regression
tests and static security checks on Python 3.11 and 3.12, builds the distribution,
installs the wheel in a clean environment and runs CLI/TUI version checks,
offscreen Qt interaction smoke and real GnuPG smoke with a disposable keyring.
Only successful matrix runs allow publication from main. Staging runs do not
publish a release. See GitHub Actions for the authoritative matrix results.

Local preparation on Linux/Python 3.12: 187 regression tests, security static
check and offscreen GUI smoke passed. The local environment cannot start
gpg-agent; real OpenPGP validation is mandatory in the workflow before release.
GUI coverage includes multi-tag selection/new tags, persistence in the list,
soft deletion, cancellation, restore, permanent deletion, empty-trash cancellation
and confirmation, references, clipboard expiry and vault locking. Storage tests
cover old-vault migration, idempotency, Trash protection, nested contents,
reopening, catalog integrity and all three catalog privacy levels.

Manual checks still required: native clipboard/Pinentry on Linux desktops,
Windows/macOS startup and packaging, HiDPI and theme changes, and an independent
security review. Automated offscreen tests do not substitute these checks.

#### Post-release preferences fix (2026-11-23, main)

Saving Preferences called a missing `VaultPane.reset_auto_lock_timer` method after
writing settings. The shared reset method now applies timeout changes to every
open vault, stops the old timer when timeout is zero, and keeps locked vaults
stopped. Startup, activity, unlock, normal lock, hard lock and close use the same
timer policy. Cancel leaves settings and timer intervals unchanged.

The expanded GUI smoke reproduced the original AttributeError before the fix,
then passed with two vaults, including disabled/enabled timers, a locked vault,
cancel, real timer expiry, unlock and hard lock. All 188 regression tests and
static security checks passed locally on Linux/Python 3.12. The original v0.2.2
release artifacts do not include this post-release fix; rebuild from updated main.
