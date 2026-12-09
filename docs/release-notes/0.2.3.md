# Keys NG 0.2.3

## Italiano

- Include la correzione dei metadati Flatpak integrata in `main` dopo la release 0.2.2.
- Il menu GUI `Vault > Recenti` mostra gli ultimi tre vault, come la pagina iniziale.
- Le voci possono essere duplicate dalla GUI con `Ctrl+D`, dal menu `Voce` e dal menu contestuale; nella TUI si usa `D`. La copia mantiene i dati della voce, riceve un nuovo UUID e il suffisso `_clone`.

## English

- Includes the Flatpak metadata correction merged into `main` after release 0.2.2.
- The GUI `Vault > Recent` menu shows the latest three vaults, matching the start page.
- Entries can be duplicated in the GUI with `Ctrl+D`, from the `Entry` menu and the context menu; use `D` in the TUI. The copy preserves the entry data, receives a new UUID and the `_clone` suffix.

The duplicate is a separate encrypted vault record. Changes to one copy do not alter the other. Existing credential references inside a duplicate retain their original referenced UUIDs.
