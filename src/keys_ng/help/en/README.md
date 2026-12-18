# Keys NG User Guide

Keys NG is an OpenPGP password manager: every credential is a separate file encrypted with GnuPG, and the same vault can be used from a desktop GUI, a terminal UI (TUI) and the command line (CLI). This guide covers version 0.3.1.

> **Status:** usable alpha, not yet independently audited. Keep a tested backup and an independent recovery path; do not use Keys NG as your only password store yet.

## Contents

1. Concepts
2. Installation
3. Creating and opening a vault
4. Everyday use
5. Entries, folders, tags and Trash
6. Reusing credentials with UUID references
7. TOTP
8. Opening websites, SSH and RDP
9. Clipboard and showing passwords
10. Locking
11. Using a vault on several computers
12. Inbox: receiving entries from other people
13. Import and export
14. Maintenance and recovery
15. Keyboard shortcuts
16. CLI reference
17. Security boundaries

Settings are described in configuration.md.

## 1. Concepts

| Term | Meaning |
| --- | --- |
| Vault | A directory: `vault.json`, `vault.json.sig`, `catalog.gpg`, `folders.gpg`, `records/` and `inbox/`. It can live in a synchronized folder. |
| Record | One entry, encrypted (and normally signed) as `records/<uuid>.gpg`. Filenames reveal no titles. |
| Catalog | Encrypted search index (titles, tags, optionally usernames/hosts). Never contains passwords or TOTP seeds. |
| Recipients | OpenPGP keys that can decrypt the vault. |
| Signer / trusted signers | The key that signs what Keys NG writes, and the keys whose signatures are accepted. |
| Vault policy | Recipients, signer, trusted signers and whether signatures are required, stored in `vault.json` and authenticated by `vault.json.sig` (see §11). |

Keys NG never asks for your private-key passphrase: GnuPG, `gpg-agent` and pinentry handle it. Normal operations never write decrypted entries to disk.

## 2. Installation

Install GnuPG first (Gpg4win on Windows, GPG Suite or Homebrew on macOS, your distribution's `gnupg` package on Linux). Then:

```bash
python -m venv ~/.venvs/keys-ng
. ~/.venvs/keys-ng/bin/activate        # Windows: .venvs\keys-ng\Scripts\activate
pip install 'keys-ng[gui,tui,qr]'
keys-ng doctor                          # checks GnuPG, optional modules, clipboard, launchers
keys-ng desktop install                 # optional: application-menu launcher
```

Optional extras: `gui` (PySide6), `tui` (Textual), `qr` (TOTP QR import). Native packages are described in development/packaging.md: Flatpak (Linux), MSI (Windows) and DMG (macOS).

## 3. Creating and opening a vault

Keys NG does not create OpenPGP keys; create or import them with GnuPG or Kleopatra first.

**GUI:** *Vault → New vault…* (`Ctrl+Shift+N`). **TUI:** start `keys-ng-tui` without arguments and choose *Create new…*. Both wizards let you pick an empty directory, an encryption recipient, a signing key and the catalog privacy level, then run an encrypt/decrypt/signature self-test before writing anything.

**CLI:** full fingerprints are required.

```bash
keys-ng keys            # public keys and fingerprints
keys-ng keys --secret   # secret keys
keys-ng init ~/vaults/personal \
  --recipient ENCRYPTION_FINGERPRINT \
  --signer SIGNING_FINGERPRINT \
  --catalog-privacy standard
```

Catalog privacy controls what the encrypted catalog contains: `minimal` (titles and types), `standard` (+ tags) or `full` (+ usernames and hosts, searchable).

Open vaults with *Vault → Open vault…* (`Ctrl+Shift+O`), from *Vault → Recent*, from the start page, or by passing paths: `keys-ng-gui ~/vaults/personal ~/vaults/work`. Each vault gets its own tab (GUI) or session slot (TUI, switch with `Ctrl+J`).

## 4. Everyday use

- **Search:** `Ctrl+F`, then `Down` to move into the results. In the GUI, *In vault* searches everywhere and *In folder* only in the selected folder. Searches use the catalog kept in memory while the vault is unlocked, so they do not call GnuPG.
- **View an entry:** select it. Its record is decrypted only now. References show which entry and folder they point to.
- **Copy:** username `Ctrl+B`, password `Ctrl+C`, TOTP `Ctrl+T`, URL `Ctrl+U`, notes `Ctrl+Shift+C` (GUI) / `Ctrl+N` (TUI). The clipboard is cleared after the configured timeout.
- **Show the password** without editing: *Show* next to the password, or `Ctrl+Shift+H` (GUI). See §9.
- **Open the action:** `Ctrl+O` opens the website or starts SSH/RDP.
- **Create / edit / duplicate:** `Ctrl+N` / `Ctrl+E` / `Ctrl+D` (GUI); `N` / `E` / `D` (TUI). A duplicate gets a new UUID and the `_clone` suffix.
- **Generate a password:** *Generate…* in the entry editor (length, character classes, optional ambiguous characters; uses Python `secrets`).

## 5. Entries, folders, tags and Trash

An entry has a title, a type (Generic, Web/URL, SSH, RDP), username, password, optional TOTP, tags, notes and, for imported data, custom fields. SSH entries add host, port, X11 forwarding and advanced options; RDP entries add host, port and an optional domain.

Folders and subfolders are logical and encrypted in `folders.gpg`. Move entries and folders with drag and drop (GUI), `M` (TUI) or `keys-ng move`. Folder names cannot contain `/` or `\`.

Tags are chosen from the tags already used in the vault or typed as a comma-separated list. With `minimal` catalog privacy tags are not stored in the catalog, so the Tags column stays empty.

Every vault has a **Trash** root folder that cannot be renamed, moved or deleted.

- Deleting a normal entry moves it to Trash; it keeps its UUID, so references to it still work.
- Restore it with *Move to folder…* or by dragging it out of Trash.
- Deleting an entry that is already in Trash removes it permanently; *Empty trash* removes all of them after confirmation.
- The CLI `delete` command follows the same two steps but does not ask for confirmation.

Permanent deletion does not erase backups, file-system snapshots or synchronized copies.

## 6. Reusing credentials with UUID references

A username or password field can point to another entry of the same vault (KeePassXC-compatible syntax):

```text
{REF:U@I:8b14aa0e-4e79-4e4d-8ef8-8bf95d4594da}   username of that entry
{REF:P@I:8b14aa0e-4e79-4e4d-8ef8-8bf95d4594da}   password of that entry
```

Copy an entry's UUID with `Ctrl+Shift+I` (GUI) or `F4` (TUI). References are resolved when used (copy, show, SSH/RDP), so changing the source updates every user. Chains are allowed up to 32 levels; cycles, missing targets and empty fields are reported as errors.

## 7. TOTP

Add a TOTP token with a Base32 secret, an `otpauth://` URI, or a QR code (GUI: image file or clipboard; TUI: image file; requires the `qr` extra). Codes are computed in memory. A password and its TOTP seed in the same vault are convenient but are not independent factors if the vault is compromised.

## 8. Opening websites, SSH and RDP

`Ctrl+O` (or *Open website* / *Connect SSH* / *Connect RDP*) runs the first action of the entry. Programs are always started with an argument list, never through a shell.

**Websites.** Only `http` and `https` addresses are opened, through your browser. An address without a scheme (`example.org/login`) is opened as `https://`. Local paths, network shares and other schemes are refused because the operating system could run them as programs; allow more schemes with `[launchers.url] allowed_schemes` if you really need them.

**SSH.** Keys NG opens a terminal (configurable) and runs `ssh [-X|-Y] [advanced options] [-p PORT] -- user@host`. Hosts and usernames that start with `-` or contain spaces are refused. Advanced options are split like a shell command line but never executed by a shell; `-p`, `-l`, `-o Port=`, `-o User=`, `-X`/`-Y` belong to their dedicated fields. Note that OpenSSH options such as `ProxyCommand` or `LocalCommand` run programs by design: such an entry is executable configuration, so only keep it in vaults whose writers you trust.

**RDP.** Linux uses FreeRDP (`xfreerdp3` or `xfreerdp`) and passes the password on standard input, never on the command line. Windows uses `mstsc`; macOS opens an `rdp://` address. Clients and options are configured per platform.

## 9. Clipboard and showing passwords

Copied values are cleared after `password_timeout` (default 20 s) or `totp_timeout` (10 s), but only if the clipboard still contains the value Keys NG placed there. Locking clears the clipboard only when it still holds a Keys NG secret.

- **Windows:** copied secrets are marked to stay out of clipboard history (`Win+V`) and cloud clipboard sync.
- **KDE:** the password-manager hint is set.
- **Other desktops:** clipboard managers may still keep a copy. Disable their history for Keys NG if you can.

**Show password (GUI).** The *Show* button next to the password (or `Ctrl+Shift+H`, or *Entry → Show/hide password*) displays the password, resolving references, without opening the editor. It is hidden again when you select another entry, lock the vault, press *Hide*, or after `password_reveal_timeout` seconds (default 30). Anyone who can see your screen can read it while it is shown.

## 10. Locking

| Action | GUI | TUI | Effect |
| --- | --- | --- | --- |
| Lock | `Ctrl+L` | `Ctrl+L` | Clears this vault's decrypted metadata, closes its editors and asks `gpg-agent` to forget the passphrase of the vault's keys. |
| Auto-lock | after `auto_lock_timeout` s | same | Same as Lock, after inactivity (default 300 s; 0 disables). |
| Global hard lock | `Ctrl+Shift+L` | `F9` | Locks every open vault and stops `gpg-agent`. Other programs using GnuPG will ask for passphrases again. |
| Unlock | `Ctrl+P` | `Ctrl+P` | Decrypts the catalog again; GnuPG asks for the passphrase if it is no longer cached. |

Since 0.3.0 a normal lock really requires the passphrase to unlock (setting `lock_clears_passphrase_cache`, enabled by default). Only the vault's own keys are affected, and the status bar says so if `gpg-agent` refuses. Smartcard/YubiKey PINs are cached by `scdaemon` and are not cleared by a normal lock; use the hard lock or remove the card.

## 11. Using a vault on several computers

A vault can be kept in a synchronized folder (Nextcloud, Syncthing, a cloud drive). Records are encrypted, but anyone who can write to that folder could try to change `vault.json`, the clear-text file that says who can read the vault and which signatures are accepted. Keys NG 0.3.0 protects it in two ways:

1. **Signed policy.** Whenever Keys NG changes the policy (vault creation, trusted signers), it writes `vault.json.sig`: a statement signed with the vault's signing key, binding the exact contents of `vault.json` to an increasing revision number.
2. **Local pin.** Each computer remembers the policy it last accepted for each vault path, in a private file outside the vault.

When a vault is opened, a change that **weakens** the remembered policy is accepted automatically only if it carries a valid, newer signature from a key this computer already trusts. Weakening means:

- signature verification disabled;
- a new recipient (who could read new entries);
- a new trusted signer;
- a different signing key.

Otherwise Keys NG stops and lists the changes:

- **GUI/TUI:** a warning with *Accept change* / *Cancel*.
- **CLI:** `keys-ng policy show VAULT`, then `keys-ng policy accept VAULT` after review.

Accept only if you, or an administrator you trust, made the change. Removing a recipient or a signer, or re-enabling signatures, is adopted silently.

Compatibility:

The vault uses schema 1. Computers running 0.3.0 or 0.2.3 can read and edit entries alongside 0.3.1. During a gradual upgrade, use the updated computer to change permissions and import unsigned Inbox items. The importing computer decides which fields to disable. Previously imported entries retain their contents.

On a computer with the signing key, run `keys-ng policy sign VAULT` to sign an existing policy. A failed signing operation reports an error and preserves the previous statement. If 0.2.3 adds a trusted signer, check its fingerprint before accepting the change on the updated computer.

## 12. Inbox: receiving entries from other people

Anyone with your public key can prepare an encrypted entry without access to the vault:

```bash
keys-ng inbox-create --public-key owner-public.asc --output new-server.gpg \
  --title "New server" --username alice --ssh-host host.example.org
```

They place the file in the vault's `inbox/` folder. When you open the vault, Keys NG counts pending items without decrypting them. *Vault → Inbox…* (GUI) or `I` (TUI) decrypts them for review and shows everything the item contains: actions, SSH options, references, and a list of anything that could act on your computer.

| Status | Import |
| --- | --- |
| Valid / trusted | Imported as is. The signer's primary key is in this vault's trusted signers. |
| Valid signature / signer not authorized | Refused until you authorize the signer (shown with its full fingerprint). GnuPG ownertrust is not used. |
| Unsigned | Only after explicit confirmation, and **disarmed**: command actions, advanced SSH options, X11 forwarding, non-web URLs and references to other entries are removed and kept as plain text in Notes. |
| Invalid signature, cannot decrypt, malformed | Refused. |

Imported entries are re-encrypted and signed with the vault's policy; the inbox file is deleted only after a successful import. Manage trusted signers with *Trusted signers…* (GUI), `F3` (TUI) or `keys-ng trust list|add|remove`.

## 13. Import and export

**KeePassXC.**

```bash
keys-ng import-keepassxc Passwords.kdbx ~/vaults/personal [--key-file F] [--yubikey 2:SERIAL] [--dry-run]
keys-ng import-keepassxc Passwords.xml  ~/vaults/personal --format xml
```

- KDBX files are opened by `keepassxc-cli`. Its XML output is read from a pipe, never written to disk. In the GUI and TUI the database password is kept in memory only.
- Groups become folders. Usernames, passwords, `http(s)`, `ssh://` and `rdp://` URLs, TOTP, tags, notes and custom fields are imported.
- UUIDs are kept when possible; references are rewritten and validated.
- Command-like URLs and fields are copied into Notes instead of becoming actions, and the report lists those entries for review.
- XML with DOCTYPE or entity declarations is refused.
- Attachments and history are not imported.

**Legacy Keys 1.0.1.** `keys-ng migrate-legacy OLD_KEYROOT VAULT --verify` parses records as data and never executes them. Directories become folders.

**KeePassXC XML export.** `keys-ng export-entry VAULT UUID entry.xml`, `keys-ng export-vault VAULT vault.xml`, *Entry → Export as KeePassXC XML…* (GUI), `X` / `F8` (TUI). The file is **plaintext**: it is created readable only by you (POSIX), but protect it and delete it securely after use.

**Standalone encrypted export.** *Advanced details → Export standalone…* (GUI) or `s` (TUI) creates an encrypted copy of one entry for another OpenPGP recipient, optionally signed, with references resolved. Importing a recipient's public-key file adds it to your GnuPG keyring; verify its fingerprint.

## 14. Maintenance and recovery

```bash
keys-ng catalog-health VAULT   # records vs catalog vs folders
keys-ng reindex VAULT          # rebuild the catalog from the records
keys-ng policy show VAULT      # recipients, signers, signed-statement status
keys-ng doctor                 # environment diagnostics
```

When an entry cannot be opened because its record and the catalog disagree ("hash mismatch"), the cause is either an interrupted write or a replaced record. `catalog-health` lists the affected records.

`reindex` re-reads every record with the same signature checks as normal reads. It refuses unsigned records when signatures are required, and refuses records whose content UUID differs from the file name. Review what changed before running it.

Diagnostic logging is opt-in (`[diagnostics]`, see configuration.md). Logs never contain secrets, titles, usernames, UUIDs or fingerprints.

Emergency recovery without Keys NG: each record is ordinary OpenPGP. `gpg --decrypt records/<uuid>.gpg` prints its JSON.

## 15. Keyboard shortcuts

| Action | GUI | TUI |
| --- | --- | --- |
| Search | `Ctrl+F` | `Ctrl+F` |
| New entry / folder | `Ctrl+N` / context menu | `N` / `Ctrl+D` |
| Edit / duplicate | `Ctrl+E` / `Ctrl+D` | `E` / `D` |
| Move / delete | drag or menu / *Delete* button or menu | `M` / `Delete` |
| Copy username / password / TOTP / URL | `Ctrl+B` / `Ctrl+C` / `Ctrl+T` / `Ctrl+U` | same |
| Copy notes | `Ctrl+Shift+C` | `Ctrl+N` |
| Copy UUID | `Ctrl+Shift+I` | `F4` |
| Show/hide password | `Ctrl+Shift+H` | — |
| Open action | `Ctrl+O` | `Ctrl+O` |
| Lock / unlock / global hard lock | `Ctrl+L` / `Ctrl+P` / `Ctrl+Shift+L` | `Ctrl+L` / `Ctrl+P` / `F9` |
| Open vault / recent / switch / close | `Ctrl+Shift+O` / menu / tabs / `Ctrl+W` | `F5` / `F6` / `Ctrl+J` / `Ctrl+W` |
| Inbox / trusted signers | menu | `I` / `F3` |
| Import KeePassXC / export vault XML | menu | `F7` / `F8` |
| Export entry XML / standalone | menu | `X` / `s` |
| Preferences / help | `Ctrl+,` / `?` menu | `F2` / `F1`, `?` |

Inside text fields, `Ctrl+C`/`Ctrl+X`/`Ctrl+V` keep their normal editing meaning.

## 16. CLI reference

Every command takes the vault path as its first argument unless noted. `keys-ng COMMAND --help` shows all options.

| Command | Purpose |
| --- | --- |
| `version`, `doctor`, `keys [--secret]` | Version, diagnostics, list OpenPGP keys (no vault) |
| `init` | Create a vault |
| `list`, `search QUERY`, `show UUID` | Browse metadata (no secrets) |
| `add`, `edit UUID`, `delete UUID`, `move UUID FOLDER` | Modify entries |
| `folder list/create/rename/move/delete` | Manage folders |
| `password UUID [--copy]`, `otp UUID [--copy]`, `open UUID` | Use credentials |
| `generate` | Generate a password |
| `import-inbox [--accept-unsigned] [--keep]`, `inbox-create` | Inbox |
| `trust list/add/remove` | Trusted Inbox signers |
| `policy show/accept/sign` | Vault policy authentication |
| `reindex`, `catalog-health` | Maintenance |
| `lock --hard` | Stop `gpg-agent` (the CLI is stateless) |
| `import-keepassxc`, `migrate-legacy`, `export-entry`, `export-vault` | Import/export |
| `desktop install/status/uninstall` | Application-menu integration |

## 17. Security boundaries

Keys NG protects the vault at rest and avoids plaintext files, but it cannot protect secrets on a compromised computer. Malware running as your user can read memory, the clipboard, keystrokes or the screen, and can use `gpg-agent` while it caches your passphrase. Python cannot guarantee that secrets are wiped from memory. A coordinated rollback of the whole vault to an older, validly signed state is not detected. The full analysis is in security/threat-model.md.

## Configuration

Keys NG has two kinds of configuration:

- **Application settings** (`config.toml`): per user and per computer, never inside a vault, never containing secrets. Edit them with *Settings → Preferences…* (`Ctrl+,`, GUI), `F2` (TUI) or a text editor.
- **Vault policy** (`vault.json` + `vault.json.sig`): per vault, shared by everyone who uses it. See user-guide.md §11 and security/vault-format.md.

`keys-ng doctor` prints the path of the settings file in use. It is chosen by `platformdirs`:

| Platform | Default path |
| --- | --- |
| Linux | `~/.config/keys-ng/config.toml` (honours `XDG_CONFIG_HOME`) |
| macOS | `~/Library/Application Support/keys-ng/config.toml` |
| Windows | `%LOCALAPPDATA%\Keys NG\keys-ng\config.toml` |

Local security state (the per-vault policy pins) lives in the user data directory (`~/.local/share/keys-ng/vault-policy-pins.json` on Linux). Set `KEYS_NG_STATE_DIR` to move it, for example for tests.

### Reference

A complete example is in `config.example.toml`.

| Key | Default | Meaning |
| --- | --- | --- |
| `language` | `"auto"` | `auto`, `en` or `it`. |
| `[clipboard] password_timeout` | `20` | Seconds before a copied password, username or note is cleared. |
| `[clipboard] totp_timeout` | `10` | Seconds before a copied TOTP code is cleared. |
| `[security] auto_lock_timeout` | `300` | Seconds of inactivity before a vault locks; `0` disables auto-lock (GUI and TUI). |
| `[security] lock_clears_passphrase_cache` | `true` | Locking also asks `gpg-agent` to forget the passphrases of the vault's keys, so unlocking requires them again. |
| `[security] password_reveal_timeout` | `30` | Seconds a password shown with *Show* stays visible; `0` = until hidden or another entry is selected. |
| `[security] crypto_backend` | `"auto"` | `auto` or `gpg` (the GPGME adapter is not enabled in this release). |
| `[gnupg] gpg`, `[gnupg] gpgconf` | `""` | Explicit executables; empty = `PATH`, then Gpg4win locations on Windows. |
| `[ui] tree_startup_view` | `"expanded"` | `expanded` or `compact` folder tree; GUI/TUI also accept `--tree-view`. |
| `[ui] recent_vaults` | `[]` | Maintained automatically (last five). |
| `[ui.tui] clipboard_notice_background`, `clipboard_notice_foreground` | `""` | Colours of the TUI clipboard banner; empty = theme colours. |
| `[ui.tui] clipboard_notice_seconds` | `2.5` | Duration of the TUI clipboard banner (0.5–10). |
| `[diagnostics] enabled` | `false` | Opt-in rotating log; see below. |
| `[diagnostics] level`, `log_file`, `max_bytes`, `backup_count` | `DEBUG`, `""`, `2000000`, `3` | Log level, path (empty = platform log directory), rotation size and count. |
| `[launchers.ssh] terminal` | `"auto"` | Terminal for SSH: `auto` tries `xdg-terminal`, `xdg-terminal-exec`, GNOME Terminal, Console, Ptyxis, Konsole, xterm, Alacritty. A name or absolute path forces one. |
| `[launchers.ssh] terminal_options` | `[]` | Arguments placed between the terminal and `ssh`, one list item per argument (e.g. `["--tab", "--"]` for Ptyxis). |
| `[launchers.rdp.linux] client`, `options` | `"auto"`, `["/dynamic-resolution", "+clipboard"]` | FreeRDP client (`auto` = `xfreerdp3`, then `xfreerdp`) and its options before `/v:`. |
| `[launchers.rdp.windows] client`, `options` | `"mstsc"`, `[]` | Windows RDP client and options before `/v:`. |
| `[launchers.rdp.macos] client`, `options` | `"auto"`, `[]` | `auto` = `open rdp://…`; e.g. `options = ["-a", "Windows App"]`. |
| `[launchers.url] allowed_schemes` | `["http", "https"]` | Schemes URL actions may open. Adding others (e.g. `ftp`) lets entries start the corresponding handlers. |

All launcher options are argument lists, never shell strings: an option with spaces stays one argument.

### Diagnostics

Diagnostics help with performance and environment problems. They record component start-up, GnuPG operation names, durations, exit codes and byte counts, vault read/decrypt/verify timings and GUI selection timings. They never record passwords, usernames, URLs, TOTP data, clipboard contents, decrypted fields, GnuPG argument values, fingerprints, UUIDs or titles. Restart Keys NG after changing these settings, review a log before sharing it, and disable diagnostics when you are done.
