# Modello delle minacce

Si applica a Keys NG 0.3.0: nucleo Python, CLI/TUI/GUI, backend GnuPG a processi, archiviazione del vault, helper degli appunti, lanciatori delle azioni, importazione/esportazione e pacchetti. Non pretende di proteggere un sistema operativo completamente compromesso.

## Beni da proteggere

- **Segreti:** password, segreti TOTP, note e campi personalizzati, chiavi OpenPGP private.
- **Integrità:** record, catalogo, albero delle cartelle e policy del vault (chi può leggere, quali firme valgono).
- **Disponibilità:** la possibilità di recuperare il vault con il solo GnuPG.

Impronte pubbliche, nomi file UUID, impostazioni e numero di record non sono segreti, ma rivelano metadati.

## Confini di fiducia

1. **Memoria del processo.** Voci decifrate, password generate e codici vivono in oggetti Python, Qt e Textual. Python non può azzerarli in modo deterministico.
2. **GnuPG, gpg-agent e pinentry.** Custodiscono le chiavi private e le passphrase in cache. Keys NG non tocca mai la passphrase.
3. **File del vault.** Record, catalogo e cartelle sono testo cifrato OpenPGP, di norma firmato. I file temporanei contengono solo testo cifrato.
4. **Policy del vault (`vault.json`).** Deve essere leggibile prima di qualsiasi decifratura, quindi è in chiaro. Dalla 0.3.0 è autenticata da `vault.json.sig` e da un pin su ciascun computer (vedi [vault-format.md](vault-format.md)).
5. **Stato locale fuori dal vault.** `config.toml` (preferenze) e il file dei pin della policy, entrambi nel profilo utente con permessi 0600.
6. **Appunti.** Una volta copiato, un segreto è esposto al servizio appunti del desktop e a eventuali gestori della cronologia.
7. **Programmi esterni.** Browser, client SSH e RDP e azioni comando girano fuori da Keys NG. Vengono avviati senza shell, ma opzioni OpenSSH come `ProxyCommand` avviano programmi per definizione.
8. **Ponte Flatpak verso l'host.** Il pacchetto Flatpak usa `flatpak-spawn --host` per raggiungere GnuPG, SSH e RDP dell'host. Insieme a `--filesystem=home`, la sandbox diventa una comodità di distribuzione, non un confine di sicurezza.

## Attaccanti

| Attaccante | Capacità | Protezione | Rischio residuo |
| --- | --- | --- | --- |
| Copia rubata del vault | Legge tutti i file, nessuna chiave privata | Cifratura OpenPGP di record, catalogo e cartelle | Metadati: numero di record, dimensioni, date, UUID, impronte in `vault.json` |
| Attaccante sulla sincronizzazione | Aggiunge, rimuove, sostituisce o ripropone file in un vault sincronizzato | Firme su record/catalogo/cartelle; legame record ↔ catalogo (SHA-256 + revisione); policy autenticata (dichiarazione firmata + pin locale); `reindex` non può abbassare la verifica | Ripristino coordinato dell'intero vault a uno stato precedente valido; cancellazione (negazione del servizio) |
| Chi deposita nell'Inbox | Scrive voci non firmate o firmate da sé in `inbox/` | Classificazione per firma; contano solo i firmatari attendibili del vault; le voci non firmate richiedono approvazione esplicita e vengono disinnescate (comandi, opzioni SSH, X11, URL non web, riferimenti rimossi) | L'utente può comunque approvare dati ingannevoli (titoli, host) |
| File di importazione malevolo | XML/KDBX di KeePassXC, record legacy, immagini QR costruiti ad arte | Rifiuto di DTD/entità (pre-analisi con expat), parser rigorosi, validazione del modello, dati simili a comandi conservati come testo | Difetti nei parser di librerie terze (expat, ZXing) |
| Utente locale con un altro account | Legge i file a cui ha accesso | Cartelle del vault `0700`, file `0600`, esportazioni private create `0600` | Amministratori, file system senza permessi POSIX |
| Chi si siede al computer | Usa la sessione sbloccata | Blocco automatico, il blocco fa dimenticare a `gpg-agent` le passphrase delle chiavi del vault, timeout degli appunti, password mostrate che si nascondono da sole | Finestra di tempo prima del blocco automatico; PIN della smartcard in cache in scdaemon |
| Malware con lo stesso utente | Legge memoria, appunti, tasti, usa l'agente | Nessuna significativa | Fuori ambito, come per ogni password manager |
| Autore fidato del vault | Firma record con azioni comando o opzioni SSH | Decisione esplicita di fiducia | Esegue ciò che è stato scritto: è autorizzazione, non iniezione |

## Obiettivi di sicurezza

- Nessun file con credenziali in chiaro nel funzionamento normale; le esportazioni in chiaro sono esplicite e create private.
- Nessuna gestione della passphrase in Python; nessun segreto negli argomenti dei processi o nell'ambiente.
- Nessuna shell nei percorsi di crittografia, importazione e avvio; gli argomenti dei lanciatori non possono diventare opzioni.
- Ogni oggetto cifrato è verificato rispetto alla policy autenticata del vault; in caso di incoerenza ci si ferma.
- Un indebolimento della policy (firme disattivate, nuovo destinatario, nuovo firmatario attendibile, nuovo firmatario) richiede una firma valida e più recente di una chiave già attendibile, oppure l'approvazione esplicita dell'utente.
- I contenuti non autenticati (voci Inbox non firmate, importazioni) non possono introdurre azioni eseguibili o riferimenti ai segreti di altre voci.
- Risoluzione dei riferimenti limitata e con controllo dei cicli.
- Resta possibile il recupero con il solo GnuPG.

## Fuori obiettivo e rischi residui

- Protezione da compromissione di root/kernel o da malware con lo stesso utente.
- Cancellazione garantita dei segreti dalla memoria di Python/Qt.
- Rimozione garantita dalla cronologia degli appunti sui desktop che non supportano un indicatore di riservatezza.
- Rilevamento di un ripristino coordinato dell'intero vault (servirebbe un contatore monotono fidato esterno al vault).
- Nascondere esistenza del vault, numero di record, dimensioni o momenti di aggiornamento.
- Fiducia al primo utilizzo: la prima volta che un computer apre un vault, la policy trovata viene registrata così com'è.
- Comportamento dei programmi esterni dopo che Keys NG ha passato loro un segreto.

## Da dove iniziare una revisione

`storage/policy.py`, `storage/vault.py`, `crypto/gpg_process.py`, `storage/inbox.py`, `services/actions.py`, `services/clipboard*.py`, `migration/keepassxc.py`, poi il codice GUI/TUI che visualizza testo non fidato. Il [manuale di revisione del codice](../reference/code-review-manual.md), generato automaticamente, descrive ogni funzione.
