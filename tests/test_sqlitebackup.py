import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from sqlitebackup import (
    BackupError,
    backup_path,
    create_backup,
    list_backups,
    prune_backups,
    verify_backup,
)


def make_database(path: Path) -> None:
    with sqlite3.connect(str(path)) as conn:
        conn.execute('CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)')
        conn.executemany('INSERT INTO notes (body) VALUES (?)', [('first',), ('second',)])
        conn.commit()


class BackupPathTests(unittest.TestCase):
    def test_uses_utc_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            moment = datetime(2024, 5, 12, 9, 30, tzinfo=timezone.utc)
            path = backup_path(Path('app.db'), out, moment)
            self.assertEqual(path.name, 'app-20240512T093000Z.db')

    def test_avoids_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            moment = datetime(2024, 5, 12, 9, 30, tzinfo=timezone.utc)
            first = backup_path(Path('app.db'), out, moment)
            first.write_text('placeholder')
            second = backup_path(Path('app.db'), out, moment)
            self.assertNotEqual(first, second)
            self.assertTrue(second.name.startswith('app-20240512T093000Z-'))


class CreateBackupTests(unittest.TestCase):
    def test_copies_rows_and_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'app.db'
            make_database(source)
            out = root / 'backups'
            destination = create_backup(source, out)
            self.assertTrue(destination.exists())
            self.assertEqual(verify_backup(destination), 'ok')
            with sqlite3.connect(str(destination)) as conn:
                count = conn.execute('SELECT COUNT(*) FROM notes').fetchone()[0]
            self.assertEqual(count, 2)

    def test_missing_source_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(BackupError):
                create_backup(Path(tmp) / 'missing.db', Path(tmp) / 'backups')


class VerifyBackupTests(unittest.TestCase):
    def test_rejects_non_database_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'broken.db'
            path.write_text('not a sqlite database')
            with self.assertRaises(BackupError):
                verify_backup(path)


class PruneBackupTests(unittest.TestCase):
    def test_keeps_newest_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            names = [
                'app-20240101T000000Z.db',
                'app-20240102T000000Z.db',
                'app-20240103T000000Z.db',
            ]
            for name in names:
                (out / name).write_text('x')
            removed = prune_backups(out, 'app', 2)
            self.assertEqual([path.name for path in removed], ['app-20240101T000000Z.db'])
            self.assertEqual(len(list_backups(out, 'app')), 2)

    def test_rejects_zero_keep(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(BackupError):
                prune_backups(Path(tmp), 'app', 0)


if __name__ == '__main__':
    unittest.main()
