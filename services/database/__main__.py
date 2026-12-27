"""Create, refresh and check the local SQLite database: python3 -m services.database."""
import argparse
from contextlib import closing
from pathlib import Path

from services.database import DEFAULT_DB, backup, connect, sync
from services.database.texts import KINDS, export
from services.match_data import store
from services.match_data.clubs import CLUBS
from services.match_data.source import SourceError


def problems(db):
    """List everything that makes the database unusable."""
    found = []
    if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or db.execute('PRAGMA foreign_key_check').fetchone():
        found.append('integrity check failed')
    for kind in KINDS:
        known = {row[0] for row in db.execute('SELECT DISTINCT team_id FROM team_texts WHERE kind=?', (kind,))}
        found += [f'{club.name}: no {kind} text' for club in CLUBS if club.id not in known]
    if db.execute('SELECT 1 FROM forecasts WHERE match_id IS NULL').fetchone():
        found.append('a forecast file does not match any fixture, check its name')
    return found


def report(db):
    names = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'news_search%' ORDER BY name")]
    return '\n'.join(f"{name} {db.execute(f'SELECT count(*) FROM {name}').fetchone()[0]}" for name in names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default=DEFAULT_DB, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--live', action='store_true', help='Refresh all sources for every team and season')
    mode.add_argument('--check', action='store_true', help='Check the stored data and change nothing')
    mode.add_argument('--backup', action='store_true', help='Copy the database to a backups folder next to it')
    mode.add_argument('--export', action='store_true', help='Update the tracked copy of texts, news, tactics and forecast runs')
    args = parser.parse_args()
    store.use(args.db)
    with closing(connect(args.db)) as db:
        if args.backup:
            return print(backup(db, args.db.parent / 'backups'))
        if args.export:
            return print(export(db))
        if not args.check:
            sync(db, live=args.live)
        print(report(db))
        found = problems(db)
    if found:
        raise SystemExit('Problems:\n- ' + '\n- '.join(found))


if __name__ == '__main__':
    try:
        main()
    except SourceError as error:
        raise SystemExit(f'Source unavailable, stored data unchanged: {error}')
