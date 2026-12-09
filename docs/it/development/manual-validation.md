# Validazione manuale

I test automatici non coprono ogni desktop. Questa pagina elenca le verifiche manuali eseguite per le release della GUI, dalla più recente; aggiungi una sezione per ogni release.

## 0.3.0

- [ ] *Mostra*/*Nascondi* password, `Ctrl+Shift+H`, scomparsa automatica dopo il tempo configurato, password nascosta al blocco e al cambio di voce.
- [ ] La finestra di modifica della policy compare dopo aver modificato a mano `vault.json`; *Annulla* lascia il vault chiuso, *Accetta modifica* lo apre.
- [ ] Dopo blocco e sblocco GnuPG chiede la passphrase (pinentry).
- [ ] Blocco automatico della TUI dopo l'inattività configurata.
- [ ] Voce Inbox non firmata: dettagli completi ed elenco dei rischi visibili; la voce importata non ha comandi, opzioni SSH né riferimenti.
- [ ] Windows: la password copiata non compare nella cronologia `Win+V`.

## 0.2.01–0.2.2

### Controlli obbligatori di rilascio

Il workflow `Release 0.2.01` verifica il ramo `release/0.2.01` e il commit finale
`Release 0.2.01` su main. Python 3.11 e 3.12 devono superare tutti i controlli prima
che il job di pubblicazione crei il tag `v0.2.01` e carichi wheel, archivio sorgenti
e checksum SHA-256. Il ramo di preparazione non pubblica release.

```sh
python -m pytest -q
python tools/security_static_check.py
python -m build
python -m venv .release-venv
.release-venv/bin/python -m pip install 'dist/keys_ng-0.2.1-py3-none-any.whl[gui,tui]'
.release-venv/bin/keys-ng --version
.release-venv/bin/keys-ng-tui version
QT_QPA_PLATFORM=offscreen .release-venv/bin/python tools/smoke_gui.py
.release-venv/bin/python tools/smoke_gpg.py
```

Lo smoke GUI usa widget Qt reali e voci sintetiche: ricerca per cartella/vault,
selezione, origine dei riferimenti, scadenza appunti, navigazione, anteprima senza
perdita della bozza, svuotamento editor al blocco, modifica e salvataggio,
spostamento, riferimenti incrociati protetti, layout persistente, blocco indipendente
e globale multi-vault. Non avvia client SSH/RDP. Lo smoke GnuPG usa un portachiavi
temporaneo isolato per verificare firma/cifratura, riferimenti, blocco/sblocco e
riapertura, senza usare le chiavi dell'utente. Agent e chiavi temporanei vengono
rimossi al termine.

Preparazione locale: 181 test di regressione e controllo statico di sicurezza
superati; smoke GUI offscreen superato su Linux/Python 3.11 e 3.12. GnuPG reale non è
eseguibile localmente perché l'ambiente vieta i socket dell'agent (`Operation not
permitted`). La verifica crittografica reale è obbligatoria su
GitHub Actions: consultare l'esecuzione per il risultato finale. Non si dichiara
un controllo Ruff completo senza rilievi: il modulo GUI ha segnalazioni pregresse;
i nuovi moduli dei riferimenti superano il controllo mirato.

### Checklist desktop ancora manuale

- [ ] Linux Wayland/X11: appunti nativi, scadenza, pinentry e HiDPI.
- [ ] Windows/macOS: avvio, scala 100–200%, tema chiaro/scuro, tastiera,
      ripristino pannelli/colonne e pacchetti nativi.
- [ ] Trascinamento di voci/cartelle annidate e verifica dopo riapertura.
- [ ] Editor italiano con nomi, percorsi e catene di riferimenti lunghi.
- [ ] Avvio dei client SSH/RDP e browser configurati con account di prova.
- [ ] Origini non disponibili/non attendibili e richieste reali dell'agent.
- [ ] Review indipendente di sicurezza, non sostituita da questo rilascio.

### Validazione release 0.2.2

Il workflow `.github/workflows/release-0.2.2.yml` esegue regressioni e controlli
statici di sicurezza su Python 3.11 e 3.12, crea i pacchetti, installa il wheel in
un ambiente pulito e verifica CLI/TUI, GUI Qt offscreen e GnuPG reale con un
portachiavi temporaneo. Pubblica da main soltanto se tutta la matrice passa.
Le esecuzioni sul ramo di preparazione non pubblicano la release. I risultati
definitivi della matrice sono disponibili in GitHub Actions.

Preparazione locale Linux/Python 3.12: superati 187 test, controllo statico e
smoke GUI offscreen. L’ambiente locale non riesce ad avviare gpg-agent: la prova
OpenPGP reale è obbligatoria nel workflow prima della pubblicazione. Lo smoke GUI
copre selezione multipla e nuovi tag, persistenza nella lista, spostamento nel
cestino, annullamento, ripristino, cancellazione definitiva, svuotamento annullato
e confermato, riferimenti, scadenza clipboard e blocco vault. I test storage coprono
migrazione, idempotenza, protezione di Trash, sottocartelle, riapertura, integrità
del catalogo e tutti e tre i livelli di privacy.

Restano manuali le verifiche clipboard/Pinentry sui desktop Linux, avvio e
pacchettizzazione Windows/macOS, HiDPI, temi e revisione indipendente della
sicurezza. I test offscreen non sostituiscono queste verifiche.

#### Correzione Preferenze successiva alla release (2026-11-23, main)

Il salvataggio delle Preferenze chiamava il metodo inesistente
`VaultPane.reset_auto_lock_timer` dopo aver scritto le impostazioni. Il metodo
condiviso ora applica il timeout a tutti i vault aperti, ferma il timer precedente
quando il valore è zero e mantiene fermi i timer dei vault bloccati. Avvio,
attività, sblocco, blocco normale, hard lock e chiusura seguono la stessa regola.
Annulla non modifica impostazioni o intervalli dei timer.

Lo smoke GUI esteso ha riprodotto l’AttributeError prima della correzione, poi ha
superato le prove con due vault: timer disattivati/attivati, vault bloccato,
annullamento, scadenza reale, sblocco e hard lock. Superati anche tutti i 188 test
e il controllo statico di sicurezza su Linux/Python 3.12. I pacchetti originali
v0.2.2 non includono questa correzione successiva: ricostruire da main aggiornato.
