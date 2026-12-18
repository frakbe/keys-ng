# Revisioni di sicurezza

Questo documento raccoglie le revisioni di sicurezza di Keys NG: cosa è stato corretto e quali rischi restano. Nessuna è un audit indipendente: sono revisioni tecniche interne. Il pacchetto per la revisione esterna è in [external-review.md](external-review.md).

## Stato

| Versione | Revisione | Esito |
| --- | --- | --- |
| 0.1.18 (M1.18) | Revisione interna di invocazione crittografica, integrità, scritture su file, parser, lanciatori | SR-117-01…04 corretti |
| 0.2.2 / 0.2.3 | Revisione del codice assistita (dicembre 2026) | 1 rilievo alto, 4 medi, 5 bassi, 3 informativi |
| 0.3.0 | Correzioni della revisione 0.2.2/0.2.3, con test che simulano l'attaccante | Tutti i rilievi corretti o documentati come rischio accettato (sotto) |

## Revisione della 0.2.2/0.2.3 e correzioni nella 0.3.0

Metodo: lettura manuale dell'intero sorgente, Bandit e il controllo AST del progetto, prove di concetto con GnuPG 2.4 reale e chiavi usa e getta. Ogni correzione ha test di regressione: `tests/test_vault_policy_authentication.py`, `tests/test_untrusted_input_hardening.py`, `tests/test_gpg_backend_real.py`, `tests/test_tui_pilot_security.py`, `tests/test_clipboard_privacy.py` e `tools/smoke_gpg.py`.

### SR-030-01 (Alto) — la policy del vault non era autenticata

**Problema.** `vault.json` è in chiaro e decide se le firme vengono verificate (`require_signature`) e di chi sono le firme valide (`trusted_signers`). Chi poteva scrivere in un vault sincronizzato poteva:

1. impostare `require_signature` a falso;
2. sostituire un record con uno non firmato, cifrato con la chiave pubblica del proprietario (per esempio una voce SSH con `ProxyCommand`).

Il proprietario vedeva un "hash mismatch" ed eseguiva il `reindex` indicato dalla documentazione, che adottava il record contraffatto. Verificato con una prova di concetto.

**Correzione.** Aggiunto `storage/policy.py`:

- **Pin per computer.** Ogni computer registra la policy che ha accettato per ciascun vault (fiducia al primo utilizzo).
- **Dichiarazione firmata.** `vault.json.sig` è una dichiarazione firmata dal firmatario del vault che lega i byte esatti di `vault.json` a una revisione crescente.
- **Indebolimento solo con prova.** Una modifica che indebolisce viene accettata solo con una dichiarazione valida e più recente di una chiave già attendibile, oppure con l'approvazione esplicita dell'utente.
- **Reindex più sicuro.** `reindex` applica la stessa verifica delle letture normali e rifiuta i record il cui UUID non corrisponde al nome del file.

Il formato di `vault.json` non cambia, quindi le versioni precedenti aprono ancora il vault.

### SR-030-02 (Medio) — si potevano aggiungere destinatari in `vault.json`

**Problema.** Aggiungere un'impronta a `recipients` rendeva leggibile da quella chiave ogni salvataggio successivo. `encrypt()` usa `--trust-model always`, quindi veniva accettata qualsiasi chiave presente nel portachiavi dell'utente. Verificato con una prova di concetto.

**Correzione.** Coperta da SR-030-01: un nuovo destinatario è un indebolimento. `import_public_key` restituisce ora solo le chiavi che GnuPG dichiara importate (`IMPORT_OK`), quindi la finestra di esportazione autonoma non preseleziona più una chiave estranea.

### SR-030-03 (Medio) — le voci Inbox non firmate potevano contenere parti eseguibili e riferimenti ad altre voci

**Problema.** Un deposito non firmato poteva contenere:

- opzioni SSH `ProxyCommand`/`LocalCommand`;
- azioni comando;
- inoltro X11;
- URL non web;
- `{REF:P@I:<uuid>}` insieme a un'azione RDP verso un host dell'attaccante. Su Linux FreeRDP avrebbe inviato a quell'host la password risolta di un'altra voce.

Prima dell'importazione la GUI mostrava solo titolo, nome utente, stato e firmatario.

**Correzione.**

- GUI e TUI mostrano la voce completa, con azioni, opzioni, riferimenti e un elenco dei rischi.
- Le voci non firmate vengono importate disinnescate: quelle parti sono rimosse e conservate come testo nelle Note. Le voci firmate da firmatari attendibili restano invariate.
- Il testo dell'Inbox viene visualizzato come testo semplice: `PlainText` in Qt e markup Rich protetto nella TUI, anche per titoli, note e nomi di cartella.

### SR-030-04 (Medio) — schemi URL e argomenti dei lanciatori non validati

**Problema.**

- `webbrowser.open()` riceveva qualunque stringa. Su Windows usa `os.startfile`, quindi percorsi locali o UNC potevano essere eseguiti.
- Host o nomi utente SSH che iniziavano con `-` venivano passati prima della destinazione, senza separatore `--`.

**Correzione.**

- Le azioni URL aprono solo gli schemi ammessi (`[launchers.url] allowed_schemes`, predefiniti `http`/`https`). Percorsi locali e UNC sono rifiutati, e gli host senza schema diventano `https://`.
- SSH e RDP rifiutano host o nomi utente che iniziano con `-` o contengono spazi o caratteri di controllo. Anche l'editor valida gli host.
- `ssh` riceve `--` prima della destinazione.

### SR-030-05 (Medio) — blocco normale e blocco automatico non richiedevano la passphrase

**Problema.** `Vault.lock(False)` svuotava solo le cache di Keys NG, e lo sblocco riusava la passphrase in cache in `gpg-agent`: chi si sedeva al computer poteva premere `Ctrl+P`. La TUI salvava `auto_lock_timeout` ma non lo applicava.

**Correzione.**

- Il blocco normale invia a `gpg-agent` `CLEAR_PASSPHRASE --mode=normal <keygrip>` solo per le chiavi destinatarie e di firma del vault. È l'impostazione `lock_clears_passphrase_cache`, attiva per default.
- La TUI implementa il blocco automatico: chiude editor e finestre, poi blocca tutti i vault aperti.
- Gli errori nello svuotare la cache sono segnalati nella barra di stato.

### SR-030-06 (Basso) — cronologia appunti e sincronizzazione cloud su Windows

**Problema.** I segreti copiati finivano nella cronologia `Win+V` e potevano essere caricati negli appunti cloud.

**Correzione.**

- Le copie Qt aggiungono `ExcludeClipboardContentFromMonitorProcessing`, `CanIncludeInClipboardHistory=0` e `CanUploadToCloudClipboard=0`. L'helper PowerShell costruisce un `DataObject` equivalente. In caso di errore l’helper può riprovare con i formati protetti di Qt.
- Il blocco svuota gli appunti solo se contengono ancora un segreto di Keys NG.

### SR-030-07 (Basso) — filtro DOCTYPE aggirabile nell'importazione XML di KeePassXC

**Problema.** `<!DOCTYPE` veniva cercato solo nei primi 8 KiB, quindi un riempitivo o la codifica UTF-16 aggiravano il controllo. Una prova di concetto ha ottenuto l'espansione di un'entità interna.

**Correzione.** L'XML viene prima analizzato con expat. Gli handler rifiutano dichiarazioni DOCTYPE, di entità, di entità non analizzate e di notazioni, in qualsiasi punto e codifica.

### SR-030-08 (Basso) — lettura degli status di GnuPG

**Problema.**

- `--status-fd 2` mescolava le righe di status con i messaggi diagnostici.
- Valeva l'ultimo `VALIDSIG`.
- `decrypt()` accettava dati firmati ma non cifrati.
- `REVKEYSIG` non era considerato.

GnuPG 2.4 neutralizzava i tentativi di iniezione provati, quindi si tratta di difesa in profondità.

**Correzione.**

- Su POSIX gli status arrivano su una pipe dedicata (`--forward-fd` con Flatpak).
- Una sola identità di firma deve produrre `VALIDSIG`; `BADSIG`, `ERRSIG` e `REVKEYSIG` invalidano il risultato.
- `decrypt()` richiede `DECRYPTION_OKAY`, e il nuovo `verify_signed_message()` ne richiede l'assenza.
- Le capacità delle chiavi si leggono dai flag utilizzabili (maiuscoli).

### SR-030-09 (Basso) — l'importazione di chiavi pubbliche preselezionava la chiave sbagliata

**Problema.** La finestra di esportazione autonoma considerava "importate" tutte le chiavi del portachiavi e preselezionava la prima.

**Correzione.** Coperta da SR-030-02 (`IMPORT_OK`).

### SR-030-10 (Basso) — scritture non atomiche o brevemente leggibili

**Problema.**

- Le esportazioni XML in chiaro venivano scritte con i permessi dell'umask e solo dopo portate a `0600`.
- `trusted_signers` riscriveva `vault.json` in modo non atomico.

**Correzione.**

- Le esportazioni vengono aperte `0600` (e i permessi reimpostati se il file esisteva) prima del primo byte.
- `vault.json` viene scritto con l'helper atomico.

### Informativi

- **Flatpak.** `--talk-name=org.freedesktop.Flatpak` e `--filesystem=home` fanno sì che la sandbox non sia un confine di sicurezza. Ora lo dicono il modello delle minacce e la guida ai pacchetti.
- **Catena di distribuzione.**
  - Le Actions sono fissate per SHA del commit e il checkout non conserva le credenziali.
  - Un solo workflow di release, guidato dai tag, sostituisce nove copie per versione e pubblica attestazioni di provenienza SLSA.
  - Un workflow di CI esegue tutti i test a ogni push e pull request.
  - I file generati `*.egg-info` sono stati tolti dal controllo di versione.
- **Rollback.** Un ripristino coordinato dell'intero vault resta non rilevato (vedi sotto).

### Altri difetti trovati durante le correzioni

- La 0.2.3 chiamava `VaultPane.reset_auto_lock_timer()` dopo il salvataggio delle preferenze, ma il metodo esisteva solo su `main`. I due commit di `main` (`c2a56d9`, `e3ff714`) sono stati integrati.
- 186 delle 453 stringhe dell'interfaccia della 0.2.3 non avevano traduzione italiana (Inbox, generatore, importazione KeePassXC, firmatari attendibili, gran parte delle schermate TUI); ora sono tradotte, insieme alle 52 nuove stringhe della 0.3.0.

## Revisione interna M1.18 (storica)

- **SR-117-01:** `get_entry()` lega ogni record al catalogo firmato (UUID interno, presenza nel catalogo, SHA-256 del testo cifrato, revisione).
- **SR-117-02:** le cartelle del vault sono create `0700` indipendentemente dall'umask.
- **SR-117-03:** `require_signature` richiede un firmatario e almeno un firmatario attendibile.
- **SR-117-04:** il backend GnuPG accetta solo impronte complete di 40 o 64 cifre esadecimali.

## Durata dei segreti in memoria

La decifratura crea per forza testo in chiaro nella memoria del processo. Oggetti che contengono segreti:

- `DecryptionResult.plaintext` (bytes);
- `Entry.password` e `TotpConfig.secret` (str);
- riferimenti risolti;
- password generate e codici TOTP;
- testo dei widget Qt/Textual, inclusa una password mostrata con *Mostra* e i campi dell'editor;
- dati MIME degli appunti;
- la pipe stdin dell'helper degli appunti.

Cosa fa Keys NG:

- nessun record decifrato viene scritto su disco;
- il catalogo non contiene mai password né segreti TOTP;
- le cache di catalogo e cartelle vengono scartate al blocco, e il nucleo non tiene in cache le voci;
- al blocco gli editor vengono chiusi e le password mostrate nascoste;
- i segreti non compaiono mai negli argomenti dei processi né nell'ambiente;
- le passphrase restano in GnuPG.

Cosa Python non può fare: gli oggetti immutabili `str`/`bytes` non si possono cancellare sul posto. La decodifica JSON e i widget creano copie la cui durata dipende da CPython e Qt. Non si dichiara alcuna garanzia di `secure_zero()`; chi legge la memoria con lo stesso utente è fuori dalla garanzia di riservatezza.

Possibili sviluppi:

- meno conversioni `bytes`↔`str`;
- un buffer mutabile per i segreti, limitato ai punti in cui riduce davvero le copie;
- esperimenti empirici sulla memoria per ciascun sistema operativo, tenuti separati dalle garanzie formali.

## Rischi accettati

| Rischio | Perché resta | Mitigazione |
| --- | --- | --- |
| Ripristino coordinato dell'intero vault | Le firme provano l'autenticità, non l'attualità | Servirebbe un contatore monotono fidato esterno al vault; il recupero offline deve continuare a funzionare |
| Fiducia al primo utilizzo della policy | Un computer non può conoscere la policy prima di vederla | Prima apertura da una copia fidata; `keys-ng policy show` |
| Compromissione dello stesso utente | Memoria, appunti e agente condivisi | Blocco, blocco automatico, blocco completo; fuori ambito |
| Gestori degli appunti su Linux/macOS | Nessun indicatore standard per gli helper nativi | Timeout brevi; disattivare la cronologia |
| Azioni eseguibili fidate | `ProxyCommand` e azioni comando sono funzionalità | Solo i firmatari attendibili possono scriverle; le voci non firmate vengono disinnescate |
| Accesso all'host del Flatpak | Serve per GnuPG/SSH/RDP dell'host | Documentato; dove serve una vera sandbox preferire il pacchetto wheel |

## 0.3.1

Ogni computer registra la revisione verificata più alta della policy, anche dopo una restrizione dei permessi o una nuova firma sugli stessi dati. Se un computer ha visto la rimozione di un permesso, una revisione intermedia non può ripristinarlo automaticamente. Il comando di firma segnala chiavi mancanti ed errori di firma.

L’importazione di depositi Inbox non firmati sposta nelle Note i riferimenti di tutti gli username. Il blocco della TUI nasconde i titoli delle voci e delle cartelle. Su Windows la copia richiede un metodo che escluda i segreti dalla cronologia e dalla sincronizzazione cloud.
