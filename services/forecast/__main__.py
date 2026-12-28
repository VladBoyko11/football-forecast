"""Generate a live pre-match report or display a saved report without network access."""
from argparse import ArgumentParser
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from services.database import DEFAULT_DB, connect
from services.forecast.local import replay, run
from services.database.texts import export
from services.match_data import store
from services.match_data.clubs import find_club
from services.match_data.source import SourceError


def main(args=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('home', nargs='?', help='Home club slug')
    parser.add_argument('away', nargs='?', help='Away club slug')
    parser.add_argument('--db', default=DEFAULT_DB, type=Path)
    parser.add_argument('--fixture-id', help='Only forecast this exact match')
    parser.add_argument('--lineup-key', help='Require the same selections as the tempo report after refresh')
    parser.add_argument('--replay', type=int, metavar='ID', help='Display a frozen forecast run')
    parser.add_argument('--without', action='append', default=[], metavar='PLAYER',
                        help='Confirmed absence by Fantasy name, repeat as needed')
    parser.add_argument('--line', type=Path, help='Prices saved by read_line.js from a BetKing match page')
    parser.add_argument('--character', type=Path, help='Match character written by match-analyst')
    parser.add_argument('--detail', action='store_true', help='Append the full club comparison')
    options = parser.parse_args(args)
    if options.replay is not None:
        if any((options.home, options.away, options.fixture_id, options.line, options.character,
                options.without, options.detail, options.lineup_key)):
            parser.error('Only --db may accompany --replay')
        if not options.db.is_file():
            parser.error('Forecast database not found')
    elif not options.home or not options.away:
        parser.error('Specify both home and away clubs, or --replay ID')
    store.use(options.db)
    try:
        with closing(connect(options.db)) as db:
            run_id = options.replay
            if run_id is not None:
                text = replay(db, run_id)
            else:
                clubs = find_club(options.home), find_club(options.away)
                line, note = (json.loads(path.read_text(encoding='utf-8')) if path else None
                              for path in (options.line, options.character))
                run_id, text = run(db, clubs, without=options.without, line=line, note=note,
                                   detail=options.detail, fixture_id=options.fixture_id, expected_key=options.lineup_key)
                if options.db == DEFAULT_DB:
                    export(db)
            print(f'{text}\n\nSaved forecast run {run_id}.')
    except SourceError as error:
        raise SystemExit(f'Source unavailable, no forecast: {error}') from error
    except (ValueError, OSError, sqlite3.Error) as error:
        raise SystemExit(str(error)) from error


if __name__ == '__main__':
    main()
