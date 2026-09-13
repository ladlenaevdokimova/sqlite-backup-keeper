# sqlite-backup-keeper

Small command-line helper for copying a live SQLite database without stopping the application that writes to it. It uses SQLite's online backup API, checks the copied file with `PRAGMA integrity_check`, and keeps a short rotation of backups.

## What it does

- Opens the source database and copies pages through `sqlite3.Connection.backup`.
- Writes each copy as `<database-stem>-<UTC timestamp>.db` under the output directory.
- Verifies the new file before reporting success.
- Prunes older copies after the backup is verified, keeping the newest `--keep` files.
- Prints a short text summary, or JSON when `--json` is passed.

## Usage

```sh
python sqlitebackup.py app.db --out backups/ --keep 5
```

Example output:

```text
backup: backups/app-20240512T093000Z.db
integrity: ok
removed: 1
```

Machine-readable output:

```sh
python sqlitebackup.py app.db --out backups/ --keep 3 --json
```

## Edge cases

- `--keep` must be at least 1; the command exits with status 2 when it is lower.
- A missing source file or a failed integrity check also exits with status 2.
- Timestamp collisions get a numeric suffix, so two runs in the same second do not overwrite each other.
- Pruning only considers files named with the source stem and `.db` suffix in the chosen output directory.

## Caveats

- The source database must be a real SQLite file. Other formats fail during backup or verification.
- The tool does not coordinate with application-level writes outside SQLite; the backup API handles database pages, not your business logic.
- Retention is filename based. Renaming backups outside the tool changes what gets pruned.

## Tests

```sh
python -m unittest discover -s tests -v
```
