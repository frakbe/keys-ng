# Threat model

Applies to Keys NG 0.3.0: Python core, CLI/TUI/GUI, GnuPG process backend, vault storage, clipboard helpers, action launchers, import/export and packaging. It does not claim to protect a fully compromised operating system.

## Assets

- **Secrets:** passwords, TOTP seeds, notes and custom fields, private OpenPGP keys.
- **Integrity:** records, catalog, folder tree, and the vault policy (who can read, whose signatures count).
- **Availability:** the user's ability to recover the vault with standard GnuPG.

Public fingerprints, UUID filenames, settings and record count are not secret but reveal metadata.

## Trust boundaries

1. **Process memory.** Decrypted entries, generated passwords and codes live in Python, Qt and Textual objects. Python cannot zero them deterministically.
2. **GnuPG, gpg-agent and pinentry.** They hold private keys and cached passphrases. Keys NG never handles the passphrase.
3. **Vault files.** Records, catalog and folders are OpenPGP ciphertext, normally signed. Temporary files contain only ciphertext.
4. **Vault policy (`vault.json`).** Must be readable before any decryption, so it is clear text. Since 0.3.0 it is authenticated by `vault.json.sig` and a per-computer pin (see [vault-format.md](vault-format.md)).
5. **Local state outside the vault.** `config.toml` (preferences) and the policy pin file, both under the user's profile with mode 0600.
6. **Clipboard.** Once copied, a secret is exposed to the desktop clipboard service and any history manager.
7. **External programs.** Browser, SSH, RDP clients and command actions run outside Keys NG. They are started without a shell, but OpenSSH options such as `ProxyCommand` run programs by design.
8. **Flatpak host bridge.** The Flatpak build uses `flatpak-spawn --host` to reach the host's GnuPG, SSH and RDP. With `--filesystem=home`, this makes the sandbox a packaging convenience, not a security boundary.

## Attackers

| Attacker | Capability | Protection | Residual risk |
| --- | --- | --- | --- |
| Stolen vault copy | Reads every file, no private key | OpenPGP encryption of records, catalog and folders | Metadata: record count, sizes, timestamps, UUIDs, fingerprints in `vault.json` |
| Synchronization attacker | Adds, removes, replaces or replays files in a synced vault | Signatures on records/catalog/folders; record ↔ catalog binding (SHA-256 + revision); authenticated policy (signed statement + local pin); `reindex` cannot lower verification | Coordinated rollback of the whole vault to an older valid state; deletion (denial of service) |
| Inbox depositor | Writes unsigned or self-signed items into `inbox/` | Classification by signature; only the vault's trusted signers count; unsigned items need explicit approval and are disarmed (commands, SSH options, X11, non-web URLs, references removed) | A user may still approve misleading data (titles, hosts) |
| Malicious import file | Crafted KeePassXC XML/KDBX, legacy records, QR images | DTD/entity rejection (expat pre-scan), strict parsers, model validation, command-like data kept as text | Parser bugs in third-party libraries (expat, ZXing) |
| Local user on another account | Reads files they are allowed to | `0700` vault directories, `0600` files, private exports created `0600` | Administrators, file systems without POSIX permissions |
| Walk-up attacker | Uses the unlocked session | Auto-lock, lock clears the vault keys' passphrases from `gpg-agent`, clipboard timeout, revealed passwords auto-hide | Time window before auto-lock; smartcard PIN cached by scdaemon |
| Same-user malware | Reads memory, clipboard, keystrokes, uses the agent | None meaningful | Out of scope, as for every password manager |
| Trusted vault author | Signs records with command actions or SSH options | Explicit trust decision | Executes what was written; this is authorization, not injection |

## Security objectives

- No plaintext credential files in normal operation; plaintext exports are explicit and created private.
- No passphrase handling in Python; no secret in process arguments or environment.
- No shell for cryptography, import or launch paths; launcher arguments cannot become options.
- Every encrypted object verified against the authenticated vault policy; fail closed on mismatch.
- A weakening of the policy (signatures off, new recipient, new trusted signer, new signer) needs a valid newer signature from an already trusted key, or explicit user approval.
- Unauthenticated content (unsigned inbox items, imports) cannot plant executable actions or references to other entries' secrets.
- Bounded, cycle-checked reference resolution.
- Recovery with plain GnuPG remains possible.

## Non-goals and residual risks

- Protection against root/kernel compromise or same-user malware.
- Guaranteed erasure of secrets from Python/Qt memory.
- Guaranteed removal from clipboard history on desktops without a privacy hint.
- Detection of a coordinated rollback of the entire vault (needs a trusted monotonic counter outside the vault).
- Hiding vault existence, record count, sizes or update times.
- Trust on first use: the first time a computer opens a vault, the policy found is pinned as is.
- Behaviour of external programs after Keys NG hands them a secret.

## Where reviewers should start

`storage/policy.py`, `storage/vault.py`, `crypto/gpg_process.py`, `storage/inbox.py`, `services/actions.py`, `services/clipboard*.py`, `migration/keepassxc.py`, then the GUI/TUI code that renders untrusted text. The generated [code-review manual](../reference/code-review-manual.md) maps every function.
