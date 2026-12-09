# Security

*[Italiano](SECURITY.it.md)*

Keys NG 0.3.0 is a usable alpha. It has had internal reviews ([security-review.md](docs/en/security/security-review.md)) but **no independent audit yet**. Do not use it as your only password store.

## Reporting a vulnerability

Report privately through GitHub's *Report a vulnerability* (Security tab of the repository) or by contacting the maintainer directly. Please include the version, operating system, GnuPG version and steps to reproduce. **Never** include real credentials, private keys, TOTP seeds or decrypted vault data. Only the latest release receives fixes.

## Design guarantees

- **No plaintext on disk.** Decrypted entries are never written to disk in normal operation. Explicit plaintext exports are created readable only by you.
- **Passphrases stay in GnuPG.** Python never asks for, stores or forwards the private-key passphrase; GnuPG, `gpg-agent` and pinentry handle it.
- **No shell.** Cryptography, import and launch paths never use a shell. Secrets never appear in process arguments, environment variables or logs.
- **One encrypted object per entry.** Each credential is an independent OpenPGP object. Catalog and folders are encrypted too. Passwords and TOTP seeds are never in the catalog.
- **Signatures and binding.** Signed vaults reject missing, invalid or untrusted signatures. Each record is bound to the signed catalog by UUID, ciphertext SHA-256 and revision.
- **Authenticated vault policy.** The policy (recipients, signer, trusted signers, signature requirement) is authenticated by a signed statement and a per-computer pin. Weakening it requires a valid newer signature or explicit approval.
- **Untrusted input is disarmed.** Unsigned Inbox deposits cannot bring executable actions or references to other entries. Import files cannot declare XML entities.
- **Constrained launchers.** URL actions open only `http(s)` (configurable). SSH and RDP refuse arguments that could act as options.
- **Lock means lock.** Locking forgets the vault keys' cached passphrases, and auto-lock works in both GUI and TUI.

## Known limitations

- Python cannot guarantee that secrets are erased from memory.
- Clipboard managers on Linux and macOS may keep copies.
- A coordinated rollback of the whole vault to an older, validly signed state is not detected.
- The first time a computer opens a vault, it trusts the policy it finds.
- Multi-writer conflicts on synchronized folders are not reconciled automatically.
- Malware running as your user, or root, is out of scope.
- The Flatpak package delegates to the host and is not a sandbox.

Full analysis: [threat model](docs/en/security/threat-model.md), [vault format](docs/en/security/vault-format.md), [external review package](docs/en/security/external-review.md), [release checklist](docs/en/security/release-checklist.md).
