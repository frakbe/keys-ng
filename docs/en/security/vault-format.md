# Vault format 1.0

The serialized schema value is `1` for every object. Version 0.3.0 adds one optional file (`vault.json.sig`) and local state outside the vault. It does not change any existing file, so vaults remain readable by earlier releases. Incompatible changes must use a new schema value and an explicit migration.

## Layout

```text
vault/
├── vault.json          clear-text policy (format frozen)
├── vault.json.sig      signed policy statement (0.3.0+, optional)
├── catalog.gpg         encrypted search catalog
├── folders.gpg         encrypted folder tree
├── records/<uuid>.gpg  one encrypted entry per file
└── inbox/<uuid>.gpg    pending deposits, not catalog members
```

On POSIX the root, `records/` and `inbox/` are created `0700`; files are written atomically with mode `0600` (temporary file with `O_EXCL`, `fsync`, `os.replace`, directory `fsync`). Temporary files only ever contain ciphertext or non-secret configuration.

## `vault.json`

| Key | Type | Meaning |
| --- | --- | --- |
| `schema` | `1` | Configuration schema. |
| `recipients` | list of fingerprints | Keys every object is encrypted to. |
| `signer` | fingerprint or `null` | Key that signs objects written by Keys NG. |
| `trusted_signers` | list of fingerprints | Primary-key fingerprints whose signatures are accepted (records, catalog, folders, inbox items). |
| `require_signature` | bool | Reject unsigned, invalid or untrusted objects. If true, `signer` and `trusted_signers` must be set. |
| `catalog_privacy` | `minimal` \| `standard` \| `full` | What the catalog stores (see below). |

The key set is frozen: readers reject unknown keys, because releases before 0.3.0 would fail on them. New security metadata therefore lives in `vault.json.sig`.

## `vault.json.sig` (0.3.0)

An OpenPGP *signed* message, not encrypted, made with the vault `signer`. Its content is canonical JSON:

```json
{"purpose":"keys-ng-vault-policy","revision":3,"schema":1,"vault_json_sha256":"<hex>"}
```

It binds the exact bytes of `vault.json` to a revision that increases every time Keys NG rewrites the policy. Verification checks four things:

- the signature is valid;
- the primary signing key is in the policy this computer has already accepted;
- the digest matches the current `vault.json`;
- the revision is greater than the one accepted before.

Releases before 0.3.0 ignore the file. If they rewrite `vault.json`, the digest no longer matches and newer releases treat the change as unauthenticated.

## Local policy pin (outside the vault)

Each computer keeps `vault-policy-pins.json` in the user data directory (`KEYS_NG_STATE_DIR` overrides it). It maps the resolved vault path to the accepted recipients, signer, trusted signers, `require_signature`, statement revision and `vault.json` digest. The file has mode 0600 and is written atomically.

When a vault is opened, the pin is checked as follows:

1. **No pin:** the current policy is pinned (trust on first use).
2. **No weakening change:** the pin follows the file. Removals and re-enabled signatures are adopted.
3. **Weakening change** (signatures disabled, recipient added, trusted signer added, signer replaced by an untrusted key): it is accepted only with a verified statement as described above, or with explicit user approval (`keys-ng policy accept`, GUI/TUI dialog). Otherwise `VaultPolicyChanged` is raised and nothing is decrypted.

Each computer now remembers the highest verified policy revision, including after a restriction or a new signature over identical policy bytes. A missed intermediate revision cannot restore an older permission after the computer has seen its removal. Explicit policy signing reports missing keys and signing errors.

## Records

Canonical UTF-8 JSON (sorted keys, compact separators), encrypted to all recipients and normally signed:

`schema`, `id` (UUID, must equal the file name), `title`, `kind`, `usernames[]`, `password` (string, `null`, or a whole-field reference), `totp[]` (`secret`, `issuer`, `account_name`, `algorithm` SHA1/SHA256/SHA512, `digits` 6–8, `period` 5–300), `actions[]`, `tags[]`, `notes`, `custom_fields{}`, `folder_id`, `revision` (≥ 1), `created_at`, `updated_at`.

Actions: `type` is `url`, `ssh`, `rdp` or `command`; `shell` must be false. SSH actions may carry `ssh_x11_forwarding` (`off`/`X`/`Y`) and `ssh_options` (argv list without `-p`, `-l`, `-X`, `-Y`, `-x`, `--`, `-o Port`, `-o User`). RDP actions may carry `rdp_domain`. Launch-time checks reject hosts and usernames that start with `-` or contain spaces, and URL schemes outside `[launchers.url] allowed_schemes`.

## Folders and catalog

`folders.gpg`: `schema` and `folders[]` (`id`, `name` without `/` or `\`, `parent_id`, timestamps). Parents must exist; cycles are rejected. A root folder named `Trash` is created if missing.

`catalog.gpg`: `schema`, `items[]` and a snapshot of `folders`. Each item has `id`, `title`, `kind`, `capabilities`, `revision`, `ciphertext_sha256`, `folder_id`, plus privacy-dependent fields:

| Privacy | `tags` | `usernames`, `url_hosts` |
| --- | --- | --- |
| `minimal` | — | — |
| `standard` | yes | — |
| `full` | yes | yes |

Passwords and TOTP seeds are never catalog fields. Every read checks four things against the signed catalog, and a mismatch fails closed:

- the record's payload UUID equals its file name;
- the record is present in the catalog;
- the SHA-256 of its ciphertext matches;
- its revision matches.

`reindex` applies the same signature policy and refuses records whose payload UUID differs from the file name.

## References

Whole-field `{REF:U@I:<uuid>}` (first username) and `{REF:P@I:<uuid>}` (password), canonical or 32-hex UUIDs, same vault only, recursive up to 32 levels with cycle detection.

## Inbox items

Same record payload, encrypted to the vault recipients. Classification: trusted (valid signature by a trusted signer's primary key), untrusted signer, unsigned, invalid, undecryptable, malformed.

- Unsigned items are imported only with explicit approval. Before import, command actions, SSH options, X11 forwarding, non-`http(s)` URLs and reference fields are removed and recorded as text in `notes`.
- Imported items are re-encrypted and re-signed under the vault policy.

## Compatibility rules

- Readers reject unsupported schema values instead of guessing.
- Additive data that old readers cannot ignore safely needs a schema bump.
- New per-vault security metadata goes into separate files that old readers ignore, never into `vault.json`.
