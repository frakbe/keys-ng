# Keys NG

*[Italiano](README.it.md)*

Keys NG is an OpenPGP password manager for people who already use GnuPG. Every credential is stored as its own encrypted (and signed) OpenPGP file, so a vault can live in any synchronized folder and can always be recovered with plain `gpg`. It is the next-generation rewrite of the Bash password manager **Keys** by the same author.

**Keys NG GUI**
![Keys NG GUI](images/keys-ng-gui.png)

**Keys NG TUI**
![Keys NG TUI](images/keys-ng-tui.png)

> **Status — 0.3.0, usable alpha.** Not yet independently audited. Keep a tested backup and an independent recovery path, and do not use it as your only password store yet. See [SECURITY.md](SECURITY.md).

## Highlights

- **One encrypted file per entry.** An encrypted search catalog and folder tree; filenames are opaque UUIDs.
- **GnuPG does the cryptography.** Keys NG never sees your passphrase; smartcards and YubiKeys work through `gpg-agent`.
- **Signed vaults.** Records, catalog and the vault policy itself are signed. A change to who can read the vault, or whose signatures count, must be signed or explicitly approved on each computer.
- **Three interfaces on one core:**
  - PySide6 GUI with several vaults in tabs;
  - Textual TUI for terminals;
  - scriptable CLI.
- **Everyday features:**
  - folders, tags and Trash;
  - password generator and TOTP (URI, secret or QR);
  - KeePassXC-compatible UUID references between entries;
  - *Show password* without opening the editor.
- **One-key launch:** opens websites, SSH (with jump hosts, tunnels, X11) and RDP; programs are never started through a shell.
- **Inbox:** collaborators can send you encrypted entries with only your public key. Unsigned deposits are disarmed before import.
- **Import and export:**
  - import from KeePassXC (KDBX or XML) and from the original Keys;
  - export to KeePassXC XML or as standalone encrypted entries.
- **Clipboard clearing** that only removes what Keys NG copied, and keeps secrets out of Windows clipboard history.
- **English and Italian** interface and documentation.

## Quick start

GnuPG must already be installed, with a key pair (`gpg --full-generate-key` or Kleopatra).

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install 'keys-ng[gui,tui,qr]'
keys-ng doctor

keys-ng-gui                 # then Vault → New vault…
# or
keys-ng keys --secret       # full fingerprints
keys-ng init ~/vaults/personal --recipient FINGERPRINT --signer FINGERPRINT
keys-ng add ~/vaults/personal --title Example --username alice --url https://example.org
keys-ng search ~/vaults/personal example
keys-ng password ~/vaults/personal ENTRY_UUID --copy
```

From a source checkout use `pip install -e '.[gui,tui,qr]'`. Native packages (Flatpak, MSI, DMG) are described in the [packaging guide](docs/en/development/packaging.md).

## Documentation

| | |
| --- | --- |
| [User guide](docs/en/user-guide.md) | Installation, daily use, shortcuts, CLI reference, multi-computer use, import/export |
| [Configuration](docs/en/configuration.md) | Every `config.toml` setting |
| [Security model](SECURITY.md) · [Threat model](docs/en/security/threat-model.md) · [Vault format](docs/en/security/vault-format.md) | What is protected, against whom, and how the files look |
| [Security reviews](docs/en/security/security-review.md) | Findings and fixes, accepted risks |
| [Developer guide](docs/en/development/developer-guide.md) | Architecture, invariants, tests, releases |
| [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) | History and plans |

All documents are also available in Italian under [`docs/it/`](docs/it/README.md).

## License

GPL-3.0-or-later. Author: **Franco 'frakbe' Bersani**, author of the original Keys project. See [LICENSE](LICENSE) ([Italian notes](LICENSE.it.md)).
