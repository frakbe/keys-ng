# Guida utente di Keys NG

Keys NG è un password manager basato su OpenPGP: ogni credenziale è un file separato cifrato con GnuPG, e lo stesso vault si usa da interfaccia grafica (GUI), da interfaccia testuale nel terminale (TUI) e da riga di comando (CLI). Questa guida si riferisce alla versione 0.3.1.

> **Stato:** alpha utilizzabile, non ancora verificata da revisori indipendenti. Tieni un backup provato e una via di recupero indipendente; non usare ancora Keys NG come unico archivio delle tue password.

## Indice

1. Concetti
2. Installazione
3. Creare e aprire un vault
4. Uso quotidiano
5. Voci, cartelle, tag e Cestino
6. Riutilizzare credenziali con i riferimenti UUID
7. TOTP
8. Aprire siti, SSH e RDP
9. Appunti e visualizzazione delle password
10. Blocco
11. Usare un vault su più computer
12. Inbox: ricevere voci da altre persone
13. Importazione ed esportazione
14. Manutenzione e recupero
15. Scorciatoie da tastiera
16. Riferimento della CLI
17. Limiti di sicurezza

Le impostazioni sono descritte in configuration.md.

## 1. Concetti

| Termine | Significato |
| --- | --- |
| Vault | Una cartella: `vault.json`, `vault.json.sig`, `catalog.gpg`, `folders.gpg`, `records/` e `inbox/`. Può stare in una cartella sincronizzata. |
| Record | Una voce, cifrata (e di norma firmata) come `records/<uuid>.gpg`. I nomi dei file non rivelano i titoli. |
| Catalogo | Indice di ricerca cifrato (titoli, tag e, a scelta, nomi utente e host). Non contiene mai password né segreti TOTP. |
| Destinatari | Le chiavi OpenPGP che possono decifrare il vault. |
| Firmatario / firmatari attendibili | La chiave che firma ciò che Keys NG scrive, e le chiavi di cui si accettano le firme. |
| Policy del vault | Destinatari, firmatario, firmatari attendibili e obbligo di firma, salvati in `vault.json` e autenticati da `vault.json.sig` (vedi §11). |

Keys NG non chiede mai la passphrase della tua chiave privata: se ne occupano GnuPG, `gpg-agent` e pinentry. Le operazioni normali non scrivono mai voci decifrate su disco.

## 2. Installazione

Installa prima GnuPG (Gpg4win su Windows, GPG Suite o Homebrew su macOS, il pacchetto `gnupg` della distribuzione su Linux). Poi:

```bash
python -m venv ~/.venvs/keys-ng
. ~/.venvs/keys-ng/bin/activate        # Windows: .venvs\keys-ng\Scripts\activate
pip install 'keys-ng[gui,tui,qr]'
keys-ng doctor                          # controlla GnuPG, moduli opzionali, appunti, lanciatori
keys-ng desktop install                 # facoltativo: voce nel menu applicazioni
```

Componenti opzionali: `gui` (PySide6), `tui` (Textual), `qr` (importazione TOTP da QR). I pacchetti nativi sono descritti in development/packaging.md: Flatpak (Linux), MSI (Windows) e DMG (macOS).

## 3. Creare e aprire un vault

Keys NG non crea chiavi OpenPGP: creale o importale prima con GnuPG o Kleopatra.

**GUI:** *Vault → Nuovo vault…* (`Ctrl+Shift+N`). **TUI:** avvia `keys-ng-tui` senza argomenti e scegli *Crea nuovo…*. Entrambe le procedure guidate chiedono una cartella vuota, un destinatario di cifratura, una chiave di firma e il livello di privacy del catalogo. Prima di scrivere qualsiasi file eseguono un test di cifratura, decifratura e firma.

**CLI:** servono le impronte (fingerprint) complete.

```bash
keys-ng keys            # chiavi pubbliche e impronte
keys-ng keys --secret   # chiavi segrete
keys-ng init ~/vaults/personale \
  --recipient IMPRONTA_CIFRATURA \
  --signer IMPRONTA_FIRMA \
  --catalog-privacy standard
```

La privacy del catalogo stabilisce cosa contiene il catalogo cifrato: `minimal` (titoli e tipi), `standard` (+ tag) oppure `full` (+ nomi utente e host, ricercabili).

Apri i vault con *Vault → Apri vault…* (`Ctrl+Shift+O`), da *Vault → Recenti*, dalla pagina iniziale o passando i percorsi: `keys-ng-gui ~/vaults/personale ~/vaults/lavoro`. Ogni vault ha una propria scheda (GUI) o un proprio posto nella sessione (TUI, si passa dall'uno all'altro con `Ctrl+J`).

## 4. Uso quotidiano

- **Ricerca:** `Ctrl+F`, poi `Giù` per passare ai risultati. Nella GUI *Nel vault* cerca ovunque, *Nella cartella* solo nella cartella selezionata. La ricerca usa il catalogo tenuto in memoria mentre il vault è sbloccato, quindi non invoca GnuPG.
- **Vedere una voce:** selezionala. Il record viene decifrato solo in quel momento. I riferimenti mostrano a quale voce e cartella puntano.
- **Copiare:** nome utente `Ctrl+B`, password `Ctrl+C`, TOTP `Ctrl+T`, URL `Ctrl+U`, note `Ctrl+Shift+C` (GUI) / `Ctrl+N` (TUI). Gli appunti vengono svuotati dopo il tempo configurato.
- **Mostrare la password** senza modificare la voce: *Mostra* accanto alla password, oppure `Ctrl+Shift+H` (GUI). Vedi §9.
- **Aprire l'azione:** `Ctrl+O` apre il sito o avvia SSH/RDP.
- **Creare / modificare / duplicare:** `Ctrl+N` / `Ctrl+E` / `Ctrl+D` (GUI); `N` / `E` / `D` (TUI). La copia riceve un nuovo UUID e il suffisso `_clone`.
- **Generare una password:** *Genera…* nell'editor della voce (lunghezza, classi di caratteri, caratteri ambigui facoltativi; usa il modulo Python `secrets`).

## 5. Voci, cartelle, tag e Cestino

Una voce ha un titolo, un tipo (Generica, Web/URL, SSH, RDP), nome utente, password, eventuale TOTP, tag, note e, per i dati importati, campi personalizzati. Le voci SSH aggiungono host, porta, inoltro X11 e opzioni avanzate; le voci RDP host, porta e un dominio facoltativo.

Cartelle e sottocartelle sono logiche e cifrate in `folders.gpg`. Sposta voci e cartelle trascinandole (GUI), con `M` (TUI) o con `keys-ng move`. I nomi delle cartelle non possono contenere `/` o `\`.

I tag si scelgono tra quelli già usati nel vault o si scrivono separati da virgole. Con la privacy `minimal` i tag non vanno nel catalogo, quindi la colonna Tag resta vuota.

Ogni vault ha una cartella radice **Trash** (Cestino) che non si può rinominare, spostare né eliminare.

- Eliminare una voce normale la sposta nel Cestino; mantiene il suo UUID, quindi i riferimenti continuano a funzionare.
- Per ripristinarla usa *Sposta nella cartella…* o trascinala fuori dal Cestino.
- Eliminare una voce che è già nel Cestino la rimuove definitivamente; *Svuota cestino* le rimuove tutte, previa conferma.
- Il comando CLI `delete` segue gli stessi due passi ma non chiede conferma.

L'eliminazione definitiva non cancella backup, snapshot del file system né copie sincronizzate.

## 6. Riutilizzare credenziali con i riferimenti UUID

Un nome utente o una password possono puntare a un'altra voce dello stesso vault (sintassi compatibile con KeePassXC):

```text
{REF:U@I:8b14aa0e-4e79-4e4d-8ef8-8bf95d4594da}   nome utente di quella voce
{REF:P@I:8b14aa0e-4e79-4e4d-8ef8-8bf95d4594da}   password di quella voce
```

Copia l'UUID di una voce con `Ctrl+Shift+I` (GUI) o `F4` (TUI). I riferimenti si risolvono al momento dell'uso (copia, visualizzazione, SSH/RDP): cambiando la voce di origine si aggiornano tutte quelle che la usano. Le catene sono ammesse fino a 32 livelli; cicli, voci mancanti e campi vuoti vengono segnalati come errori.

## 7. TOTP

Aggiungi un token TOTP con un segreto Base32, un URI `otpauth://` o un codice QR (GUI: file immagine o appunti; TUI: file immagine; serve il componente `qr`). I codici sono calcolati in memoria. Tenere password e segreto TOTP nello stesso vault è comodo, ma se il vault viene compromesso non sono più due fattori indipendenti.

## 8. Aprire siti, SSH e RDP

`Ctrl+O` (oppure *Apri sito* / *Connetti SSH* / *Connetti RDP*) esegue la prima azione della voce. I programmi vengono sempre avviati con un elenco di argomenti, mai tramite una shell.

**Siti web.** Vengono aperti solo indirizzi `http` e `https`, tramite il browser. Un indirizzo senza schema (`example.org/login`) viene aperto come `https://`. Percorsi locali, condivisioni di rete e altri schemi vengono rifiutati, perché il sistema operativo potrebbe eseguirli come programmi. Se ti servono davvero altri schemi, aggiungili in `[launchers.url] allowed_schemes`.

**SSH.** Keys NG apre un terminale (configurabile) ed esegue `ssh [-X|-Y] [opzioni avanzate] [-p PORTA] -- utente@host`. Host e nomi utente che iniziano con `-` o contengono spazi vengono rifiutati. Le opzioni avanzate vengono suddivise come una riga di comando ma mai eseguite da una shell; `-p`, `-l`, `-o Port=`, `-o User=`, `-X`/`-Y` hanno i loro campi dedicati. Attenzione: opzioni OpenSSH come `ProxyCommand` o `LocalCommand` avviano programmi per definizione. Una voce che le contiene è configurazione eseguibile: tienila solo in vault i cui autori sono fidati.

**RDP.** Su Linux si usa FreeRDP (`xfreerdp3` o `xfreerdp`) e la password viene passata sullo standard input, mai sulla riga di comando. Su Windows si usa `mstsc`; su macOS si apre un indirizzo `rdp://`. Client e opzioni si configurano per ciascuna piattaforma.

## 9. Appunti e visualizzazione delle password

I valori copiati vengono cancellati dopo `password_timeout` (20 s di default) o `totp_timeout` (10 s), ma solo se negli appunti c'è ancora il valore messo da Keys NG. Il blocco svuota gli appunti solo se contengono ancora un segreto di Keys NG.

- **Windows:** i segreti copiati sono marcati per restare fuori dalla cronologia degli appunti (`Win+V`) e dalla sincronizzazione cloud.
- **KDE:** viene impostato l'indicatore per i password manager.
- **Altri desktop:** i gestori degli appunti potrebbero conservarne una copia. Se puoi, disattivane la cronologia per Keys NG.

**Mostra password (GUI).** Il pulsante *Mostra* accanto alla password (oppure `Ctrl+Shift+H`, o *Voce → Mostra/nascondi password*) visualizza la password, risolvendo i riferimenti, senza aprire l'editor. Torna nascosta quando selezioni un'altra voce, blocchi il vault, premi *Nascondi* o dopo `password_reveal_timeout` secondi (30 di default). Mentre è visibile, chiunque veda il tuo schermo può leggerla.

## 10. Blocco

| Azione | GUI | TUI | Effetto |
| --- | --- | --- | --- |
| Blocca | `Ctrl+L` | `Ctrl+L` | Cancella i metadati decifrati di questo vault, chiude i suoi editor e chiede a `gpg-agent` di dimenticare la passphrase delle chiavi del vault. |
| Blocco automatico | dopo `auto_lock_timeout` s | uguale | Come Blocca, dopo un periodo di inattività (300 s di default; 0 lo disattiva). |
| Blocco globale completo | `Ctrl+Shift+L` | `F9` | Blocca tutti i vault aperti e arresta `gpg-agent`. Gli altri programmi che usano GnuPG chiederanno di nuovo le passphrase. |
| Sblocca | `Ctrl+P` | `Ctrl+P` | Decifra di nuovo il catalogo; GnuPG chiede la passphrase se non è più in cache. |

Dalla 0.3.0 il blocco normale richiede davvero la passphrase per sbloccare (impostazione `lock_clears_passphrase_cache`, attiva per default). Riguarda solo le chiavi del vault; se `gpg-agent` rifiuta, la barra di stato lo segnala. I PIN di smartcard/YubiKey sono tenuti in cache da `scdaemon` e il blocco normale non li cancella: usa il blocco completo o rimuovi la scheda.

## 11. Usare un vault su più computer

Un vault può stare in una cartella sincronizzata (Nextcloud, Syncthing, un cloud drive). I record sono cifrati, ma chi può scrivere in quella cartella potrebbe provare a modificare `vault.json`, il file in chiaro che stabilisce chi può leggere il vault e quali firme sono accettate. Keys NG 0.3.0 lo protegge in due modi:

1. **Policy firmata.** Ogni volta che Keys NG modifica la policy (creazione del vault, firmatari attendibili) scrive `vault.json.sig`: una dichiarazione firmata con la chiave di firma del vault che lega il contenuto esatto di `vault.json` a un numero di revisione crescente.
2. **Pin locale.** Ogni computer ricorda l'ultima policy accettata per ciascun percorso di vault, in un file privato fuori dal vault.

All'apertura del vault, una modifica che **indebolisce** la policy ricordata viene accettata automaticamente solo se ha una firma valida, più recente, di una chiave già considerata attendibile da quel computer. Indebolire significa:

- disattivare la verifica delle firme;
- aggiungere un destinatario (che potrebbe leggere le nuove voci);
- aggiungere un firmatario attendibile;
- sostituire la chiave di firma.

Altrimenti Keys NG si ferma ed elenca le modifiche:

- **GUI/TUI:** un avviso con *Accetta modifica* / *Annulla*.
- **CLI:** `keys-ng policy show VAULT`, poi `keys-ng policy accept VAULT` dopo averle esaminate.

Accetta solo se la modifica l'hai fatta tu o un amministratore di cui ti fidi. Rimuovere un destinatario o un firmatario, oppure riattivare le firme, viene accettato senza chiedere.

Compatibilità:

Il vault usa lo schema 1. I computer con la 0.3.0 o la 0.2.3 possono leggere e modificare le voci insieme alla 0.3.1. Durante un aggiornamento graduale usa il computer aggiornato per cambiare i permessi e importare depositi Inbox non firmati. È il computer che importa a stabilire quali campi disattivare. Le voci già importate conservano il loro contenuto.

Sul computer con la chiave di firma, esegui `keys-ng policy sign VAULT` per firmare una policy esistente. Se la firma fallisce, il comando segnala l’errore e conserva la dichiarazione precedente. Se aggiungi un firmatario attendibile dalla 0.2.3, verifica la sua impronta prima di accettare la modifica sul computer aggiornato.

## 12. Inbox: ricevere voci da altre persone

Chiunque abbia la tua chiave pubblica può preparare una voce cifrata senza accedere al vault:

```bash
keys-ng inbox-create --public-key chiave-pubblica.asc --output nuovo-server.gpg \
  --title "Nuovo server" --username alice --ssh-host host.example.org
```

Il file va copiato nella cartella `inbox/` del vault. All'apertura, Keys NG conta le voci in attesa senza decifrarle. *Vault → Inbox…* (GUI) o `I` (TUI) le decifra per l'esame e mostra tutto ciò che contengono: azioni, opzioni SSH, riferimenti, e un elenco di ciò che potrebbe agire sul tuo computer.

| Stato | Importazione |
| --- | --- |
| Valida / attendibile | Importata così com'è. La chiave primaria del firmatario è tra i firmatari attendibili del vault. |
| Firma valida / firmatario non autorizzato | Rifiutata finché non autorizzi il firmatario (mostrato con l'impronta completa). L'ownertrust di GnuPG non viene usato. |
| Non firmata | Solo dopo conferma esplicita, e **disinnescata**: azioni comando, opzioni SSH avanzate, inoltro X11, URL non web e riferimenti ad altre voci vengono rimossi e conservati come semplice testo nelle Note. |
| Firma non valida, non decifrabile, non valida | Rifiutata. |

Le voci importate vengono cifrate e firmate di nuovo secondo la policy del vault; il file dell'Inbox viene eliminato solo dopo un'importazione riuscita. I firmatari attendibili si gestiscono con *Firmatari attendibili…* (GUI), `F3` (TUI) o `keys-ng trust list|add|remove`.

## 13. Importazione ed esportazione

**KeePassXC.**

```bash
keys-ng import-keepassxc Passwords.kdbx ~/vaults/personale [--key-file F] [--yubikey 2:SERIALE] [--dry-run]
keys-ng import-keepassxc Passwords.xml  ~/vaults/personale --format xml
```

- I file KDBX vengono aperti da `keepassxc-cli`. Il suo output XML si legge da una pipe e non viene mai scritto su disco. In GUI e TUI la password del database resta solo in memoria.
- I gruppi diventano cartelle. Vengono importati nomi utente, password, URL `http(s)`, `ssh://` e `rdp://`, TOTP, tag, note e campi personalizzati.
- Gli UUID vengono mantenuti quando possibile; i riferimenti vengono riscritti e verificati.
- URL e campi che sembrano comandi finiscono nelle Note invece di diventare azioni, e il report elenca quelle voci da controllare.
- Gli XML con dichiarazioni DOCTYPE o di entità vengono rifiutati.
- Allegati e cronologia non vengono importati.

**Keys 1.0.1 (legacy).** `keys-ng migrate-legacy VECCHIO_KEYROOT VAULT --verify` legge i record come dati e non li esegue mai. Le cartelle diventano cartelle del vault.

**Esportazione XML per KeePassXC.** `keys-ng export-entry VAULT UUID voce.xml`, `keys-ng export-vault VAULT vault.xml`, *Voce → Esporta come XML KeePassXC…* (GUI), `X` / `F8` (TUI). Il file è **in chiaro**: viene creato leggibile solo da te (POSIX), ma proteggilo e cancellalo in modo sicuro dopo l'uso.

**Esportazione cifrata autonoma.** *Dettagli avanzati → Esporta voce autonoma…* (GUI) o `s` (TUI) crea una copia cifrata di una voce per un altro destinatario OpenPGP, eventualmente firmata, con i riferimenti risolti. Importare il file della chiave pubblica di un destinatario lo aggiunge al tuo portachiavi GnuPG: verificane l'impronta.

## 14. Manutenzione e recupero

```bash
keys-ng catalog-health VAULT   # confronto tra record, catalogo e cartelle
keys-ng reindex VAULT          # ricostruisce il catalogo dai record
keys-ng policy show VAULT      # destinatari, firmatari, stato della dichiarazione firmata
keys-ng doctor                 # diagnostica dell'ambiente
```

Se una voce non si apre perché record e catalogo non coincidono ("hash mismatch"), la causa è una scrittura interrotta oppure un record sostituito. `catalog-health` elenca i record coinvolti.

`reindex` rilegge ogni record con gli stessi controlli di firma delle letture normali. Rifiuta i record non firmati quando le firme sono obbligatorie, e i record il cui UUID interno è diverso dal nome del file. Controlla cosa è cambiato prima di eseguirlo.

Il log diagnostico è facoltativo (`[diagnostics]`, vedi configuration.md). I log non contengono mai segreti, titoli, nomi utente, UUID o impronte.

Recupero di emergenza senza Keys NG: ogni record è un normale file OpenPGP. `gpg --decrypt records/<uuid>.gpg` ne stampa il JSON.

## 15. Scorciatoie da tastiera

| Azione | GUI | TUI |
| --- | --- | --- |
| Cerca | `Ctrl+F` | `Ctrl+F` |
| Nuova voce / cartella | `Ctrl+N` / menu contestuale | `N` / `Ctrl+D` |
| Modifica / duplica | `Ctrl+E` / `Ctrl+D` | `E` / `D` |
| Sposta / elimina | trascina o menu / pulsante *Elimina* o menu | `M` / `Canc` |
| Copia utente / password / TOTP / URL | `Ctrl+B` / `Ctrl+C` / `Ctrl+T` / `Ctrl+U` | uguali |
| Copia note | `Ctrl+Shift+C` | `Ctrl+N` |
| Copia UUID | `Ctrl+Shift+I` | `F4` |
| Mostra/nascondi password | `Ctrl+Shift+H` | — |
| Apri azione | `Ctrl+O` | `Ctrl+O` |
| Blocca / sblocca / blocco globale | `Ctrl+L` / `Ctrl+P` / `Ctrl+Shift+L` | `Ctrl+L` / `Ctrl+P` / `F9` |
| Apri vault / recenti / cambia / chiudi | `Ctrl+Shift+O` / menu / schede / `Ctrl+W` | `F5` / `F6` / `Ctrl+J` / `Ctrl+W` |
| Inbox / firmatari attendibili | menu | `I` / `F3` |
| Importa KeePassXC / esporta vault XML | menu | `F7` / `F8` |
| Esporta voce XML / voce autonoma | menu | `X` / `s` |
| Preferenze / aiuto | `Ctrl+,` / menu `?` | `F2` / `F1`, `?` |

Nei campi di testo `Ctrl+C`/`Ctrl+X`/`Ctrl+V` mantengono il loro normale significato di modifica.

## 16. Riferimento della CLI

Salvo diversa indicazione, ogni comando riceve come primo argomento il percorso del vault. `keys-ng COMANDO --help` mostra tutte le opzioni.

| Comando | Scopo |
| --- | --- |
| `version`, `doctor`, `keys [--secret]` | Versione, diagnostica, elenco chiavi OpenPGP (senza vault) |
| `init` | Crea un vault |
| `list`, `search TESTO`, `show UUID` | Consulta i metadati (nessun segreto) |
| `add`, `edit UUID`, `delete UUID`, `move UUID CARTELLA` | Modifica le voci |
| `folder list/create/rename/move/delete` | Gestisce le cartelle |
| `password UUID [--copy]`, `otp UUID [--copy]`, `open UUID` | Usa le credenziali |
| `generate` | Genera una password |
| `import-inbox [--accept-unsigned] [--keep]`, `inbox-create` | Inbox |
| `trust list/add/remove` | Firmatari attendibili dell'Inbox |
| `policy show/accept/sign` | Autenticazione della policy del vault |
| `reindex`, `catalog-health` | Manutenzione |
| `lock --hard` | Arresta `gpg-agent` (la CLI non mantiene stato) |
| `import-keepassxc`, `migrate-legacy`, `export-entry`, `export-vault` | Importazione/esportazione |
| `desktop install/status/uninstall` | Integrazione nel menu applicazioni |

## 17. Limiti di sicurezza

Keys NG protegge il vault a riposo ed evita i file in chiaro, ma non può proteggere i segreti su un computer compromesso. Un malware che gira con il tuo utente può leggere memoria, appunti, tasti premuti o schermo, e può usare `gpg-agent` mentre tiene in cache la tua passphrase. Python non garantisce che i segreti vengano cancellati dalla memoria. Un ripristino coordinato dell'intero vault a uno stato precedente, firmato correttamente, non viene rilevato. L'analisi completa è in security/threat-model.md.

## Configurazione

Keys NG ha due tipi di configurazione:

- **Impostazioni dell'applicazione** (`config.toml`): per utente e per computer, mai dentro un vault, mai con segreti. Si modificano da *Impostazioni → Preferenze…* (`Ctrl+,`, GUI), con `F2` (TUI) o con un editor di testo.
- **Policy del vault** (`vault.json` + `vault.json.sig`): per vault, condivisa da tutti quelli che lo usano. Vedi user-guide.md §11 e security/vault-format.md.

`keys-ng doctor` mostra il percorso del file di impostazioni in uso. Lo sceglie `platformdirs`:

| Piattaforma | Percorso predefinito |
| --- | --- |
| Linux | `~/.config/keys-ng/config.toml` (rispetta `XDG_CONFIG_HOME`) |
| macOS | `~/Library/Application Support/keys-ng/config.toml` |
| Windows | `%LOCALAPPDATA%\Keys NG\keys-ng\config.toml` |

Lo stato di sicurezza locale (i pin della policy di ciascun vault) si trova nella cartella dati dell'utente (`~/.local/share/keys-ng/vault-policy-pins.json` su Linux). La variabile `KEYS_NG_STATE_DIR` permette di spostarlo, per esempio nei test.

### Riferimento

Un esempio completo è in `config.example.toml`.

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

### Diagnostica

La diagnostica serve per problemi di prestazioni o di ambiente. Registra l'avvio dei componenti, i nomi delle operazioni GnuPG, durate, codici di uscita e numero di byte, i tempi di lettura/decifratura/verifica dei record e i tempi di selezione nella GUI. Non registra mai password, nomi utente, URL, dati TOTP, contenuto degli appunti, campi decifrati, valori degli argomenti di GnuPG, impronte, UUID o titoli. Dopo aver cambiato queste impostazioni riavvia Keys NG; controlla un log prima di condividerlo e disattiva la diagnostica quando hai finito.
