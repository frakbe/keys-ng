# Checklist di sicurezza per le release

Completa questo elenco a ogni release; annota le eccezioni nelle note di rilascio. Le voci marcate *esterno* non possono essere soddisfatte dal solo maintainer.

## Automatiche (la CI deve essere verde)

- [ ] Versione identica in `keys_ng/__init__.py`, `[tool.briefcase]`, metainfo Flatpak e tag `vX.Y.Z`.
- [ ] Esiste `docs/release-notes/X.Y.Z.md` (sezioni in inglese e italiano).
- [ ] `python -m pytest -q` passa con Python 3.11–3.13, inclusi i test con GnuPG reale (`test_gpg_backend_real.py`) e i test TUI/GUI senza schermo.
- [ ] `python tools/security_static_check.py` passa (niente `shell=True`, `eval`/`exec`/`compile`, `os.system`, `os.popen`).
- [ ] `tools/smoke_gui.py` e `tools/smoke_gpg.py` passano sul pacchetto wheel generato.
- [ ] Manuali di revisione rigenerati (`python tools/generate_code_review_manual.py`); il test di copertura passa.
- [ ] Catalogo italiano completo: `pybabel extract/update`, poi nessun `msgstr` vuoto (`tools/it_translations_0_3.py` mostra il formato atteso), `.mo` compilato e copiato in `src/keys_ng/i18n/locales/`.
- [ ] Aiuto integrato rigenerato (`python tools/sync_help.py`).
- [ ] Release costruita da `release.yml` con attestazione di provenienza e `SHA256SUMS`.

## Proprietà di sicurezza da ricontrollare quando cambia il codice relativo

- [ ] Policy del vault: indebolimento non firmato di `vault.json` rifiutato; dichiarazione firmata più recente accettata; dichiarazione vecchia riproposta rifiutata (`test_vault_policy_authentication.py`).
- [ ] Record legati al catalogo firmato (UUID, SHA-256, revisione); `reindex` non abbassa mai la verifica.
- [ ] Voci Inbox non firmate disinnescate; voci attendibili invariate.
- [ ] Elenco degli schemi URL ammessi, separatore `--` per SSH, host e nomi utente simili a opzioni rifiutati.
- [ ] Il blocco normale svuota le passphrase delle chiavi del vault; il blocco automatico della TUI funziona.
- [ ] Esportazioni in chiaro create `0600`; scritture atomiche per tutti i file del vault e le impostazioni rilevanti.
- [ ] L'importazione XML rifiuta DOCTYPE/entità in qualsiasi punto.
- [ ] Testo non fidato visualizzato come testo semplice (`PlainText` in Qt, markup Rich protetto).

## Manuali ed esterne

- [ ] Ruff, Bandit, pip-audit e Semgrep eseguiti e risultati archiviati.
- [ ] MSI per Windows e DMG per macOS costruiti e provati su macchine pulite (vedi [../development/packaging.md](../development/packaging.md)).
- [ ] Esclusione dalla cronologia appunti verificata su Windows 10/11.
- [ ] Matrice dei token hardware (YubiKey/OpenPGP card).
- [ ] *Esterno:* revisione del codice e audit di sicurezza indipendenti ([external-review.md](external-review.md)).
