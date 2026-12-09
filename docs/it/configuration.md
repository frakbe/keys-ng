# Configurazione

Keys NG ha due tipi di configurazione:

- **Impostazioni dell'applicazione** (`config.toml`): per utente e per computer, mai dentro un vault, mai con segreti. Si modificano da *Impostazioni → Preferenze…* (`Ctrl+,`, GUI), con `F2` (TUI) o con un editor di testo.
- **Policy del vault** (`vault.json` + `vault.json.sig`): per vault, condivisa da tutti quelli che lo usano. Vedi [user-guide.md §11](user-guide.md#11-usare-un-vault-su-più-computer) e [security/vault-format.md](security/vault-format.md).

`keys-ng doctor` mostra il percorso del file di impostazioni in uso. Lo sceglie `platformdirs`:

| Piattaforma | Percorso predefinito |
| --- | --- |
| Linux | `~/.config/keys-ng/config.toml` (rispetta `XDG_CONFIG_HOME`) |
| macOS | `~/Library/Application Support/keys-ng/config.toml` |
| Windows | `%LOCALAPPDATA%\Keys NG\keys-ng\config.toml` |

Lo stato di sicurezza locale (i pin della policy di ciascun vault) si trova nella cartella dati dell'utente (`~/.local/share/keys-ng/vault-policy-pins.json` su Linux). La variabile `KEYS_NG_STATE_DIR` permette di spostarlo, per esempio nei test.

## Riferimento

Un esempio completo è in [`config.example.toml`](../../config.example.toml).

| Chiave | Predefinito | Significato |
| --- | --- | --- |
| `language` | `"auto"` | `auto`, `en` o `it`. |
| `[clipboard] password_timeout` | `20` | Secondi prima che password, nome utente o note copiati vengano cancellati. |
| `[clipboard] totp_timeout` | `10` | Secondi prima che un codice TOTP copiato venga cancellato. |
| `[security] auto_lock_timeout` | `300` | Secondi di inattività prima che un vault si blocchi; `0` disattiva il blocco automatico (GUI e TUI). |
| `[security] lock_clears_passphrase_cache` | `true` | Il blocco chiede anche a `gpg-agent` di dimenticare le passphrase delle chiavi del vault, che quindi vanno reinserite per sbloccare. |
| `[security] password_reveal_timeout` | `30` | Secondi in cui resta visibile una password mostrata con *Mostra*; `0` = finché non la nascondi o selezioni un'altra voce. |
| `[security] crypto_backend` | `"auto"` | `auto` o `gpg` (l'adattatore GPGME non è attivo in questa versione). |
| `[gnupg] gpg`, `[gnupg] gpgconf` | `""` | Eseguibili espliciti; vuoto = `PATH`, poi i percorsi di Gpg4win su Windows. |
| `[ui] tree_startup_view` | `"expanded"` | Albero delle cartelle `expanded` (espanso) o `compact` (compatto); GUI e TUI accettano anche `--tree-view`. |
| `[ui] recent_vaults` | `[]` | Aggiornato automaticamente (ultimi cinque). |
| `[ui.tui] clipboard_notice_background`, `clipboard_notice_foreground` | `""` | Colori dell'avviso appunti della TUI; vuoto = colori del tema. |
| `[ui.tui] clipboard_notice_seconds` | `2.5` | Durata dell'avviso appunti della TUI (0,5–10). |
| `[diagnostics] enabled` | `false` | Log a rotazione facoltativo; vedi sotto. |
| `[diagnostics] level`, `log_file`, `max_bytes`, `backup_count` | `DEBUG`, `""`, `2000000`, `3` | Livello, percorso (vuoto = cartella dei log della piattaforma), dimensione e numero dei file ruotati. |
| `[launchers.ssh] terminal` | `"auto"` | Terminale per SSH: `auto` prova `xdg-terminal`, `xdg-terminal-exec`, GNOME Terminal, Console, Ptyxis, Konsole, xterm, Alacritty. Un nome o un percorso assoluto ne impone uno. |
| `[launchers.ssh] terminal_options` | `[]` | Argomenti tra il terminale e `ssh`, un elemento per argomento (ad es. `["--tab", "--"]` per Ptyxis). |
| `[launchers.rdp.linux] client`, `options` | `"auto"`, `["/dynamic-resolution", "+clipboard"]` | Client FreeRDP (`auto` = `xfreerdp3`, poi `xfreerdp`) e opzioni prima di `/v:`. |
| `[launchers.rdp.windows] client`, `options` | `"mstsc"`, `[]` | Client RDP di Windows e opzioni prima di `/v:`. |
| `[launchers.rdp.macos] client`, `options` | `"auto"`, `[]` | `auto` = `open rdp://…`; ad es. `options = ["-a", "Windows App"]`. |
| `[launchers.url] allowed_schemes` | `["http", "https"]` | Schemi che le azioni URL possono aprire. Aggiungerne altri (ad es. `ftp`) consente alle voci di avviare i relativi programmi. |

Tutte le opzioni dei lanciatori sono elenchi di argomenti, mai stringhe per la shell: un'opzione con spazi resta un unico argomento.

## Diagnostica

La diagnostica serve per problemi di prestazioni o di ambiente. Registra l'avvio dei componenti, i nomi delle operazioni GnuPG, durate, codici di uscita e numero di byte, i tempi di lettura/decifratura/verifica dei record e i tempi di selezione nella GUI. Non registra mai password, nomi utente, URL, dati TOTP, contenuto degli appunti, campi decifrati, valori degli argomenti di GnuPG, impronte, UUID o titoli. Dopo aver cambiato queste impostazioni riavvia Keys NG; controlla un log prima di condividerlo e disattiva la diagnostica quando hai finito.
