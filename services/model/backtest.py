"""Check the model on past seasons: python3 -m services.model.backtest [--tune | --lineups [<team> …]]."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from math import log
import os
import sys

from services.model.goals import CHANCES_WEIGHT, HALF_LIFE_DAYS, STRENGTH_PRIOR, VENUE_PRIOR, WARM_UP, fit, outcome
from services.match_data.analysis import LINEUP_WINDOW, expected_lineup
from services.match_data.clubs import find_club
from services.match_data.history import league_chances
from services.match_data.markdown import number, table
from services.match_data.matches import league_history, season_name
from services.match_data.positions import lineup_roles
from services.match_data.source import SourceError
from services.match_data.squads import team_lineups

TUNING_SEASONS = (2024,)
TEST_SEASONS = (2025, 2026)
HALF_LIVES = (150, 240, 365)
STRENGTH_PRIORS = (3.0, 6.0)
VENUE_PRIORS = (40.0, 1e9)
CHANCES_WEIGHTS = (0.0, 0.5, 0.7, 1.0)


def result_index(match):
    return 0 if match.home_goals > match.away_goals else 1 if match.home_goals == match.away_goals else 2


def ranked_error(chances, actual):
    """Ranked probability score: 0 is perfect, near misses cost less than opposite results."""
    first = chances[0] - (actual == 0)
    second = chances[0] + chances[1] - (actual <= 1)
    return (first ** 2 + second ** 2) / 2


def base_rates(matches, moment):
    """Shares of home wins, draws and away wins before the moment, the simplest honest forecast."""
    results = [result_index(match) for match in matches if match.finished and match.kickoff < moment]
    return [results.count(index) / len(results) for index in range(3)]


def evaluate(matches, seasons, chances, **settings):
    """Forecast every match only from earlier ones. Return averages for the model and for the base rates.

    The first matches of all are left out, as in expected_history: nothing before them tells how strong the teams are.
    """
    rows, days = [], {}
    for match in [match for match in matches if match.finished][WARM_UP:]:
        if match.season in seasons:
            days.setdefault(match.kickoff.date(), []).append(match)
    for played in days.values():
        moment = min(match.kickoff for match in played)
        model, base = fit(matches, moment, chances, **settings), base_rates(matches, moment)
        for match in played:
            result = outcome(*model.expected_goals(match.home_id, match.away_id))
            shares, actual = [result.home, result.draw, result.away], result_index(match)
            rows.append((
                -log(shares[actual]), ranked_error(shares, actual), shares.index(max(shares)) == actual,
                -log(base[actual]), ranked_error(base, actual), base.index(max(base)) == actual,
            ))
    return len(rows), [sum(column) / len(rows) for column in zip(*rows)]


def score_settings(settings):
    half_life, strength_prior, venue_prior, chances_weight = settings
    _, scores = evaluate(league_history(), TUNING_SEASONS, league_chances(), half_life=half_life,
                         strength_prior=strength_prior, venue_prior=venue_prior, chances_weight=chances_weight)
    return (scores[0], scores[1]) + settings


def tune():
    """Print settings from best to worst on the tuning seasons."""
    settings = list(product(HALF_LIVES, STRENGTH_PRIORS, VENUE_PRIORS, CHANCES_WEIGHTS))
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        results = sorted(pool.map(score_settings, settings))
    for row in results:
        print('logloss {:.4f}  RPS {:.4f}  period {}  strength {}  home/away {:g}  xG {}'.format(*row))


def judge_expected(expected, started, previous):
    """Return starters right, places right, players new to the line-up, and those of them who really started."""
    roles = {place.player.player_id: place.role for place in expected.places if place.player} or lineup_roles(expected)
    new = [player.player_id for player in expected.starters if player.player_id not in previous]
    return (sum(player.player_id in started for player in expected.starters), sum(started.get(player) == role for player, role in roles.items()),
            len(new), sum(player in started for player in new), int(not expected.is_complete))


def lineup_hits(team_id, season):
    """Judge the expected line-up of every league match by places and by lines, knowing only who was not in the squad."""
    matches = [match for match in league_history() if match.season == season and match.finished and team_id in (match.home_id, match.away_id)]
    lineups = team_lineups(matches, team_id)
    hits = []
    for index in range(LINEUP_WINDOW, len(lineups)):
        started, past = lineup_roles(lineups[index]), lineups[:index]
        if not started or not lineup_roles(past[-1]):
            continue
        absent = {player.player_id for lineup in past for player in lineup.starters} - set(started) - lineups[index].bench
        previous = {player.player_id for player in past[-1].starters}
        hits.append([judge_expected(expected_lineup(past, {}, absent, by_place=by_place), started, previous) for by_place in (True, False)])
    return hits


def check_lineups(slugs):
    """Print how well line-ups were expected, for the named teams or for the whole league."""
    clubs, history, rows = {find_club(slug).id for slug in slugs}, league_history(), []
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        for title, seasons in (('tuning', TUNING_SEASONS), ('validation', TEST_SEASONS)):
            teams = sorted({(match.home_id, match.season) for match in history if match.season in seasons and (not clubs or match.home_id in clubs)})
            hits = [row for found in pool.map(lineup_hits, *zip(*teams)) for row in found] if teams else []
            names = ', '.join(season_name(season) for season in seasons)
            for method, results in zip(('by position', 'by unit only'), zip(*hits)):
                players, places, new, right, gaps = (sum(column) for column in zip(*results))
                rows.append((f'{names} ({title})', method, len(results), number(players / len(results)), number(places / len(results)),
                             f'{right} of {new}', gaps))
    print(table(['Premier League seasons', 'Selection', 'Lineups', 'Players out of 11', 'In position', 'Correct replacements', 'Incomplete lineups'], rows)
          if rows else 'These teams did not play in the Premier League in the validation seasons.')


def main(arguments):
    if arguments[:1] == ['--lineups']:
        return check_lineups(arguments[1:])
    if arguments[:1] == ['--tune']:
        return tune()
    matches = league_history()
    print(f'Parameters: period {HALF_LIFE_DAYS} days, strength {STRENGTH_PRIOR:g}, home/away {VENUE_PRIOR:g}, xG {CHANCES_WEIGHT:g}\n')
    print('| Seasons | Matches | logloss model / baseline | RPS model / baseline | Correct model predictions / baseline |\n|---|---|---|---|---|')
    for title, seasons in (('tuning', TUNING_SEASONS), ('validation', TEST_SEASONS)):
        count, score = evaluate(matches, seasons, league_chances())
        names = ', '.join(season_name(season) for season in seasons)
        print(f'| {names} ({title}) | {count} | {score[0]:.4f} / {score[3]:.4f} | {score[1]:.4f} / {score[4]:.4f} '
              f'| {score[2]:.1%} / {score[5]:.1%} |')


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable, validation skipped: {error}')
