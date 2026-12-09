# Configuration

Keys NG has two kinds of configuration:

- **Application settings** (`config.toml`): per user and per computer, never inside a vault, never containing secrets. Edit them with *Settings → Preferences…* (`Ctrl+,`, GUI), `F2` (TUI) or a text editor.
- **Vault policy** (`vault.json` + `vault.json.sig`): per vault, shared by everyone who uses it. See [user-guide.md §11](user-guide.md#11-using-a-vault-on-several-computers) and [security/vault-format.md](security/vault-format.md).

`keys-ng doctor` prints the path of the settings file in use. It is chosen by `platformdirs`:

| Platform | Default path |
| --- | --- |
| Linux | `~/.config/keys-ng/config.toml` (honours `XDG_CONFIG_HOME`) |
| macOS | `~/Library/Application Support/keys-ng/config.toml` |
| Windows | `%LOCALAPPDATA%\Keys NG\keys-ng\config.toml` |

Local security state (the per-vault policy pins) lives in the user data directory (`~/.local/share/keys-ng/vault-policy-pins.json` on Linux). Set `KEYS_NG_STATE_DIR` to move it, for example for tests.

## Reference

A complete example is in [`config.example.toml`](../../config.example.toml).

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

## Diagnostics

Diagnostics help with performance and environment problems. They record component start-up, GnuPG operation names, durations, exit codes and byte counts, vault read/decrypt/verify timings and GUI selection timings. They never record passwords, usernames, URLs, TOTP data, clipboard contents, decrypted fields, GnuPG argument values, fingerprints, UUIDs or titles. Restart Keys NG after changing these settings, review a log before sharing it, and disable diagnostics when you are done.
