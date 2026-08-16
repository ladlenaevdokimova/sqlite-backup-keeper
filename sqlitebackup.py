#!/usr/bin/env python3
'''Backup a live SQLite database and keep a small rotation of copies.'''

from __future__ import annotations

import argparse
import contextlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_KEEP = 5


class BackupError(Exception):
    '''Raised when a backup cannot be created or verified.'''


def timestamp_label(now: datetime | None = None) -> str:
    moment = now or datetime.now(timezone.utc)
    return moment.strftime('%Y%m%dT%H%M%SZ')


def backup_path(source: Path, out_dir: Path, now: datetime | None = None) -> Path:
    label = timestamp_label(now)
    base = f'{source.stem}-{label}.db'
    candidate = out_dir / base
    counter = 1
    while candidate.exists():
        candidate = out_dir / f'{source.stem}-{label}-{counter}.db'
        counter += 1
    return candidate


def verify_backup(path: Path) -> str:
    if not path.exists():
        raise BackupError(f'backup file not found: {path}')
    try:
        with contextlib.closing(sqlite3.connect(str(path))) as conn:
            row = conn.execute('PRAGMA integrity_check').fetchone()
    except sqlite3.DatabaseError as exc:
        raise BackupError(f'cannot verify {path}: {exc}') from exc
    result = str(row[0]) if row else 'no result'
    if result != 'ok':
        raise BackupError(f'integrity check failed for {path}: {result}')
    return result


def create_backup(source: Path, out_dir: Path, now: datetime | None = None) -> Path:
    if not source.is_file():
        raise BackupError(f'source database not found: {source}')
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = backup_path(source, out_dir, now)
    try:
        with contextlib.closing(sqlite3.connect(str(source))) as src:
            with contextlib.closing(sqlite3.connect(str(destination))) as dst:
                src.backup(dst)
    except sqlite3.DatabaseError as exc:
        if destination.exists():
            destination.unlink()
        raise BackupError(f'backup failed for {source}: {exc}') from exc
    verify_backup(destination)
    return destination


def list_backups(out_dir: Path, stem: str) -> list[Path]:
    if not out_dir.exists():
        return []
    return sorted(out_dir.glob(f'{stem}-*.db'))


def prune_backups(out_dir: Path, stem: str, keep: int) -> list[Path]:
    if keep < 1:
        raise BackupError('keep must be at least 1')
    backups = list_backups(out_dir, stem)
    remove_count = max(0, len(backups) - keep)
    removed = []
    for path in backups[:remove_count]:
        path.unlink()
        removed.append(path)
    return removed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='sqlitebackup',
        description='Back up a live SQLite database with the online backup API.',
    )
    parser.add_argument('database', type=Path, help='path to the source SQLite file')
    parser.add_argument('--out', type=Path, default=Path('backups'), help='directory for backup copies')
    parser.add_argument('--keep', type=int, default=DEFAULT_KEEP, help='number of backups to retain')
    parser.add_argument('--json', action='store_true', help='print a machine-readable summary')
    return parser


def run(args: argparse.Namespace) -> int:
    if args.keep < 1:
        raise BackupError('keep must be at least 1')
    destination = create_backup(args.database, args.out)
    removed = prune_backups(args.out, args.database.stem, args.keep)
    summary = {
        'source': str(args.database),
        'backup': str(destination),
        'integrity': 'ok',
        'removed': [str(path) for path in removed],
        'kept': len(list_backups(args.out, args.database.stem)),
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f'backup: {destination}')
        print('integrity: ok')
        print(f'removed: {len(removed)}')
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except BackupError as exc:
        print(f'sqlitebackup: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
