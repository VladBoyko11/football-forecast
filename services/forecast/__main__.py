"""Generate a live pre-match report or display a saved report without network access."""
from argparse import ArgumentParser
from pathlib import Path

from services.context.runs import load_run, run_file
from services.forecast.local import run
from services.forecast.notes import read_json
from services.match_data.clubs import find_club
from services.match_data.source import ROOT, SourceError


def main(args=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('home', nargs='?', help='Home club slug')
    parser.add_argument('away', nargs='?', help='Away club slug')
    parser.add_argument('--fixture-id', help='Only forecast this exact match')
    parser.add_argument('--lineup-key', help='Require the same selections as the tempo report after refresh')
    parser.add_argument('--replay', type=int, metavar='ID', help='Display a frozen forecast run')
    parser.add_argument('--without', action='append', default=[], metavar='PLAYER',
                        help='Confirmed absence by Fantasy name, repeat as needed')
    parser.add_argument('--line', type=Path, help='Prices saved by read_line.js from a BetKing match page')
    parser.add_argument('--character', type=Path, help='Match character written by match-analyst')
    parser.add_argument('--cards', type=Path, help='Note written by card-analyst')
    parser.add_argument('--corners', type=Path, help='Note written by corner-analyst')
    parser.add_argument('--detail', action='store_true', help='Append the full club comparison')
    options = parser.parse_args(args)
    others = {name: value for name, value in vars(options).items() if name != 'replay'}
    if options.replay is not None and any(others.values()):
        parser.error('Use --replay ID alone')
    if options.replay is None and not (options.home and options.away):
        parser.error('Specify both home and away clubs, or --replay ID')
    try:
        if options.replay is not None:
            return print(load_run(options.replay)['report'])
        clubs = find_club(options.home), find_club(options.away)
        run_id, text = run(clubs, without=options.without, line=read_json(options.line), note=read_json(options.character),
                           cards=read_json(options.cards), corners=read_json(options.corners), detail=options.detail,
                           fixture_id=options.fixture_id, expected_key=options.lineup_key)
        print(f'{text}\n\nSaved forecast run {run_id}: {run_file(run_id).relative_to(ROOT)}')
    except SourceError as error:
        raise SystemExit(f'Source unavailable, no forecast: {error}') from error
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from error


if __name__ == '__main__':
    main()
