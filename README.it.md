# Keys NG

*[English](README.md)*

Keys NG è un password manager OpenPGP pensato per chi usa già GnuPG. Ogni credenziale è salvata come file OpenPGP cifrato (e firmato) a sé stante, così un vault può stare in qualsiasi cartella sincronizzata e si può sempre recuperare con il solo `gpg`. È la riscrittura di nuova generazione del password manager Bash **Keys** dello stesso autore.

**Keys NG GUI**
![Keys NG GUI](images/keys-ng-gui.png)

**Keys NG TUI**
![Keys NG TUI](images/keys-ng-tui.png)

> **Stato — 0.3.0, alpha utilizzabile.** Non ancora verificata da revisori indipendenti. Tieni un backup provato e una via di recupero indipendente, e non usarla ancora come unico archivio delle tue password. Vedi [SECURITY.it.md](SECURITY.it.md).

## In breve

- **Un file cifrato per ogni voce.** Catalogo di ricerca e albero delle cartelle cifrati; i nomi dei file sono UUID opachi.
- **La crittografia la fa GnuPG.** Keys NG non vede mai la tua passphrase; smartcard e YubiKey funzionano tramite `gpg-agent`.
- **Vault firmati.** Record, catalogo e la stessa policy del vault sono firmati. Una modifica a chi può leggere il vault, o a quali firme valgono, deve essere firmata o approvata esplicitamente su ogni computer.
- **Tre interfacce sullo stesso nucleo:**
  - GUI PySide6 con più vault in schede;
  - TUI Textual per il terminale;
  - CLI utilizzabile negli script.
- **Funzioni quotidiane:**
  - cartelle, tag e Cestino;
  - generatore di password e TOTP (URI, segreto o QR);
  - riferimenti UUID tra voci compatibili con KeePassXC;
  - *Mostra password* senza aprire l'editor.
- **Avvio con un tasto:** apre siti web, SSH (con jump host, tunnel, X11) e RDP; i programmi non vengono mai avviati tramite una shell.
- **Inbox:** i collaboratori possono inviarti voci cifrate conoscendo solo la tua chiave pubblica. I depositi non firmati vengono disinnescati prima dell'importazione.
- **Importazione ed esportazione:**
  - importazione da KeePassXC (KDBX o XML) e dal Keys originale;
  - esportazione in XML KeePassXC o come voci cifrate autonome.
- **Pulizia degli appunti** che rimuove solo ciò che ha copiato Keys NG e tiene i segreti fuori dalla cronologia appunti di Windows.
- **Interfaccia e documentazione** in italiano e inglese.

## Avvio rapido

Serve GnuPG già installato, con una coppia di chiavi (`gpg --full-generate-key` o Kleopatra).

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install 'keys-ng[gui,tui,qr]'
keys-ng doctor

keys-ng-gui                 # poi Vault → Nuovo vault…
# oppure
keys-ng keys --secret       # impronte complete
keys-ng init ~/vaults/personale --recipient IMPRONTA --signer IMPRONTA
keys-ng add ~/vaults/personale --title Esempio --username alice --url https://example.org
keys-ng search ~/vaults/personale esempio
keys-ng password ~/vaults/personale UUID_VOCE --copy
```

Da una copia dei sorgenti usa `pip install -e '.[gui,tui,qr]'`. I pacchetti nativi (Flatpak, MSI, DMG) sono descritti nella [guida ai pacchetti](docs/it/development/packaging.md).

## Documentazione

| | |
| --- | --- |
| [Guida utente](docs/it/user-guide.md) | Installazione, uso quotidiano, scorciatoie, riferimento CLI, uso su più computer, importazione/esportazione |
| [Configurazione](docs/it/configuration.md) | Tutte le impostazioni di `config.toml` |
| [Modello di sicurezza](SECURITY.it.md) · [Modello delle minacce](docs/it/security/threat-model.md) · [Formato del vault](docs/it/security/vault-format.md) | Cosa è protetto, da chi e com'è fatto su disco |
| [Revisioni di sicurezza](docs/it/security/security-review.md) | Rilievi e correzioni, rischi accettati |
| [Guida per sviluppatori](docs/it/development/developer-guide.md) | Architettura, invarianti, test, rilasci |
| [Registro delle modifiche](CHANGELOG.it.md) · [Roadmap](ROADMAP.it.md) | Storia e piani |

Tutti i documenti sono disponibili anche in inglese in [`docs/en/`](docs/en/README.md).

## Licenza

GPL-3.0-or-later. Autore: **Franco 'frakbe' Bersani**, autore del progetto Keys originale. Vedi [LICENSE](LICENSE) ([note in italiano](LICENSE.it.md)).
