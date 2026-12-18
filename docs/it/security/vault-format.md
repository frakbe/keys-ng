# Formato del vault 1.0

Il valore di schema serializzato è `1` per tutti gli oggetti. La versione 0.3.0 aggiunge un file facoltativo (`vault.json.sig`) e uno stato locale fuori dal vault. Non modifica nessun file esistente, quindi i vault restano leggibili dalle versioni precedenti. Le modifiche incompatibili devono usare un nuovo valore di schema e una migrazione esplicita.

## Struttura

```text
vault/
├── vault.json          policy in chiaro (formato congelato)
├── vault.json.sig      dichiarazione firmata della policy (0.3.0+, facoltativa)
├── catalog.gpg         catalogo di ricerca cifrato
├── folders.gpg         albero delle cartelle cifrato
├── records/<uuid>.gpg  una voce cifrata per file
└── inbox/<uuid>.gpg    depositi in attesa, non presenti nel catalogo
```

Su POSIX la radice, `records/` e `inbox/` vengono create con permessi `0700`; i file vengono scritti in modo atomico con permessi `0600` (file temporaneo con `O_EXCL`, `fsync`, `os.replace`, `fsync` della cartella). I file temporanei contengono sempre e solo testo cifrato o configurazione non segreta.

## `vault.json`

| Chiave | Tipo | Significato |
| --- | --- | --- |
| `schema` | `1` | Schema della configurazione. |
| `recipients` | elenco di impronte | Chiavi verso cui ogni oggetto è cifrato. |
| `signer` | impronta o `null` | Chiave che firma gli oggetti scritti da Keys NG. |
| `trusted_signers` | elenco di impronte | Impronte di chiavi primarie le cui firme sono accettate (record, catalogo, cartelle, voci Inbox). |
| `require_signature` | booleano | Rifiuta oggetti non firmati, con firma non valida o non attendibile. Se vero, `signer` e `trusted_signers` sono obbligatori. |
| `catalog_privacy` | `minimal` \| `standard` \| `full` | Cosa memorizza il catalogo (vedi sotto). |

L'insieme di chiavi è congelato: i lettori rifiutano chiavi sconosciute, perché le versioni precedenti alla 0.3.0 fallirebbero. I nuovi metadati di sicurezza stanno quindi in `vault.json.sig`.

## `vault.json.sig` (0.3.0)

Un messaggio OpenPGP *firmato*, non cifrato, prodotto con il `signer` del vault. Il contenuto è JSON canonico:

```json
{"purpose":"keys-ng-vault-policy","revision":3,"schema":1,"vault_json_sha256":"<hex>"}
```

Lega i byte esatti di `vault.json` a una revisione che aumenta ogni volta che Keys NG riscrive la policy. La verifica controlla quattro cose:

- la firma è valida;
- la chiave primaria di firma fa parte della policy già accettata da questo computer;
- l'hash corrisponde al `vault.json` attuale;
- la revisione è maggiore di quella accettata in precedenza.

Le versioni precedenti alla 0.3.0 ignorano il file. Se riscrivono `vault.json`, l'hash non corrisponde più e le versioni recenti trattano la modifica come non autenticata.

## Pin locale della policy (fuori dal vault)

Ogni computer conserva `vault-policy-pins.json` nella cartella dati dell'utente (`KEYS_NG_STATE_DIR` la sostituisce). Il file associa il percorso risolto del vault a destinatari, firmatario, firmatari attendibili, `require_signature`, revisione della dichiarazione e hash di `vault.json` accettati. Ha permessi 0600 e viene scritto in modo atomico.

All'apertura del vault il pin viene controllato così:

1. **Nessun pin:** la policy attuale viene registrata (fiducia al primo utilizzo).
2. **Nessun indebolimento:** il pin segue il file. Rimozioni e firme riattivate vengono adottate.
3. **Indebolimento** (firme disattivate, destinatario aggiunto, firmatario attendibile aggiunto, firmatario sostituito da una chiave non attendibile): accettato solo con una dichiarazione verificata come descritto sopra, oppure con l'approvazione esplicita dell'utente (`keys-ng policy accept`, finestra GUI/TUI). Altrimenti viene sollevato `VaultPolicyChanged` e non si decifra nulla.

Ogni computer registra la revisione verificata più alta della policy, anche dopo una restrizione dei permessi o una nuova firma sugli stessi dati. Se un computer ha visto la rimozione di un permesso, una revisione intermedia non può ripristinarlo automaticamente. Il comando di firma segnala chiavi mancanti ed errori di firma.

## Record

JSON UTF-8 canonico (chiavi ordinate, separatori compatti), cifrato verso tutti i destinatari e di norma firmato:

`schema`, `id` (UUID, uguale al nome del file), `title`, `kind`, `usernames[]`, `password` (stringa, `null` o riferimento sull'intero campo), `totp[]` (`secret`, `issuer`, `account_name`, `algorithm` SHA1/SHA256/SHA512, `digits` 6–8, `period` 5–300), `actions[]`, `tags[]`, `notes`, `custom_fields{}`, `folder_id`, `revision` (≥ 1), `created_at`, `updated_at`.

Azioni: `type` è `url`, `ssh`, `rdp` o `command`; `shell` deve essere falso. Le azioni SSH possono avere `ssh_x11_forwarding` (`off`/`X`/`Y`) e `ssh_options` (elenco argv senza `-p`, `-l`, `-X`, `-Y`, `-x`, `--`, `-o Port`, `-o User`). Le azioni RDP possono avere `rdp_domain`. Al momento dell'avvio vengono rifiutati host e nomi utente che iniziano con `-` o contengono spazi, e schemi URL non presenti in `[launchers.url] allowed_schemes`.

## Cartelle e catalogo

`folders.gpg`: `schema` e `folders[]` (`id`, `name` senza `/` o `\`, `parent_id`, date). I genitori devono esistere; i cicli sono rifiutati. Se manca, viene creata una cartella radice `Trash`.

`catalog.gpg`: `schema`, `items[]` e una copia di `folders`. Ogni elemento ha `id`, `title`, `kind`, `capabilities`, `revision`, `ciphertext_sha256`, `folder_id`, più campi che dipendono dalla privacy:

| Privacy | `tags` | `usernames`, `url_hosts` |
| --- | --- | --- |
| `minimal` | — | — |
| `standard` | sì | — |
| `full` | sì | sì |

Password e segreti TOTP non sono mai nel catalogo. Ogni lettura controlla quattro cose rispetto al catalogo firmato, e in caso di incoerenza si ferma:

- l'UUID contenuto nel record è uguale al nome del file;
- il record è presente nel catalogo;
- lo SHA-256 del testo cifrato corrisponde;
- la revisione corrisponde.

`reindex` applica la stessa policy di firma e rifiuta i record il cui UUID interno è diverso dal nome del file.

## Riferimenti

Riferimenti sull'intero campo `{REF:U@I:<uuid>}` (primo nome utente) e `{REF:P@I:<uuid>}` (password), UUID canonici o a 32 cifre esadecimali, solo nello stesso vault, ricorsivi fino a 32 livelli con rilevamento dei cicli.

## Voci dell'Inbox

Stesso contenuto dei record, cifrato verso i destinatari del vault. Classificazione: attendibile (firma valida della chiave primaria di un firmatario attendibile), firmatario non autorizzato, non firmata, firma non valida, non decifrabile, non valida.

- Le voci non firmate si importano solo con approvazione esplicita. Prima dell'importazione vengono rimossi azioni comando, opzioni SSH, inoltro X11, URL non `http(s)` e campi con riferimenti, che restano come testo in `notes`.
- Le voci importate vengono cifrate e firmate di nuovo secondo la policy del vault.

## Regole di compatibilità

- I lettori rifiutano valori di schema non supportati invece di tirare a indovinare.
- Dati aggiuntivi che i vecchi lettori non possono ignorare in sicurezza richiedono un nuovo schema.
- I nuovi metadati di sicurezza del vault vanno in file separati che i vecchi lettori ignorano, mai in `vault.json`.
