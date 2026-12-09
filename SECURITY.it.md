# Sicurezza

*[English](SECURITY.md)*

Keys NG 0.3.0 è una alpha utilizzabile. Ha avuto revisioni interne ([security-review.md](docs/it/security/security-review.md)) ma **nessun audit indipendente**. Non usarla come unico archivio delle tue password.

## Segnalare una vulnerabilità

Segnala in privato tramite *Report a vulnerability* di GitHub (scheda Security del repository) o contattando direttamente il maintainer. Indica versione, sistema operativo, versione di GnuPG e passi per riprodurre il problema. **Non** includere mai credenziali reali, chiavi private, segreti TOTP o dati decifrati del vault. Solo l'ultima release riceve correzioni.

## Garanzie di progetto

- **Niente in chiaro su disco.** Nel funzionamento normale le voci decifrate non vengono mai scritte su disco. Le esportazioni esplicite in chiaro vengono create leggibili solo da te.
- **Le passphrase restano in GnuPG.** Python non chiede, non salva e non inoltra mai la passphrase della chiave privata; se ne occupano GnuPG, `gpg-agent` e pinentry.
- **Nessuna shell.** I percorsi di crittografia, importazione e avvio non usano mai una shell. I segreti non compaiono mai negli argomenti dei processi, nelle variabili d'ambiente o nei log.
- **Un oggetto cifrato per voce.** Ogni credenziale è un oggetto OpenPGP indipendente. Anche catalogo e cartelle sono cifrati. Password e segreti TOTP non sono mai nel catalogo.
- **Firme e legame con il catalogo.** I vault firmati rifiutano firme mancanti, non valide o non attendibili. Ogni record è legato al catalogo firmato tramite UUID, SHA-256 del testo cifrato e revisione.
- **Policy del vault autenticata.** La policy (destinatari, firmatario, firmatari attendibili, obbligo di firma) è autenticata da una dichiarazione firmata e da un pin su ogni computer. Indebolirla richiede una firma valida più recente o un'approvazione esplicita.
- **Input non fidato disinnescato.** I depositi Inbox non firmati non possono portare azioni eseguibili né riferimenti ad altre voci. I file di importazione non possono dichiarare entità XML.
- **Lanciatori vincolati.** Le azioni URL aprono solo `http(s)` (configurabile). SSH e RDP rifiutano argomenti che potrebbero valere come opzioni.
- **Il blocco blocca davvero.** Il blocco fa dimenticare le passphrase in cache delle chiavi del vault, e il blocco automatico funziona sia nella GUI sia nella TUI.

## Limiti noti

- Python non garantisce la cancellazione dei segreti dalla memoria.
- I gestori degli appunti su Linux e macOS possono conservarne copie.
- Un ripristino coordinato dell'intero vault a uno stato precedente, firmato correttamente, non viene rilevato.
- La prima volta che un computer apre un vault, si fida della policy che trova.
- I conflitti tra più autori su cartelle sincronizzate non vengono riconciliati automaticamente.
- Malware con il tuo utente, o con privilegi di root, è fuori ambito.
- Il pacchetto Flatpak delega all'host e non è una sandbox.

Analisi completa: [modello delle minacce](docs/it/security/threat-model.md), [formato del vault](docs/it/security/vault-format.md), [pacchetto per la revisione esterna](docs/it/security/external-review.md), [checklist di rilascio](docs/it/security/release-checklist.md).
