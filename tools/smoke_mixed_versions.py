"""Exercise the vault format across installed source trees with one disposable GPG key."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from keys_ng.crypto.gpg_process import GPGProcessBackend
from keys_ng.models import Entry
from keys_ng.storage.vault import Vault


def visit(step, directory, fingerprint):
    root = Path(directory)
    crypto = GPGProcessBackend(homedir=str(root / 'gnupg'))
    if step == 'create':
        vault = Vault.init(root / 'vault', crypto, [fingerprint], fingerprint)
        vault.save_entry(Entry.create('Shared', password='one'))
        return
    vault = Vault(root / 'vault', crypto)
    entry = vault.get_entry(vault.list_items()[0].id)
    expected, replacement = {'edit': ('one', 'two'), 'return': ('two', 'three'), 'read': ('three', None)}[step]
    assert entry.password == expected
    if replacement:
        entry.password = replacement
        vault.save_entry(entry)


def run(legacy_src):
    current = Path(__file__).resolve().parents[1] / 'src'
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        home = base / 'gnupg'
        home.mkdir(mode=0o700)
        gpg = ['gpg', '--homedir', str(home), '--batch']
        try:
            subprocess.run([*gpg, '--pinentry-mode', 'loopback', '--passphrase', '', '--quick-gen-key',
                            'Disposable <interop@example.invalid>', 'rsa2048', 'sign,encr', '1d'], check=True)
            keys = subprocess.check_output([*gpg, '--with-colons', '--list-secret-keys'], text=True)
            fp = next(line.split(':')[9] for line in keys.splitlines() if line.startswith('fpr:'))
            for number, (a, b) in enumerate([(current, legacy_src), (legacy_src, current)]):
                root = base / str(number)
                root.mkdir()
                (root / 'gnupg').symlink_to(home, target_is_directory=True)
                for step, src in [('create', a), ('edit', b), ('return', a), ('read', b)]:
                    env = dict(os.environ, PYTHONPATH=str(src), KEYS_NG_STATE_DIR=str(root / ('new' if src == current else 'old')))
                    subprocess.run([sys.executable, __file__, step, str(root), fp], env=env, check=True)
        finally:
            subprocess.run(['gpgconf', '--homedir', str(home), '--kill', 'all'], check=False)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        run(Path(sys.argv[1]).resolve())
    else:
        visit(*sys.argv[1:])
