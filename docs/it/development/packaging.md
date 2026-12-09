# Pacchetti e distribuzione

Keys NG è distribuito come pacchetto Python wheel (tutte le piattaforme) e come pacchetti nativi costruiti dalle ricette in `packaging/` e in `[tool.briefcase]` di `pyproject.toml`. Le release del wheel sono prodotte da `.github/workflows/release.yml`; i pacchetti nativi da `.github/workflows/distribution.yml` (avvio manuale).

| Formato | Piattaforma | Contenuto | Stato |
| --- | --- | --- | --- |
| Wheel (`pip install 'keys-ng[gui,tui,qr]'`) | tutte | GUI, TUI, CLI | Artefatto di release con attestazione di provenienza |
| Flatpak | Linux | GUI (predefinita), TUI, CLI | Ricetta e workflow per il bundle |
| MSI (Briefcase) | Windows | GUI, CLI, TUI | Ricetta; serve un certificato di firma |
| DMG (Briefcase) | macOS | GUI, CLI, TUI | Ricetta; servono firma e notarizzazione |

> **Flatpak e sicurezza.** Il Flatpak esegue GnuPG, SSH e RDP sull'host tramite `flatpak-spawn --host` (`--talk-name=org.freedesktop.Flatpak`) e ha `--filesystem=home`. Così mantieni il portachiavi e l'agente esistenti, ma la sandbox non limita ciò che Keys NG può fare. Consideralo un formato di distribuzione, non un isolamento.

## Indice

1. [Linux: Flatpak](#linux-flatpak)
2. [Windows: MSI](#windows-msi)
3. [macOS: DMG](#macos-dmg)

## Linux: Flatpak

Questa guida descrive il flusso supportato per creare il Flatpak di Keys NG. Il manifest e lo script di supporto si trovano in packaging/flatpak/.

### 1. Struttura del pacchetto

Il Flatpak usa KDE Platform 6.11 e io.qt.PySide.BaseApp. Il pacchetto contiene GUI, TUI e CLI. La GUI è il comando predefinito; TUI e CLI si avviano esplicitamente con l'opzione `--command`.

Keys NG delega intenzionalmente GnuPG, SSH e RDP al sistema host tramite flatpak-spawn --host. L'host deve fornire GnuPG/gpg-agent, pinentry, il terminale/client SSH e il client RDP configurati.

### 2. Prerequisiti

Su Debian o Ubuntu:

    sudo apt install flatpak flatpak-builder git python3 python3-venv

Su Fedora:

    sudo dnf install flatpak flatpak-builder git python3

Aggiungi Flathub e installa runtime e SDK KDE:

    flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    flatpak install flathub org.kde.Sdk//6.11 org.kde.Platform//6.11

Verifica che siano disponibili flatpak, flatpak-builder, Python 3 e git. I nomi dei pacchetti possono variare tra distribuzioni.

### 3. Generare i sorgenti delle dipendenze Python

Il manifest richiede packaging/flatpak/python3-flatpak-requirements.json. Generarlo da requirements.txt prima della prima build.

Lo strumento `flatpak-pip-generator` richiede il pacchetto Python `requirements-parser`. Sono supportate due modalità alternative.

#### Modalità A: installazione nel Python utente

Usa questa modalità se la distribuzione consente l'installazione di pacchetti Python nell'area utente:

    git clone https://github.com/flatpak/flatpak-builder-tools .flatpak-builder-tools
    python3 -m pip install --user --upgrade pip requirements-parser
    FLATPAK_PYTHON=python3 sh packaging/flatpak/generate-python-sources.sh

Se Python è gestito dalla distribuzione e blocca l'installazione, usa la modalità virtual environment descritta sotto. Non è necessario eseguire `deactivate` in questa modalità.

#### Modalità B: virtual environment isolato (consigliata)

    git clone https://github.com/flatpak/flatpak-builder-tools .flatpak-builder-tools
    python3 -m venv .flatpak-tools-venv
    . .flatpak-tools-venv/bin/activate
    python -m pip install --upgrade pip requirements-parser
    FLATPAK_PYTHON=.flatpak-tools-venv/bin/python sh packaging/flatpak/generate-python-sources.sh
    deactivate

`requirements-parser` serve solo allo strumento di build e non viene incluso nella sandbox runtime. Il JSON generato contiene le sorgenti offline delle dipendenze.

Le voci esplicite `pybind11`, `scikit-build-core` e `nanobind` in packaging/flatpak/requirements.txt sono intenzionali: Pillow e zxing-cpp vengono compilati da sorgente nella sandbox Flatpak e richiedono queste dipendenze di build.

### 4. Build e installazione locale

Dalla radice del repository:

    flatpak-builder --user --install --force-clean build-flatpak packaging/flatpak/org.keysng.KeysNG.yml

Avvio della GUI, che è il comando predefinito:

    flatpak run org.keysng.KeysNG

Avvio esplicito delle tre interfacce:

    flatpak run --command=keys-ng-gui org.keysng.KeysNG
    flatpak run --command=keys-ng-tui org.keysng.KeysNG
    flatpak run --command=keys-ng org.keysng.KeysNG --help

La TUI e la CLI vanno avviate da un terminale. Gli argomenti della CLI si aggiungono dopo l'ID dell'applicazione, per esempio:

    flatpak run --command=keys-ng org.keysng.KeysNG vault-list

### 5. Creare un bundle redistribuibile

Genera prima un repository OSTree locale:

    rm -rf repo-flatpak build-flatpak
    flatpak-builder --repo=repo-flatpak --force-clean build-flatpak packaging/flatpak/org.keysng.KeysNG.yml

Crea quindi il file singolo `.flatpak`:

    flatpak build-bundle repo-flatpak Keys-NG-0.2.3.flatpak org.keysng.KeysNG --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo

Il file può essere installato su un altro sistema con:

    flatpak install --user Keys-NG-0.2.3.flatpak

L'opzione `--runtime-repo` indica a Flatpak dove recuperare il runtime KDE e il BaseApp, che non vengono incorporati integralmente nel bundle.

Per pubblicare anche un checksum:

    sha256sum Keys-NG-0.2.3.flatpak > SHA256SUMS

Per Flathub o un altro repository pubblico è preferibile pubblicare un repository OSTree aggiornabile invece di soltanto un bundle locale.

### 6. Checklist di verifica

Verifica almeno:

- apertura e sblocco di un vault nella home selezionata;
- elenco chiavi GnuPG e cifratura/decifratura tramite l'host;
- launcher SSH e RDP, se configurati;
- importazione KeePassXC KDBX e XML;
- clipboard e TOTP;
- avvio di GUI, TUI e CLI;
- voce nel menu applicazioni e versione GUI mostrata sotto Aiuto.

Comandi utili:

    flatpak info org.keysng.KeysNG
    flatpak run org.keysng.KeysNG

### 7. Permessi e sicurezza

Il manifest richiede attualmente accesso al filesystem home, socket Wayland e X11 fallback, accesso DRI e accesso D-Bus a org.freedesktop.Flatpak.

Questi permessi sono intenzionali ma ampi. Il pacchetto non è completamente isolato dal vault dell'utente o dagli strumenti di credenziali dell'host: riusa keyring e agent GnuPG dell'host e avvia helper SSH/RDP sull'host. Verificare i permessi prima della distribuzione.

### 8. Aggiornare il pacchetto

Quando cambiano le dipendenze Python, aggiorna packaging/flatpak/requirements.txt e rigenera il modulo JSON dei sorgenti. Esegui nuovamente build e test, poi aggiorna la versione dell'applicazione e org.keysng.KeysNG.metainfo.xml per la release.

La wheel resta il formato consigliato per CLI/TUI e per gli ambienti in cui non si desidera la delega degli strumenti all'host.

### Versione mostrata da Flatpak

La versione in `flatpak list` deriva dai metadati AppStream installati dal manifest:
`packaging/flatpak/org.keysng.KeysNG.metainfo.xml`. La prima voce `<release>` deve
corrispondere a `keys_ng.__version__`; un test di regressione verifica la coerenza.
Se l'app mostra 0.2.2 ma Flatpak mostra 0.1.26, aggiornare i sorgenti da `main`,
ricostruire con `--force-clean`, rigenerare il bundle e reinstallarlo. Il tag
originale `v0.2.2` precede questa correzione dei metadati.
Per sostituire un'installazione di sistema, usare
`flatpak install --system --reinstall ./Keys-NG-0.2.3.flatpak`.
Usare `--user` soltanto se anche l'installazione precedente è per utente.
La correzione non cambia il codice applicativo o il formato del vault.

## Windows: MSI

Questo documento raccoglie la procedura Windows verificata durante il lavoro di packaging M1.18.1/M1.19. È rivolto a manutentori e revisori della release. La build va eseguita su Windows; l'MSI risultante va poi provato, preferibilmente, su un account o una VM Windows pulita.

### 1. Ambiente di build e ambiente runtime

| Componente | Host di build | Runtime utente | Scopo |
|---|---:|---:|---|
| Python 3.11+ | necessario | incluso da Briefcase | strumenti di build/runtime applicativo |
| Git for Windows | necessario nel workflow verificato | no | operazioni Briefcase/template/sorgenti usate dalla build |
| Briefcase | necessario | no | create/build/package |
| WiX/toolchain usato da Briefcase | necessario durante il packaging | no | generazione MSI |
| Gpg4win / GnuPG | fortemente consigliato per gli smoke test | necessario | OpenPGP, gpg-agent, pinentry |
| PySide6/Textual/dipendenze applicative | risolte da Briefcase | incluse | runtime GUI/TUI |

Git **non è una dipendenza runtime di Keys NG**. Tuttavia, nel workflow Windows realmente verificato per questo progetto Briefcase non riusciva a completare la creazione dei binari quando Git non era installato. Installare quindi **Git for Windows** da `https://git-scm.com` prima di usare Briefcase.

### 2. Prerequisiti

Installare Python 64 bit supportato e Git for Windows. Per i test runtime installare anche Gpg4win e creare o importare almeno una coppia di chiavi di test.

Da PowerShell:

```powershell
py --version
git --version
Get-Command git
```

Per i test runtime GnuPG:

```powershell
gpg --version
gpgconf --version
```

M1.19 può individuare automaticamente le normali installazioni Gpg4win/GnuPG anche se `gpg.exe` non è nel `PATH`. Con versioni precedenti è stato utile, a fini diagnostici, il workaround temporaneo:

```powershell
$env:Path += ";C:\Program Files\GnuPG\bin"
```

Con M1.19 non dovrebbe essere normalmente necessario.

### 3. Preparazione di un ambiente di build isolato

Dalla root del progetto:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install briefcase
```

Verifica:

```powershell
python --version
git --version
python -m briefcase --version
```

### 4. Metadata di packaging da mantenere validi

Il progetto usa metadata PEP 639:

```toml
[project]
license = "GPL-3.0-or-later"
license-files = ["LICENSE"]
```

Il file `LICENSE` deve esistere realmente nella root. Non tornare al formato deprecato `license = { file = ... }`.

I nomi applicazione Briefcase devono corrispondere a un package sorgente. M1.19 fornisce:

```text
keys_ng      -> src/keys_ng       -> GUI
keys_ng_cli  -> src/keys_ng_cli   -> wrapper CLI
keys_ng_tui  -> src/keys_ng_tui   -> wrapper TUI
```

Il launcher GUI è `src/keys_ng/__main__.py`; i wrapper console delegano rispettivamente a `keys_ng.cli.main` e `keys_ng.tui.main`.

### 5. Creazione dell'MSI GUI

```powershell
python -m briefcase create windows -a keys_ng
python -m briefcase build windows -a keys_ng
```

Prima del packaging eseguire sempre lo smoke test:

```powershell
python -m briefcase run windows -a keys_ng
```

Poi creare l'MSI:

```powershell
python -m briefcase package windows -a keys_ng -p msi
```

L'artefatto viene scritto sotto `dist\`.

### 6. CLI e TUI

CLI:

```powershell
python -m briefcase create windows -a keys_ng_cli
python -m briefcase build windows -a keys_ng_cli
python -m briefcase run windows -a keys_ng_cli -- version
python -m briefcase package windows -a keys_ng_cli -p msi
```

TUI:

```powershell
python -m briefcase create windows -a keys_ng_tui
python -m briefcase build windows -a keys_ng_tui
python -m briefcase run windows -a keys_ng_tui -- --version
python -m briefcase package windows -a keys_ng_tui -p msi
```

Il separatore `--` indica che gli argomenti successivi vanno passati all'applicazione console e non a Briefcase.

### 7. Pulizia dopo modifiche strutturali

Se cambiano `pyproject.toml`, nomi applicazione, `sources`, metadata licenza o launcher, eliminare lo scaffold precedente:

```powershell
Remove-Item -Recurse -Force build -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force windows -ErrorAction SilentlyContinue
```

Poi rieseguire `create` e `build`.

### 8. Checklist runtime dell'MSI

```text
[ ] installazione MSI riuscita
[ ] voce nel menu Start e icona corrette
[ ] avvio GUI
[ ] `keys-ng doctor` mostra i percorsi risolti di gpg.exe e gpgconf.exe
[ ] `keys-ng keys` elenca le chiavi di test
[ ] appare pinentry quando serve la chiave privata
[ ] apertura di un vault esistente
[ ] wizard Nuovo Vault crea e apre il vault
[ ] creazione/modifica/salvataggio voce
[ ] Mostra/Nascondi password
[ ] clipboard e cancellazione temporizzata
[ ] TOTP
[ ] lock e hard-lock
[ ] CLI funzionante dal terminale
[ ] TUI avviabile e capace di creare/aprire un vault
[ ] disinstallazione pulita
```

### 9. Troubleshooting emerso dai test reali

#### `sources ... does not include a package named ...`

Il nome dell'app Briefcase e il package sorgente non coincidono. M1.19 usa `keys_ng` per la GUI perché il package reale è `src/keys_ng`.

#### `does not define either sources or external_package_path`

Una sottosezione obsoleta come `[tool.briefcase.app.keys_ng_gui.windows]` può far interpretare `keys_ng_gui` come un'altra applicazione. Cercare l'intero file:

```powershell
Select-String -Path pyproject.toml -Pattern "keys_ng_gui"
```

#### `Your project does not include any license files`

Verificare metadata PEP 639 e file fisico:

```powershell
Test-Path .\LICENSE
```

#### Git non trovato / Briefcase non completa la creazione

Installare Git for Windows da `https://git-scm.com`, aprire una nuova PowerShell e verificare:

```powershell
git --version
Get-Command git
```

#### `Unable to execute GnuPG: [WinError 2]`

M1.19 cerca `PATH`, informazioni di installazione Windows e percorsi standard Gpg4win/GnuPG. Eseguire:

```powershell
keys-ng doctor
```

Se necessario configurare percorsi espliciti nelle Preferenze oppure in `config.toml`:

```toml
[gnupg]
gpg = "C:\\Program Files\\GnuPG\\bin\\gpg.exe"
gpgconf = "C:\\Program Files\\GnuPG\\bin\\gpgconf.exe"
```

#### Le modifiche alla configurazione Briefcase sembrano ignorate

Eliminare `build`/`windows` come nella sezione 7 e ricreare il progetto nativo.

### 10. Regola di release

Il solo successo di `package` non basta. Il manutentore deve completare `create`, `build`, `run` e `package`, quindi eseguire la checklist runtime su Windows con Gpg4win. Conservare gli hash degli MSI insieme agli altri artefatti della release.

## macOS: DMG

Questa guida descrive come creare, provare, firmare e distribuire i pacchetti nativi macOS di Keys NG. La build deve essere eseguita su macOS. Il successo della build non basta per la distribuzione: l'app o l'installer deve essere provato anche su un account o una VM macOS pulita.

### 1. Host di build e runtime

| Componente | Host di build | Runtime utente | Scopo |
|---|---:|---:|---|
| macOS su hardware Apple supportato | necessario | necessario | Briefcase, firma e notarizzazione Apple |
| Python 3.11+ | necessario | incluso da Briefcase | strumenti di build/runtime |
| Xcode Command Line Tools | necessario | no | compilatore, codesign e strumenti di packaging |
| Git | necessario | no | sorgenti e operazioni Briefcase |
| Briefcase | necessario | no | create, build, run e package |
| GnuPG e pinentry | consigliati per i test | necessari per Keys NG | OpenPGP, gpg-agent e passphrase |
| PySide6/Textual/dipendenze | risolte da Briefcase | incluse | runtime applicativo |

Keys NG non include né sostituisce GnuPG su macOS. L'applicazione pacchettizzata richiede comunque un'installazione funzionante di GnuPG e una configurazione pinentry sul Mac destinazione.

### 2. Prerequisiti

Installare gli Xcode Command Line Tools se non sono già presenti:

    xcode-select --install

Verificare l'host:

    sw_vers
    uname -m
    python3 --version
    git --version
    xcode-select -p
    xcrun --find clang
    codesign --version
    hdiutil -help | head

Per i test runtime installare GnuPG. Homebrew è una possibilità:

    brew install gnupg pinentry-mac
    gpg --version
    gpgconf --version

Creare o importare soltanto chiavi di test temporanee. Non usare chiavi private di produzione durante i test di packaging.

### 3. Ambiente isolato

Dalla root del progetto:

    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install briefcase

Verificare:

    python --version
    python -m briefcase --version

Usare la stessa architettura Python prevista per il target. Su Apple Silicon verificare se la build è arm64 o universal prima di pubblicare l'artefatto: una build arm64 non va considerata automaticamente compatibile con Mac Intel.

### 4. Metadata di packaging

Le applicazioni native sono configurate in pyproject.toml:

    keys_ng      -> src/keys_ng       -> GUI
    keys_ng_cli  -> src/keys_ng_cli   -> wrapper CLI
    keys_ng_tui  -> src/keys_ng_tui   -> wrapper TUI

La GUI usa l'icona macOS configurata da Briefcase. Devono esistere la risorsa .icns corrispondente e il file LICENSE nella root. Mantenere allineati metadata PEP 639, versione Briefcase e keys_ng.__version__.

La dipendenza runtime da GnuPG è intenzionale: va documentata agli utenti e verificata sul Mac destinazione, senza sostituirla silenziosamente con una gestione interna delle chiavi private.

### 5. Build e avvio della GUI

Creare il progetto nativo macOS:

    python -m briefcase create macOS -a keys_ng

Costruirlo:

    python -m briefcase build macOS -a keys_ng

Avviarlo prima del packaging:

    python -m briefcase run macOS -a keys_ng

Creare il DMG di sviluppo:

    python -m briefcase package macOS -a keys_ng -p dmg

L'output viene scritto sotto dist/. Un DMG creato senza identità Developer ID serve solo per test locali.

### 6. CLI e TUI

Per un'applicazione console, la distribuzione macOS deve usare un PKG invece di un DMG:

    python -m briefcase create macOS -a keys_ng_cli
    python -m briefcase build macOS -a keys_ng_cli
    python -m briefcase run macOS -a keys_ng_cli -- version
    python -m briefcase package macOS -a keys_ng_cli -p pkg

Per la TUI:

    python -m briefcase create macOS -a keys_ng_tui
    python -m briefcase build macOS -a keys_ng_tui
    python -m briefcase run macOS -a keys_ng_tui -- --version
    python -m briefcase package macOS -a keys_ng_tui -p pkg

Il separatore -- passa gli argomenti successivi all'applicazione. Provare i pacchetti console su un account pulito prima di distribuirli.

Per test controllati è possibile creare anche uno ZIP dell'app:

    python -m briefcase package macOS -a keys_ng -p zip

### 7. Pulizia e ricostruzione

Dopo modifiche a pyproject.toml, nomi applicazione, sources, dipendenze, icona, licenza o launcher, eliminare lo scaffold Briefcase precedente e ricrearlo:

    rm -rf build macOS
    python -m briefcase create macOS -a keys_ng
    python -m briefcase build macOS -a keys_ng

Non eliminare una directory contenente artefatti prima di avere copiato altrove i relativi checksum. Eseguire la pulizia dalla root del progetto e dopo aver verificato i percorsi.

### 8. Firma di sviluppo e verifica

Per i test locali può bastare una firma ad-hoc. Non è una firma di distribuzione e non identifica lo sviluppatore. Elencare le identità disponibili:

    security find-identity -v -p codesigning

Verificare un'app:

    codesign --verify --deep --strict --verbose=2 "dist/Keys NG.app"
    spctl --assess --type execute --verbose=4 "dist/Keys NG.app"

Il percorso esatto può cambiare in base alla versione Briefcase. Usare find dist -maxdepth 3 -name '*.app' per individuarlo.

Per la distribuzione usare un'identità Developer ID Application dell'Apple Developer account. Per un PKG firmato serve anche un'identità Developer ID Installer della stessa organizzazione. Non salvare certificati, chiavi private o credenziali di notarizzazione nel repository.

### 9. Firma, notarizzazione e stapling

Il flusso di release deve usare le opzioni di firma e notarizzazione supportate dalla versione Briefcase installata. Controllare prima l'help:

    python -m briefcase package macOS --help

Per un DMG GUI firmato fornire l'identità Developer ID Application secondo la versione Briefcase installata e consentire la notarizzazione. Per un PKG fornire anche l'identità installer. Per gli artefatti di solo sviluppo è possibile disabilitare esplicitamente la notarizzazione, ma non presentarli come release di produzione.

Dopo la notarizzazione verificare e, se non già eseguito dal packaging, applicare il ticket:

    xcrun stapler validate "dist/Keys NG.app"
    spctl --assess --type execute --verbose=4 "dist/Keys NG.app"

Se una submission viene interrotta, usare l'identificativo stampato da Briefcase con l'opzione resume supportata invece di avviare una seconda submission scollegata. Registrare ID e stato finale nelle evidenze.

Prima della release verificare che l'artefatto non contenga path di sviluppo, chiavi di test, credenziali private o configurazioni debug.

### 10. Checklist smoke test

    [ ] il DMG si apre sul Mac di build
    [ ] l'app può essere copiata in Applications
    [ ] l'app parte da Finder e da terminale
    [ ] identità e icona sono corrette
    [ ] keys-ng doctor risolve gpg e gpgconf
    [ ] keys-ng keys elenca le chiavi di test
    [ ] compare pinentry quando serve la chiave privata
    [ ] apertura di un vault di test
    [ ] wizard Nuovo Vault crea e apre un vault
    [ ] creazione/modifica/salvataggio voce
    [ ] timeout clipboard
    [ ] generazione TOTP
    [ ] lock e hard-lock globale
    [ ] lista dei vault recenti apre un vault di test
    [ ] avvio del pacchetto CLI da terminale
    [ ] avvio del pacchetto TUI e apertura di un vault
    [ ] pacchetto funzionante su account o VM macOS pulita
    [ ] artefatto firmato verificato con codesign
    [ ] artefatto notarizzato verificato con spctl
    [ ] checksum DMG o PKG registrato

### 11. Troubleshooting

#### Briefcase non crea il progetto macOS

Verificare Python, Git, Xcode Command Line Tools e versione Briefcase. Eliminare lo scaffold build/macOS e ricrearlo dopo modifiche strutturali.

#### L'app parte ma non apre il vault

Installare GnuPG e pinentry sul sistema destinazione. Eseguire keys-ng doctor e configurare eventualmente i percorsi gpg e gpgconf nelle Preferenze o in config.toml.

#### codesign o notarizzazione falliscono

Verificare che il certificato Developer ID sia nel login keychain, che l'identità corrisponda all'Apple Developer Team e che il bundle identifier sia stabile. Conservare l'output completo Briefcase e non distribuire artefatti con firma fallita o saltata.

#### spctl rifiuta l'app

Controllare firma, entitlements, stato quarantine e risultato della notarizzazione. Ripetere codesign, interrogare lo stato della submission con gli strumenti Apple disponibili e correggere il primo errore segnalato.

#### Icona mancante

Verificare la presenza della risorsa .icns configurata e ricreare lo scaffold dopo ogni modifica a icona o metadata.

#### Dipendenza mancante nel pacchetto

Controllare output Briefcase e requisiti delle app in pyproject.toml. Ricreare lo scaffold dopo aver modificato i requisiti e avviare l'app prima del packaging.

### 12. Evidenze di release

Conservare:

- commit Git e tag esatti;
- versioni Briefcase e Python;
- versione macOS e architettura;
- checksum SHA256 di DMG, PKG o ZIP;
- output di verifica codesign;
- submission/status notarizzazione e verifica stapler;
- risultati smoke test sul Mac di build e su un host pulito.

Il solo successo del comando package non costituisce validazione della release.
