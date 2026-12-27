"""Test event counts on past matches, each from earlier ones only: python3 -m services.model.event_checks."""
from argparse import ArgumentParser
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from itertools import groupby
from math import log
from statistics import mean, pstdev

from services.database import DEFAULT_DB, connect
from services.model.events import METRICS, EventModel, chance_over, load_games

SEASONS = (2025, 2026)
FLOOR = 0.001
WORKERS = 4


def logloss(chance, happened):
    chance = min(max(chance, FLOOR), 1 - FLOOR)
    return -log(chance if happened else 1 - chance)


def half_lines(average):
    """Return the lines a bookmaker would offer around the average."""
    middle = max(0, round(average) - 1)
    return [line + 0.5 for line in range(middle, middle + 3)] if average > 2 else [0.5]


def week(game):
    return game.kickoff.isocalendar()[:2]


def replay_metric(games, metric):
    """Walk through the test seasons week by week and return the gain over the league rate for each market."""
    gains, pairs = defaultdict(list), defaultdict(list)
    tested = [game for game in games if game.season in SEASONS]
    for _, played in groupby(tested, key=week):
        played = list(played)
        moment = played[0].kickoff.replace(hour=0, minute=0)
        model = EventModel(games, moment, metric)
        if not model.is_ready:
            continue
        for game in played:
            counts = game.counts(metric)
            if counts is None:
                continue
            expected = model.expect(game.home_id, game.away_id, game.referee)
            for side, actual in (('total', sum(counts)), ('home', counts[0]), ('away', counts[1])):
                history = [earlier.total(metric) if side == 'total' else earlier.counts(metric)[side == 'away']
                           for earlier in model.games]
                gain = [logloss(mean(count > line for count in history), actual > line)
                        - logloss(chance_over(expected.mean(side), expected.scatter(side), line), actual > line)
                        for line in half_lines(expected.league_mean(side))]
                gains[side].append(mean(gain))
                pairs[side].append((expected.mean(side), actual))
    return metric, gains, pairs


def slope(pairs):
    """Return how much of an expected difference really appears. 1 is ideal, 0 means no signal."""
    middle, actual = mean(x for x, _ in pairs), mean(y for _, y in pairs)
    return sum((x - middle) * (y - actual) for x, y in pairs) / sum((x - middle) ** 2 for x, _ in pairs)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--db', default=DEFAULT_DB)
    with closing(connect(parser.parse_args().db)) as db:
        games = load_games(db, datetime.now(timezone.utc))
    print('Gain is the drop in logloss against the league rate. A gain above two errors is a real signal.\n')
    print('| Metric | Side | Matches | Gain | Slope |\n|---|---|---|---|---|')
    with ProcessPoolExecutor(WORKERS) as pool:
        for metric, gains, pairs in pool.map(replay_metric, [games] * len(METRICS), METRICS):
            for side, values in gains.items():
                error = pstdev(values) / len(values) ** 0.5
                print(f'| {METRICS[metric].title} | {side} | {len(values)} | {mean(values):+.4f} ± {error:.4f} | '
                      f'{slope(pairs[side]):.2f} |')


if __name__ == '__main__':
    main()
