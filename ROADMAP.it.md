# Roadmap

*[English](ROADMAP.md)* · Ciò che è già stato rilasciato è nel [registro delle modifiche](CHANGELOG.it.md).

## A che punto è Keys NG (0.3.0)

Alpha utilizzabile con tutte le funzioni previste:

- record OpenPGP per singola voce, catalogo e cartelle cifrati, policy del vault firmata;
- GUI, TUI e CLI con le stesse funzioni;
- Inbox, riferimenti, TOTP, lanciatori;
- importazione/esportazione KeePassXC;
- italiano e inglese.

I rilievi della revisione di dicembre 2026 sono corretti. Il lavoro che resta riguarda soprattutto verifica e garanzie, più che nuove funzioni.

## Prossimi passi: verso una beta

- [ ] Revisione del codice e audit di sicurezza esterni e indipendenti ([pacchetto](docs/it/security/external-review.md)).
- [ ] Verifica su macchine pulite di Flatpak, MSI per Windows e DMG per macOS; installer Windows firmato; app macOS firmata e notarizzata.
- [ ] CI anche su Windows e macOS, oltre a Linux.
- [ ] Matrice di test per smartcard / YubiKey (compresa l'interazione del blocco con `scdaemon`).
- [ ] Dividere `gui/main.py` e `tui/main.py` in moduli; sostituire i test rimasti sul testo del sorgente con test sul comportamento.
- [ ] Fuzzing dei parser JSON, catalogo, URI, XML e legacy.
- [ ] Ruff, Bandit, pip-audit e Semgrep nella CI.

## Più avanti

- [ ] Protezione dal ripristino dell'intero vault (stato monotono fidato fuori dal vault, senza compromettere il recupero offline).
- [ ] Rilevamento e riconciliazione dei conflitti per vault sincronizzati con più autori.
- [ ] Backend GPGME nativo facoltativo, quando i pacchetti saranno verificati su tutte le piattaforme.
- [ ] Indicatori di riservatezza degli appunti per gli helper nativi Linux/macOS, dove la piattaforma li supporta.
- [ ] Verifica delle traduzioni (pseudo-lingua, controlli di impaginazione), altre lingue.
- [ ] Procedura di rilascio riproducibile.

## Non previsto

- Generare chiavi OpenPGP dentro Keys NG (usa GnuPG o Kleopatra).
- Compilazione automatica nel browser o auto-type.
