"""Portable, explicit PostgreSQL/media export and disposable-only restore.

Python 3.12; PostgreSQL 17 client commands must be on PATH. Connection settings
come only from PGHOST/PGPORT/PGUSER/PGPASSWORD/PGSSLMODE or a libpq password file.
Never imports Django settings or reads the project's .env file.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone


def run(command, **kwargs):
    # Do not log commands or stderr: driver errors may contain private details.
    result = subprocess.run(command, stderr=subprocess.PIPE, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{Path(command[0]).name} failed; inspect server logs privately")
    return result


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def files_under(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Media must be a real directory, not a symlink')
    files = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
            raise ValueError('Symlinks and junctions are not supported in backups')
        if path.is_file():
            files.append(path)
        elif not path.is_dir():
            raise ValueError('Only regular files and directories are supported')
    return files


def validate_database(name, disposable=False):
    # No URLs, connection strings, CLI options or SQL identifiers accepted.
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', name):
        raise ValueError('Use a simple lowercase database name')
    if disposable and not re.fullmatch(r'sr_restore_[a-z0-9_]+', name):
        raise ValueError('Restore targets must start with sr_restore_; live restore is unsupported')


def backup(database, media, output, writes_paused):
    validate_database(database)
    if not writes_paused:
        raise ValueError('Stop all application writers and acknowledge --writes-paused first')
    media = media.resolve()
    output = output.absolute()
    if output == media or media in output.parents:
        raise ValueError('Backup output cannot be inside source media')
    source_files = files_under(media)
    output.mkdir(parents=True, exist_ok=False)
    # New directory only. Failed backups deliberately remain without a manifest.
    run(['pg_dump', '--format=custom', '--no-owner', '--no-acl',
         '--file', str(output / 'database.dump'), '--dbname', database])
    (output / 'media').mkdir()
    for source in source_files:
        target = output / 'media' / source.relative_to(media)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    hashes = {'database.dump': digest(output / 'database.dump')}
    hashes.update({p.relative_to(output).as_posix(): digest(p)
                   for p in files_under(output / 'media')})
    manifest = {'format': 1, 'created_utc': datetime.now(timezone.utc).isoformat(),
                'files': hashes}
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return len(source_files)


def verify_backup(source):
    source = source.resolve()
    # Reject symbolic links, extra payload files, altered dumps and missing media.
    actual = {p.relative_to(source).as_posix(): p for p in files_under(source)}
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('format') != 1 or not isinstance(manifest.get('files'), dict):
        raise ValueError('Unsupported backup manifest')
    expected = manifest['files']
    if 'database.dump' not in expected or set(actual) != set(expected) | {'manifest.json'}:
        raise ValueError('Backup file inventory mismatch')
    for name, expected_hash in expected.items():
        if name != 'database.dump' and not name.startswith('media/'):
            raise ValueError('Unexpected backup payload')
        if digest(actual[name]) != expected_hash:
            raise ValueError('Backup checksum mismatch')
    files_under(source / 'media')
    return source


def restore(source, database, media):
    validate_database(database, disposable=True)
    if os.environ.get('PGHOST', '') not in {'localhost', '127.0.0.1', '::1'}:
        raise ValueError('Restore requires an explicit loopback PGHOST')
    media = media.absolute()
    if media.exists() or media.is_symlink():
        raise ValueError('Restore media destination must not already exist')
    source = verify_backup(source)
    # createdb refuses an existing name. Never drop, clean or overwrite a database.
    run(['createdb', '--maintenance-db=postgres', '--template=template0', database])
    run(['pg_restore', '--exit-on-error', '--single-transaction', '--no-owner',
         '--no-acl', '--dbname', database, str(source / 'database.dump')])
    shutil.copytree(source / 'media', media)
    for name, expected_hash in json.loads((source / 'manifest.json').read_text())['files'].items():
        if name.startswith('media/') and digest(media / name[6:]) != expected_hash:
            raise ValueError('Restored media checksum mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    export = commands.add_parser('backup')
    export.add_argument('--database', required=True)
    export.add_argument('--media', type=Path, required=True)
    export.add_argument('--output', type=Path, required=True)
    export.add_argument('--writes-paused', action='store_true')
    check = commands.add_parser('verify')
    check.add_argument('--source', type=Path, required=True)
    recover = commands.add_parser('restore')
    recover.add_argument('--source', type=Path, required=True)
    recover.add_argument('--database', required=True)
    recover.add_argument('--media', type=Path, required=True)
    args = vars(parser.parse_args())
    command = args.pop('command')
    try:
        {'backup': backup, 'verify': verify_backup, 'restore': restore}[command](**args)
    except (ValueError, RuntimeError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f'Operation refused or failed: {exc}', file=sys.stderr)
        return 1
    print(f'{command.capitalize()} completed. No existing database or media was overwritten.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
