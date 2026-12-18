# Guida per sviluppatori

Questa guida spiega come è costruito Keys NG, quali regole lo mantengono sicuro e come modificarlo senza rischi. Il riferimento funzione per funzione è il [manuale di revisione del codice](../reference/code-review-manual.md), generato automaticamente; il formato su disco è in [../security/vault-format.md](../security/vault-format.md).

## Indice

1. [Modello mentale](#1-modello-mentale)
2. [Mappa del repository](#2-mappa-del-repository)
3. [Nucleo: modelli, vault, policy](#3-nucleo-modelli-vault-policy)
4. [Backend crittografico](#4-backend-crittografico)
5. [Servizi](#5-servizi)
6. [Interfacce](#6-interfacce)
7. [Importazione, esportazione, Inbox](#7-importazione-esportazione-inbox)
8. [Invarianti di sicurezza](#8-invarianti-di-sicurezza)
9. [Test](#9-test)
10. [Traduzioni e documentazione](#10-traduzioni-e-documentazione)
11. [Rilascio](#11-rilascio)
12. [Ricette](#12-ricette)

## 1. Modello mentale

> Un vault è una cartella di oggetti OpenPGP indipendenti. Python non tiene mai una chiave privata né una passphrase: costruisce JSON, chiede a GnuPG tramite pipe di cifrare/firmare o decifrare/verificare, e rifiuta tutto ciò la cui firma, il cui legame con il catalogo o la cui policy non tornano.

Tre interfacce (CLI, TUI Textual, GUI PySide6) condividono lo stesso nucleo. Le interfacce mostrano dati e raccolgono input; validazione e salvataggio stanno in `services/` e `storage/`, così GUI e TUI non possono divergere.

## 2. Mappa del repository

```text
src/keys_ng/
  models.py               Entry, Action, TotpConfig, Folder(Store), Catalog(Item) + validazione
  errors.py               gerarchia KeysNGError
  storage/
    vault.py              Vault: apertura, blocco, CRUD, cartelle, catalogo, riferimenti, reindex, controlli
    policy.py             autenticazione di vault.json: pin locali + vault.json.sig (0.3.0)
    config.py             VaultConfig (vault.json), insieme di chiavi congelato
    settings.py           AppSettings (config.toml)
    atomic.py             atomic_write_bytes / atomic_write_ciphertext / write_private_file
    inbox.py              esame, classificazione, disinnesco e importazione dei depositi Inbox
  crypto/
    backend.py            interfaccia CryptoBackend, DecryptionResult, KeyInfo
    gpg_process.py        GnuPG tramite argv + pipe, canale di status dedicato
    discovery.py          ricerca di gpg/gpgconf/gpg-connect-agent (PATH, host Flatpak, Gpg4win)
    factory.py            scelta del backend (adattatore GPGME disattivato)
  services/               actions (lanciatori), clipboard(+helper), entry_editor, passwords, totp,
                          qr, references, reference_info, ssh_options, standalone_export,
                          trusted_signers, vault_init, vault_sessions, policy_text, doctor, diagnostics
  migration/              keepassxc (importazione), keepassxc_export, legacy_parser, migrator
  platform/               host (avvio sull'host da Flatpak), paths, app_identity, desktop_integration
  cli/main.py  tui/main.py  gui/main.py (+ reference_widget.py, tag_selector.py)
  i18n/                   gestore gettext e cataloghi compilati
  help/{en,it}/           aiuto incluso nell'applicazione (generato, vedi §10)
tests/                    test pytest (unitari, modello dell'attaccante, GnuPG reale, TUI senza schermo)
tools/                    smoke test, controllo statico, generatore del manuale, sincronizzazione aiuto, traduzioni
docs/{en,it}/             documentazione; docs/release-notes/ per versione
packaging/                manifest Flatpak, script di build Windows/macOS
```

## 3. Nucleo: modelli, vault, policy

**Modelli** (`models.py`): dataclass con `validate()`. `Entry.from_bytes()` valida al caricamento. Uno schema diverso da `1` viene rifiutato. `Action.validate()` vieta `shell=True`, tipi sconosciuti e opzioni SSH che scavalcano i campi dedicati. I controlli al momento dell'avvio (schema URL, host simili a opzioni) stanno in `services/actions.py`, così i record vecchi con valori insoliti si caricano ancora.

**Apertura di un vault** (`Vault.__init__`):

1. `VaultConfig.read_raw()` / `from_bytes()` leggono `vault.json` (le chiavi sconosciute sono rifiutate).
2. `check_vault_policy()` lo confronta con il pin locale e con `vault.json.sig`. Solleva `VaultPolicyChanged` per un indebolimento non autenticato, a meno che `accept_policy_change=True`.
3. Vengono rimossi i file temporanei rimasti da scritture atomiche interrotte.

**Lettura**: `get_entry()` legge il file, `_decrypt()` (GnuPG + `_verify()` secondo `require_signature`/`trusted_signers`), `Entry.from_bytes()`, poi `_verify_record_binding()` (UUID interno = nome file, presenza nel catalogo, SHA-256 del testo cifrato e revisione).

**Scrittura**: `save_entry()` valida, cifra e firma, scrive il record in modo atomico, poi riscrive il catalogo. Gli aggiornamenti su più file non sono un'unica transazione; per il recupero esistono `catalog_health()` e `reindex()`. `reindex()` usa la stessa `_decrypt()` e rifiuta UUID diversi dal nome del file.

**Blocco**: `lock()` scarta le cache di catalogo e cartelle. Se `forget_passphrases_on_lock` è attivo chiama anche `crypto.forget_cached_passphrases(destinatari + firmatario)`, e gli errori finiscono in `last_lock_warning`. `lock(hard=True)` chiama `crypto.hard_lock()` (arresta gpg-agent). `unlock()` ricarica catalogo e cartelle.

**Policy** (`storage/policy.py`):

- `PolicyPinStore` è un file JSON 0600 in `state_dir()`; `KEYS_NG_STATE_DIR` ne cambia la posizione.
- `weakening_changes()` stabilisce cosa conta come indebolimento.
- `read_policy_statement()` / `sign_current_policy()` gestiscono la dichiarazione firmata.
- `save_vault_config()` è l'unico modo per scrivere `vault.json`: scrittura atomica, dichiarazione firmata, nuovo pin. Usa `Vault.save_config()`.

## 4. Backend crittografico

`CryptoBackend` definisce:

- `encrypt`, `decrypt`, `diagnose`;
- i facoltativi `list_keys`, `resolve_fingerprint`, `import_public_key`;
- `sign_message` / `verify_signed_message` (firmato, non cifrato);
- `forget_cached_passphrases`, `hard_lock`.

I metodi facoltativi si cercano con `getattr`, così i semplici sostituti usati nei test continuano a funzionare.

`GPGProcessBackend`:

- Passa sempre elenchi argv con `shell=False`, dati su stdin, `--batch --no-tty` e solo impronte complete.
- Legge gli status da una pipe dedicata (`--status-fd N` con `pass_fds`; `flatpak-spawn --forward-fd=N` con Flatpak). Su Windows li legge da stderr.
- `parse_signature_status()` richiede una sola identità di firma, rifiuta `BADSIG`/`ERRSIG`/`REVKEYSIG` e segnala `DECRYPTION_OKAY`.
- `decrypt()` richiede la cifratura; `verify_signed_message()` ne richiede l'assenza.
- `forget_cached_passphrases()` trova i keygrip con `--with-keygrip --list-secret-keys` e invia `CLEAR_PASSPHRASE --mode=normal` a `gpg-connect-agent`.
- `encrypt()` usa `--trust-model always` perché i destinatari arrivano dalla policy autenticata, mai da input dell'utente al momento della cifratura.

## 5. Servizi

- `actions.py`: `launch_action()` e i lanciatori SSH/RDP per piattaforma. `safe_url()` applica `[launchers.url] allowed_schemes` e rifiuta percorsi locali/UNC; `_check_argument()` rifiuta host e nomi utente simili a opzioni; SSH riceve `--` prima della destinazione; su Linux la password RDP va sullo stdin di FreeRDP.
- `clipboard.py` / `clipboard_helper.py`:
  - Il percorso Qt marca gli appunti con un token di proprietà, l'indicatore KDE e i formati di riservatezza di Windows; `clear_owned_qt_clipboard()` cancella solo i contenuti di Keys NG.
  - Il percorso CLI/TUI avvia un helper separato che scrive con gli strumenti nativi (`wl-copy`, `xclip`, `xsel`, `pbcopy`, `DataObject` di PowerShell), verifica rileggendo e, allo scadere del tempo, cancella solo se il valore non è cambiato.
- `entry_editor.py`: `EntryDraft` ↔ `Entry`, comune a GUI e TUI; valida host e porte.
- `references.py` / `reference_info.py`: lettura di `{REF:…}`; descrizione delle catene di riferimenti senza restituire segreti.
- `policy_text.py`: descrizioni tradotte delle modifiche di policy e testo di esame dell'Inbox.
- `vault_init.py`: creazione condivisa dei vault con test crittografico; `vault_sessions.py`: più vault aperti nella TUI.

## 6. Interfacce

- **CLI** (`cli/main.py`): `build_parser()` + `run()`. Senza stato: ogni comando apre il vault. `keys-ng policy show|accept|sign` gestisce le modifiche di policy.
- **TUI** (`tui/main.py`): tutto è definito dentro `main()` perché Textual è facoltativo. `open_vault_in_terminal()` chiede conferma delle modifiche di policy prima di avviare l'app; `_finish_open_vault()` usa una `ConfirmScreen` al suo interno. `KeysApp.on_event` registra l'attività e `_check_auto_lock()` gira ogni 5 s. Il testo dinamico passa da `escape_markup()` o `Static(..., markup=False)`.
- **GUI** (`gui/main.py`): le classi sono definite dentro `main()` perché PySide6 resti facoltativo. `Window.open_vault()` gestisce `VaultPolicyChanged` con `confirm_policy_change()`. `VaultPane` contiene un vault, il suo timer di blocco automatico e il pannello dei dettagli, compreso il pulsante *Mostra* (`toggle_password_visibility`, `_mask_password`, `_reveal_timer`). Le etichette che mostrano dati del vault usano `Qt.TextFormat.PlainText`.

Dividere `gui/main.py` (≈2.400 righe) e `tui/main.py` (≈1.800) in moduli è il principale lavoro di manutenibilità ancora da fare.

## 7. Importazione, esportazione, Inbox

- **Importazione KeePassXC:**
  - `_reject_dtd()` analizza prima l'XML con expat, poi ElementTree lo legge.
  - L'importazione avviene in due passaggi: prima si raccolgono albero e UUID, poi si assegnano gli UUID di destinazione e si riscrivono e verificano i riferimenti.
  - URL e campi simili a comandi finiscono nelle Note.
  - I file KDBX si leggono tramite `keepassxc-cli export --format xml` su una pipe.
- **Esportazioni:** `write_export()` usa `write_private_file()`, che crea il file 0600 prima del primo byte.
- **Inbox:**
  - `inspect_inbox_item()` decifra e classifica ogni voce e riempie `risks` con `untrusted_content()`.
  - `import_inbox_item()` rifiuta firme non valide o non autorizzate, chiama `neutralize_untrusted_content()` per le voci non firmate approvate, salva tramite `Vault.save_entry()` e solo dopo elimina il file d'origine.

## 8. Invarianti di sicurezza

Ogni modifica deve rispettarle. I revisori dovrebbero rifiutare una pull request che ne viola una.

1. Niente `shell=True`, `eval`/`exec`/`compile`, `os.system`, `os.popen` (`tools/security_static_check.py`).
2. Nessun segreto in argv, variabili d'ambiente, log, tooltip o messaggi di eccezione.
3. Nessun segreto in chiaro su disco, salvo esportazioni esplicite confermate dall'utente e create 0600.
4. Ogni scrittura di file del vault passa da `storage/atomic.py`; `vault.json` solo da `save_vault_config()`.
5. Tutto ciò che si decifra dal vault passa da `_verify()`. Nulla può abbassare la verifica, compresi `reindex`, i percorsi di importazione e gli strumenti di recupero.
6. I nuovi metadati di sicurezza del vault non vanno mai in `vault.json` (le versioni precedenti li rifiuterebbero).
7. I dati che arrivano da fuori dalla fiducia del vault (Inbox non firmata, importazioni, QR, appunti) vengono validati, e le parti eseguibili o i riferimenti incrociati vengono disinnescati o mostrati prima all'utente.
8. I programmi esterni ricevono elenchi argv; i valori interpretabili come opzioni sono rifiutati o seguono `--`.
9. Il testo non fidato viene mostrato come testo semplice (`PlainText` in Qt, markup Rich protetto).
10. Il comportamento di GUI e TUI viene da servizi comuni, non da logica duplicata.

## 9. Test

```bash
pip install -e '.[gui,tui]' pytest
QT_QPA_PLATFORM=offscreen python -m pytest -q
python tools/security_static_check.py
QT_QPA_PLATFORM=offscreen python tools/smoke_gui.py
python tools/smoke_gpg.py
```

- `tests/conftest.py` isola `KEYS_NG_STATE_DIR` per ogni test.
- **Test con modello dell'attaccante:** `test_vault_policy_authentication.py`, `test_untrusted_input_hardening.py`.
- **GnuPG reale:** `test_gpg_backend_real.py` genera chiavi usa e getta e viene saltato se manca `gpg`.
- **TUI senza schermo:** `test_tui_pilot_security.py` pilota l'app reale con il pilot di Textual.
- **GUI:** `tools/smoke_gui.py` pilota la finestra reale offscreen.
- I test delle milestone precedenti (`test_m1*.py`) verificano in parte il testo del sorgente. Per il lavoro nuovo preferisci test sul comportamento.
- La CI (`.github/workflows/ci.yml`) esegue tutto questo con Python 3.11–3.13 a ogni push e pull request.

## 10. Traduzioni e documentazione

L'inglese è la lingua sorgente. Dopo aver modificato stringhe visibili all'utente:

```bash
pybabel extract -F babel.cfg -o locales/keys-ng.pot src
pybabel update -i locales/keys-ng.pot -d locales -D keys-ng --no-fuzzy-matching
# traduci i msgstr vuoti (tools/it_translations_0_3.py è un esempio automatizzato)
pybabel compile -d locales -D keys-ng
cp locales/it/LC_MESSAGES/keys-ng.{po,mo} src/keys_ng/i18n/locales/it/LC_MESSAGES/
cp locales/keys-ng.pot src/keys_ng/i18n/locales/
```

La documentazione esiste in inglese e in italiano con la stessa struttura (`docs/en`, `docs/it`). Aggiorna entrambe nella stessa pull request. L'aiuto integrato (`src/keys_ng/help/{en,it}/README.md`, `SECURITY.md`) è generato da `docs/<lingua>/user-guide.md` e dai `SECURITY*.md` della radice con `python tools/sync_help.py`; un test fallisce se divergono. I manuali di revisione sono generati da `python tools/generate_code_review_manual.py`, e un test fallisce se un simbolo Python non è documentato.

## 11. Rilascio

1. Aggiorna `__version__`, `[tool.briefcase] version` e la metainfo Flatpak.
2. Scrivi `docs/release-notes/X.Y.Z.md` (inglese e italiano) e aggiorna `CHANGELOG*.md`.
3. Rigenera manuali e aiuto; completa il catalogo italiano.
4. Segui [../security/release-checklist.md](../security/release-checklist.md).
5. Crea il tag `vX.Y.Z` e pubblicalo. `release.yml` esegue test, build, smoke test, attestazione e pubblicazione.

## 12. Ricette

**Nuovo campo di una voce.** Aggiungilo a `Entry` (con un valore predefinito, così i record vecchi si caricano), a `validate()`, a `EntryDraft` e `build_entry_from_draft()`, a entrambi gli editor, a importazione/esportazione KeePassXC se serve, a `vault-format.md` e ai test. Mettilo nel catalogo solo se non è segreto.

**Nuovo tipo di azione.** Estendi `Action.validate()`, aggiungi un lanciatore in `actions.py` con esecuzione solo tramite argv e controllo degli argomenti, decidi come lo tratta `untrusted_content()` e aggiungi test che provino a fargli eseguire un programma.

**Nuova impostazione.** Aggiungila a `AppSettings` (campo, `load()`, `save()`), a `config.example.toml`, a entrambe le finestre delle preferenze, a `configuration.md` nelle due lingue e a un test di andata e ritorno.

**Modifiche alla crittografia.** Mantieni la semantica di `CryptoBackend`: `decrypt()` solo per dati cifrati, firmatario indicato come impronta della chiave primaria, nessuna passphrase in Python. Esegui `test_gpg_backend_real.py` e `smoke_gpg.py`.

Il push del tag di versione avvia il workflow di rilascio. In alternativa, un push su main che aggiorna il file di versione Python e ha come titolo esatto del commit `Release vX.Y.Z` pubblica quel commit dopo gli stessi test e crea il relativo tag.
