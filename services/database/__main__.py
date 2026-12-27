"""Create, migrate and audit the local SQLite database."""
import argparse
from contextlib import closing
from pathlib import Path

from services.database import DEFAULT_DB, backup, connect, sync
from services.match_data.source import SourceError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default=DEFAULT_DB)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--live', action='store_true', help='Refresh all sources and backfill the rolling window')
    mode.add_argument('--check', action='store_true', help='Audit a previously imported database')
    mode.add_argument('--backup', action='store_true', help='Copy the database to a backups folder next to it')
    args = parser.parse_args()
    with closing(connect(args.db)) as db:
        if args.backup:
            print(backup(db, Path(args.db).parent / 'backups'))
            return
        if not args.check:
            sync(db, live=args.live)
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or db.execute('PRAGMA foreign_key_check').fetchone():
            raise SystemExit('Database integrity check failed')
        for table in ('teams','matches','match_stats','match_xg','players','player_seasons','availability','lineups',
                      'match_players','events','restarts','coach_spells','news','team_context','context_history','officials','forecasts'):
            print(table, db.execute('SELECT count(*) FROM ' + table).fetchone()[0])
        if db.execute('SELECT count(*) FROM team_context').fetchone()[0] != 20:
            raise SystemExit('Incomplete club import')
        if db.execute('SELECT 1 FROM forecasts WHERE match_id IS NULL').fetchone():
            raise SystemExit('Unmatched forecast. Inspect the schedule and club slugs.')


if __name__ == '__main__':
    try:
        main()
    except SourceError as exc:
        raise SystemExit(f'Source unavailable. Migration stopped. {exc}')
