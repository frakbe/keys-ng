# Packaging and distribution

Keys NG is distributed as a Python wheel (all platforms) and as native packages built from the recipes in `packaging/` and `[tool.briefcase]` in `pyproject.toml`. Release builds of the wheel are produced by `.github/workflows/release.yml`; native packages by `.github/workflows/distribution.yml` (manual trigger).

| Format | Platform | Contents | Status |
| --- | --- | --- | --- |
| Wheel (`pip install 'keys-ng[gui,tui,qr]'`) | all | GUI, TUI, CLI | Release artifact with provenance attestation |
| Flatpak | Linux | GUI (default), TUI, CLI | Recipe and bundle workflow |
| MSI (Briefcase) | Windows | GUI, CLI, TUI | Recipe; needs signing certificate |
| DMG (Briefcase) | macOS | GUI, CLI, TUI | Recipe; needs signing and notarization |

> **Flatpak and security.** The Flatpak runs GnuPG, SSH and RDP on the host through `flatpak-spawn --host` (`--talk-name=org.freedesktop.Flatpak`) and has `--filesystem=home`. This keeps your existing keyring and agent, but it also means the sandbox does not limit what Keys NG can do. Treat it as a packaging format, not as isolation.

## Contents

1. [Linux: Flatpak](#linux-flatpak)
2. [Windows: MSI](#windows-msi)
3. [macOS: DMG](#macos-dmg)

## Linux: Flatpak

This guide documents the supported workflow for building the Keys NG Flatpak. The manifest and helper script are in packaging/flatpak/.

### 1. Package design

The Flatpak uses KDE Platform 6.11 and io.qt.PySide.BaseApp. The package contains the GUI, TUI and CLI. The GUI is the default command; the TUI and CLI are started explicitly with the `--command` option.

Keys NG deliberately delegates GnuPG, SSH and RDP operations to the host through flatpak-spawn --host. The host must provide GnuPG/gpg-agent, pinentry, the configured SSH terminal/client and the configured RDP client.

### 2. Prerequisites

On Debian or Ubuntu:

    sudo apt install flatpak flatpak-builder git python3 python3-venv

On Fedora:

    sudo dnf install flatpak flatpak-builder git python3

Add Flathub and install the KDE runtime and SDK:

    flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    flatpak install flathub org.kde.Sdk//6.11 org.kde.Platform//6.11

Verify that flatpak, flatpak-builder, Python 3 and git are available. Package names can differ between distributions.

### 3. Generate Python dependency sources

The manifest expects packaging/flatpak/python3-flatpak-requirements.json. Generate it from requirements.txt before the first build.

The `flatpak-pip-generator` tool requires the Python package `requirements-parser`. Two alternative modes are supported.

#### Mode A: install into the user Python environment

Use this mode if the distribution allows packages to be installed into the user site:

    git clone https://github.com/flatpak/flatpak-builder-tools .flatpak-builder-tools
    python3 -m pip install --user --upgrade pip requirements-parser
    FLATPAK_PYTHON=python3 sh packaging/flatpak/generate-python-sources.sh

If the distribution-managed Python blocks this installation, use the virtual environment mode below. Do not run `deactivate` in this mode.

#### Mode B: isolated virtual environment (recommended)

    git clone https://github.com/flatpak/flatpak-builder-tools .flatpak-builder-tools
    python3 -m venv .flatpak-tools-venv
    . .flatpak-tools-venv/bin/activate
    python -m pip install --upgrade pip requirements-parser
    FLATPAK_PYTHON=.flatpak-tools-venv/bin/python sh packaging/flatpak/generate-python-sources.sh
    deactivate

`requirements-parser` is only needed by the build tool and is not included in the runtime sandbox. The generated JSON contains the offline dependency sources.

The explicit `pybind11`, `scikit-build-core` and `nanobind` entries in packaging/flatpak/requirements.txt are intentional: Pillow and zxing-cpp are built from source in the Flatpak sandbox and require these build dependencies.

### 4. Build and install locally

Run from the repository root:

    flatpak-builder --user --install --force-clean build-flatpak packaging/flatpak/org.keysng.KeysNG.yml

Launch the GUI, which is the default command:

    flatpak run org.keysng.KeysNG

Launch the three interfaces explicitly:

    flatpak run --command=keys-ng-gui org.keysng.KeysNG
    flatpak run --command=keys-ng-tui org.keysng.KeysNG
    flatpak run --command=keys-ng org.keysng.KeysNG --help

The TUI and CLI must be started from a terminal. CLI arguments are added after the application ID, for example:

    flatpak run --command=keys-ng org.keysng.KeysNG vault-list

### 5. Create a redistributable bundle

First generate a local OSTree repository:

    rm -rf repo-flatpak build-flatpak
    flatpak-builder --repo=repo-flatpak --force-clean build-flatpak packaging/flatpak/org.keysng.KeysNG.yml

Then create the single `.flatpak` file:

    flatpak build-bundle repo-flatpak Keys-NG-0.2.3.flatpak org.keysng.KeysNG --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo

The file can be installed on another system with:

    flatpak install --user Keys-NG-0.2.3.flatpak

The `--runtime-repo` option tells Flatpak where to obtain the KDE runtime and BaseApp, which are not fully embedded in the bundle.

To publish a checksum as well:

    sha256sum Keys-NG-0.2.3.flatpak > SHA256SUMS

For Flathub or another public repository, publishing an updateable OSTree repository is preferable to distributing only a local bundle.

### 6. Validation checklist

At minimum, test:

- opening and unlocking a vault under the selected home directory;
- GnuPG key listing and encryption/decryption through the host;
- SSH and RDP launchers, when configured;
- KeePassXC KDBX and XML import;
- clipboard and TOTP behavior;
- launching GUI, TUI and CLI;
- the application menu entry and the GUI version shown under Help.

Useful commands:

    flatpak info org.keysng.KeysNG
    flatpak run org.keysng.KeysNG

### 7. Permissions and security

The manifest currently requests home filesystem access, Wayland and fallback X11 sockets, DRI access, and D-Bus access to org.freedesktop.Flatpak.

These permissions are intentional but broad. The package is not fully isolated from the user's vault or host credential tools: it reuses the host GnuPG keyring/agent and launches host SSH/RDP helpers. Review these permissions before distributing the Flatpak.

### 8. Updating the package

When Python dependencies change, update packaging/flatpak/requirements.txt and regenerate the JSON source module. Build and test again, then update the application version and org.keysng.KeysNG.metainfo.xml for a release.

The Python wheel remains the recommended distribution format for CLI/TUI and for environments where host delegation is not wanted.

### Version displayed by Flatpak

`flatpak list` uses the AppStream release metadata installed by the manifest:
`packaging/flatpak/org.keysng.KeysNG.metainfo.xml`. Its first `<release>` must
match `keys_ng.__version__`; a regression test checks this consistency.
If the app reports 0.2.2 but Flatpak reports 0.1.26, update sources from `main`,
rebuild with `--force-clean`, recreate the bundle and reinstall it. The original
`v0.2.2` tag predates this metadata correction.
For a system installation use
`flatpak install --system --reinstall ./Keys-NG-0.2.3.flatpak`.
Use `--user` only when replacing a per-user installation.
This correction does not change application code or the vault format.

## Windows: MSI

This document records the Windows build procedure validated during the M1.18.1/M1.19 packaging work. It is intended for maintainers and release reviewers. The build host is Windows; the resulting MSI must then be tested on a clean Windows account or VM.

### 1. Build environment versus runtime environment

| Component | Build host | End-user runtime | Purpose |
|---|---:|---:|---|
| Python 3.11+ | required | bundled by Briefcase | build tooling/application runtime |
| Git for Windows | required for the verified build workflow | no | Briefcase/template/source operations used by the build |
| Briefcase | required | no | create/build/package |
| WiX/toolchain downloaded/used by Briefcase | required during packaging | no | MSI generation |
| Gpg4win / GnuPG | strongly recommended for smoke tests | required | OpenPGP, gpg-agent, pinentry |
| PySide6/Textual/application dependencies | resolved by Briefcase | bundled | GUI/TUI runtime |

Git is **not a runtime dependency of Keys NG**. However, the Windows Briefcase build used for this project failed when Git was absent. Install **Git for Windows** from `https://git-scm.com` before running Briefcase.

### 2. Prerequisites

Install a supported 64-bit Python and Git for Windows. For runtime tests also install Gpg4win and create or import at least one test key pair.

Open PowerShell and verify:

```powershell
py --version
git --version
Get-Command git
```

For GnuPG runtime tests:

```powershell
gpg --version
gpgconf --version
```

M1.19 can automatically discover common Gpg4win/GnuPG installations even when `gpg.exe` is not on `PATH`. For an older build, the temporary diagnostic workaround was:

```powershell
$env:Path += ";C:\Program Files\GnuPG\bin"
```

That workaround should normally be unnecessary with M1.19.

### 3. Prepare an isolated build environment

From the project root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install briefcase
```

Verify:

```powershell
python --version
git --version
python -m briefcase --version
```

### 4. Packaging metadata that must remain valid

The project uses PEP 639 metadata:

```toml
[project]
license = "GPL-3.0-or-later"
license-files = ["LICENSE"]
```

The file `LICENSE` must exist in the repository root. Do not revert to the deprecated `license = { file = ... }` form.

Briefcase application names must match a source package. M1.19 provides:

```text
keys_ng      -> src/keys_ng       -> GUI
keys_ng_cli  -> src/keys_ng_cli   -> CLI wrapper
keys_ng_tui  -> src/keys_ng_tui   -> TUI wrapper
```

The GUI launcher is `src/keys_ng/__main__.py`; the console wrappers delegate to `keys_ng.cli.main` and `keys_ng.tui.main`.

### 5. Build the GUI MSI

Create the native Windows project:

```powershell
python -m briefcase create windows -a keys_ng
```

Build it:

```powershell
python -m briefcase build windows -a keys_ng
```

Run it **before packaging**:

```powershell
python -m briefcase run windows -a keys_ng
```

Then create the MSI:

```powershell
python -m briefcase package windows -a keys_ng -p msi
```

The MSI is written under `dist\`.

### 6. Build the CLI and TUI console applications

CLI:

```powershell
python -m briefcase create windows -a keys_ng_cli
python -m briefcase build windows -a keys_ng_cli
python -m briefcase run windows -a keys_ng_cli -- version
python -m briefcase package windows -a keys_ng_cli -p msi
```

TUI:

```powershell
python -m briefcase create windows -a keys_ng_tui
python -m briefcase build windows -a keys_ng_tui
python -m briefcase run windows -a keys_ng_tui -- --version
python -m briefcase package windows -a keys_ng_tui -p msi
```

The `--` separator passes following arguments to the packaged console application rather than Briefcase.

### 7. Clean rebuild after structural configuration changes

If `pyproject.toml`, application names, `sources`, license metadata, or launchers change, do not trust a stale Briefcase scaffold. From PowerShell:

```powershell
Remove-Item -Recurse -Force build -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force windows -ErrorAction SilentlyContinue
```

Then repeat `briefcase create` and `briefcase build`.

### 8. Runtime smoke test checklist

On a Windows system with Gpg4win installed:

```text
[ ] MSI installs without administrative surprises
[ ] Start-menu entry and icon are correct
[ ] GUI starts
[ ] `keys-ng doctor` reports the resolved gpg.exe and gpgconf.exe paths
[ ] `keys-ng keys` lists the test key(s)
[ ] GnuPG pinentry appears when private-key authorization is needed
[ ] existing vault opens
[ ] New Vault wizard can create and immediately open a vault
[ ] create/edit/save entry works
[ ] Show/Hide password works
[ ] clipboard timed clearing behaves as documented
[ ] TOTP generation works
[ ] lock and hard-lock work
[ ] CLI works from a terminal
[ ] TUI starts and can create/open a vault
[ ] uninstall removes the application cleanly
```

### 9. Troubleshooting from real packaging tests

#### `sources ... does not include a package named ...`

The Briefcase app name and its source package are inconsistent. M1.19 deliberately uses `keys_ng` for the GUI because the real package is `src/keys_ng`.

#### `does not define either sources or external_package_path`

A stale subsection such as `[tool.briefcase.app.keys_ng_gui.windows]` can make Briefcase interpret `keys_ng_gui` as another application. Search the entire `pyproject.toml` for obsolete app names.

```powershell
Select-String -Path pyproject.toml -Pattern "keys_ng_gui"
```

#### `Your project does not include any license files`

Verify both PEP 639 metadata and the physical `LICENSE` file:

```powershell
Test-Path .\LICENSE
```

#### Git not found / Briefcase cannot complete project creation

Install Git for Windows from `https://git-scm.com`, open a new PowerShell session, and verify:

```powershell
git --version
Get-Command git
```

#### `Unable to execute GnuPG: [WinError 2]`

M1.19 searches `PATH`, Windows installation information and standard Gpg4win/GnuPG locations. Run:

```powershell
keys-ng doctor
```

If required, set explicit paths in Keys NG Preferences or in `config.toml`:

```toml
[gnupg]
gpg = "C:\\Program Files\\GnuPG\\bin\\gpg.exe"
gpgconf = "C:\\Program Files\\GnuPG\\bin\\gpgconf.exe"
```

#### Changes to Briefcase configuration seem ignored

Delete `build`/`windows` as described in section 7 and recreate the native project.

### 10. Release rule

A successful `package` command is not sufficient for release. The maintainer must run `create`, `build`, `run`, and `package`, then perform the runtime checklist on a Windows environment with Gpg4win. Keep the resulting MSI hashes with the release artifacts.

## macOS: DMG

This guide describes how to build, test, sign and distribute the native macOS packages for Keys NG. The build must run on macOS. A successful build is not sufficient for distribution: the resulting app or installer must be tested on a clean macOS user account or VM.

### 1. Build host and runtime

| Component | Build host | End-user runtime | Purpose |
|---|---:|---:|---|
| macOS on supported Apple hardware | required | required | Briefcase and Apple signing/notarization |
| Python 3.11+ | required | bundled by Briefcase | build tooling/application runtime |
| Xcode Command Line Tools | required | no | compiler, codesign and packaging tools |
| Git | required | no | source and Briefcase operations |
| Briefcase | required | no | create, build, run and package |
| GnuPG and pinentry | recommended for tests | required by Keys NG | OpenPGP, gpg-agent and passphrase entry |
| PySide6/Textual/application dependencies | resolved by Briefcase | bundled | application runtime |

Keys NG does not bundle or replace macOS GnuPG. The packaged application still needs a working GnuPG installation and pinentry configuration on the target Mac.

### 2. Prerequisites

Install Xcode Command Line Tools if they are not already present:

    xcode-select --install

Verify the host:

    sw_vers
    uname -m
    python3 --version
    git --version
    xcode-select -p
    xcrun --find clang
    codesign --version
    hdiutil -help | head

Install GnuPG for runtime tests. Homebrew is one possible method:

    brew install gnupg pinentry-mac
    gpg --version
    gpgconf --version

Create or import only disposable test keys. Do not use production private keys during packaging tests.

### 3. Prepare an isolated environment

From the project root:

    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install briefcase

Verify:

    python --version
    python -m briefcase --version

Use the same Python architecture as the target build. On Apple Silicon, check whether the build is arm64 or universal before producing a public artifact. Do not assume that an arm64 build runs on Intel Macs.

### 4. Packaging metadata

The native applications are configured in pyproject.toml:

    keys_ng      -> src/keys_ng       -> GUI
    keys_ng_cli  -> src/keys_ng_cli   -> CLI wrapper
    keys_ng_tui  -> src/keys_ng_tui   -> TUI wrapper

The GUI uses the macOS icon configured by Briefcase. The project must contain the corresponding .icns resource and the root LICENSE file. Keep the PEP 639 metadata and Briefcase version synchronized with keys_ng.__version__.

The runtime dependency on GnuPG is intentional. It must be documented to users and verified on the target Mac rather than silently replaced by a bundled private-key implementation.

### 5. Build and run the GUI app

Create the native macOS project:

    python -m briefcase create macOS -a keys_ng

Build it:

    python -m briefcase build macOS -a keys_ng

Run it before packaging:

    python -m briefcase run macOS -a keys_ng

Create the development DMG:

    python -m briefcase package macOS -a keys_ng -p dmg

The output is written below dist/. The DMG produced without a Developer ID identity is for local testing only.

### 6. Build the CLI and TUI applications

For a console application, macOS distribution should use a PKG rather than a DMG:

    python -m briefcase create macOS -a keys_ng_cli
    python -m briefcase build macOS -a keys_ng_cli
    python -m briefcase run macOS -a keys_ng_cli -- version
    python -m briefcase package macOS -a keys_ng_cli -p pkg

For the TUI:

    python -m briefcase create macOS -a keys_ng_tui
    python -m briefcase build macOS -a keys_ng_tui
    python -m briefcase run macOS -a keys_ng_tui -- --version
    python -m briefcase package macOS -a keys_ng_tui -p pkg

The separator -- passes following arguments to the packaged application. Validate the generated console packages on a clean account before distributing them.

A zipped app can also be produced for controlled testing:

    python -m briefcase package macOS -a keys_ng -p zip

### 7. Clean rebuilds

After changing pyproject.toml, application names, sources, dependencies, icon, license metadata or launcher configuration, remove the old Briefcase scaffold and recreate it:

    rm -rf build macOS
    python -m briefcase create macOS -a keys_ng
    python -m briefcase build macOS -a keys_ng

Do not remove a directory containing a release artifact before copying its checksums elsewhere. Run cleanup only from the project root after verifying the paths.

### 8. Development signing and verification

For local testing, an ad-hoc signature may be sufficient. It is not a distribution signature and does not establish developer identity. Inspect available identities:

    security find-identity -v -p codesigning

Verify an app bundle:

    codesign --verify --deep --strict --verbose=2 "dist/Keys NG.app"
    spctl --assess --type execute --verbose=4 "dist/Keys NG.app"

The exact app path can differ by Briefcase version. Use find dist -maxdepth 3 -name '*.app' to locate it.

For public distribution, use a Developer ID Application identity issued for the Apple Developer account. If producing a signed PKG, use a matching Developer ID Installer identity. Keep signing identities in the macOS keychain or CI secret store; never commit certificates, private keys or notarization credentials.

### 9. Signing, notarization and stapling

The normal release flow should use Briefcase signing/notarization options supported by the installed Briefcase version. Check the command help first:

    python -m briefcase package macOS --help

For a signed GUI DMG, provide the Developer ID Application identity as required by the installed Briefcase release and allow notarization. For a PKG, provide the installer identity as well. Development-only builds can explicitly disable notarization, but such artifacts must not be presented as production releases.

After notarization, verify the app and staple the ticket if the packaging flow has not already done so:

    xcrun stapler validate "dist/Keys NG.app"
    spctl --assess --type execute --verbose=4 "dist/Keys NG.app"

For an existing notarization submission, use the submission identifier printed by Briefcase with the supported resume option rather than starting an unrelated second submission. Record the submission ID and final status in the release evidence.

Before release, verify that the artifact contains no development path, test key, private credential or debug-only configuration.

### 10. Runtime smoke-test checklist

    [ ] DMG opens on the build Mac
    [ ] app can be copied to Applications
    [ ] app starts from Finder and from the terminal
    [ ] app identity and icon are correct
    [ ] keys-ng doctor resolves gpg and gpgconf
    [ ] keys-ng keys lists disposable test keys
    [ ] pinentry appears when private-key authorization is needed
    [ ] an existing test vault opens
    [ ] New Vault creates and opens a vault
    [ ] entry create/edit/save works
    [ ] clipboard timeout works
    [ ] TOTP generation works
    [ ] normal lock and global hard-lock work
    [ ] GUI recent-vault list opens a test vault
    [ ] CLI package starts from a terminal
    [ ] TUI package starts and can open a vault
    [ ] package works on a clean macOS account or VM
    [ ] signed artifact passes codesign verification
    [ ] notarized artifact passes spctl assessment
    [ ] DMG or PKG hash is recorded

### 11. Troubleshooting

#### Briefcase cannot create the macOS project

Check Python, Git, Xcode Command Line Tools and the Briefcase version. Delete the stale build/macOS scaffold and recreate it after structural changes.

#### The app starts but cannot open a vault

Install GnuPG and pinentry on the target system. Run keys-ng doctor and configure explicit gpg and gpgconf paths in Preferences or config.toml if automatic discovery fails.

#### codesign or notarization fails

Confirm that the Developer ID certificate is present in the login keychain, that the signing identity matches the Apple Developer Team, and that the bundle identifier is stable. Inspect the complete Briefcase output and do not distribute an artifact produced with a failed or skipped signature.

#### spctl rejects the app

Check the signature, entitlements, quarantine state and notarization result. Re-run codesign verification, query the notarization status with the Apple tooling available on the host, and package again after correcting the first reported error.

#### The icon is missing

Confirm that the configured .icns resource exists and that the Briefcase scaffold was recreated after an icon or metadata change.

#### A dependency is missing in the packaged app

Inspect the Briefcase build output and application requirements in pyproject.toml. Recreate the scaffold after changing requirements, then run the app before packaging.

### 12. Release evidence

A macOS release must retain:

- exact Git commit and release tag;
- Briefcase and Python versions;
- macOS version and architecture;
- DMG, PKG or ZIP SHA256 checksums;
- codesign verification output;
- notarization submission/status and stapler verification;
- smoke-test results on the build host and a clean target host.

A successful package command alone is not a release validation.
