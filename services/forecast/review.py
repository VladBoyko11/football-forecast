"""Compare saved forecasts with results: python3 -m services.forecast.review."""
from argparse import ArgumentParser
from datetime import datetime, timezone

from services.context.runs import last_runs
from services.match_data.clubs import find_club
from services.match_data.markdown import KYIV, MISSING, day, day_and_time, score, table
from services.match_data.matches import CURRENT_SEASON, team_matches
from services.match_data.source import SourceError
from services.model.activity import BOTH, SIDES, behaviour
from services.model.character import real_tempo
from services.model.events import METRICS, load_games
from services.model.markets import is_won, title
from services.model.verdict import LINE, result_of


def mark(value):
    return MISSING if value is None else 'yes' if value else 'no'


def called_kind(note):
    """Return (activity, attacking side) the analyst called. Runs before this call existed have none."""
    return (note['activity'], note['attacking_side']) if note and 'activity' in note else None


def real_kind(game):
    known = behaviour(game)
    return known and (known.activity, known.attacking_side)


def kind_text(kind, names):
    if kind is None:
        return MISSING
    activity, side = kind
    if side is None:
        return activity
    return f'{activity}, ' + ('both attack' if side == BOTH else f'{names[SIDES.index(side)]} attack')


def review(run, game, games):
    """Return what came true, and the profit of one unit on the named bet."""
    evidence, score = run['evidence'], (game.home_goals, game.away_goals)
    verdict, pick = evidence['verdict'], evidence['pick']
    won = None
    if pick:
        won = is_won(pick['market'], pick['selection'], pick['line'], score, {metric: game.counts(metric) for metric in METRICS})
    called = verdict['home_goals'], verdict['away_goals']
    return dict(score=score, called=called, result=result_of(*score) == verdict['result'],
                total=(sum(score) > LINE) == (sum(called) > LINE), tempo=evidence['character']['tempo'],
                real_tempo=(real_tempo(game, games) or (None, None))[1], kind=called_kind(evidence['analyst']), real_kind=real_kind(game), pick=pick, won=won,
                profit=None if won is None else pick['odds'] - 1 if won else -1)


def finished_fixture(home, away, fixture_id=None, date=None):
    """Select the latest finished meeting or verify one explicitly requested by ID or Kyiv date."""
    matches = [match for match in team_matches(home.id, CURRENT_SEASON)
               if match.finished and match.home_id == home.id and match.away_id == away.id
               and (not fixture_id or match.id == fixture_id)
               and (not date or match.kickoff.astimezone(KYIV).date().isoformat() == date)]
    if not matches:
        raise ValueError('No matching finished fixture this season')
    if (date or fixture_id) and len(matches) > 1:
        raise ValueError('Ambiguous fixture. Specify the fixture ID.')
    return matches[-1]


def main(args=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--finished', nargs=2, metavar=('HOME', 'AWAY'), help='Identify a finished fixture for the updater')
    parser.add_argument('--fixture-id')
    parser.add_argument('--date', help='Fixture date in Kyiv, YYYY-MM-DD')
    options = parser.parse_args(args)
    if options.finished:
        try:
            clubs = map(find_club, options.finished)
            match = finished_fixture(*clubs, options.fixture_id, options.date)
        except SourceError as error:
            raise SystemExit(f'Source unavailable: {error}') from error
        except ValueError as error:
            raise SystemExit(str(error)) from error
        return print(f'Fixture {match.id}. {day_and_time(match.kickoff)} Kyiv. {match.competition}. '
                     f'{match.home} {score(match)} {match.away}.')
    if options.fixture_id or options.date:
        parser.error('Use --finished HOME AWAY with a fixture ID or date')
    try:
        games, runs = load_games(datetime.now(timezone.utc)), last_runs()
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}') from error
    known = {game.id: game for game in games}
    found = [(run, review(run, known[run['match_id']], games)) for run in runs if run['match_id'] in known]
    if not found:
        print(f'No finished matches among {len(runs)} saved forecasts')
        return
    rows = []
    for run, item in found:
        names, pick = [team['club'] for team in run['evidence']['teams']], item['pick']
        rows.append((day(datetime.fromisoformat(run['kickoff'])), ' – '.join(names), '%d:%d' % item['called'], '%d:%d' % item['score'],
                     mark(item['result']), mark(item['total']), item['tempo'], item['real_tempo'] or MISSING,
                     kind_text(item['kind'], names), kind_text(item['real_kind'], names),
                     title(pick['market'], pick['selection'], pick['line'], *names) if pick else MISSING,
                     mark(item['won']), MISSING if item['profit'] is None else f"{item['profit']:+.2f}"))
    print(table(['Date', 'Match', 'Forecast', 'Score', 'Result right', 'Side of 2.5 right', 'Tempo called', 'Real tempo',
                 'Game called', 'Real game', 'Bet', 'Won', 'Units'], rows))
    settled = [item['profit'] for _, item in found if item['profit'] is not None]
    print(f'\nBets settled {len(settled)}, units {sum(settled):+.2f}.')


if __name__ == '__main__':
    main()
