"""Measure what tempo and deep defending change, and how far they can be foreseen: python3 -m services.model.character_checks."""
from argparse import ArgumentParser
from contextlib import closing
from datetime import datetime, timezone
from itertools import groupby
from statistics import mean, pstdev

from services.database import DEFAULT_DB, chances, connect, history
from services.model.character import PROFILE, TEMPOS, StyleModel, depth, tempo_index
from services.model.event_checks import SEASONS, week
from services.model.events import EventModel, load_games
from services.model.goals import fit

COUNTS = ('corners_taken', 'shots', 'shots_on_target', 'card_points')


def observe(games, matches, xg):
    """Yield (game, expected means by metric, expected and real tempo, how deep each side was against expectation)."""
    tested = [game for game in games if game.season in SEASONS and all(game.counts(key) is not None for key in PROFILE)]
    for _, played in groupby(tested, key=week):
        played = list(played)
        moment = played[0].kickoff.replace(hour=0, minute=0)
        style, goals = StyleModel(games, moment), fit(matches, moment, xg)
        events = {metric: EventModel(games, moment, metric) for metric in COUNTS}
        for game in played:
            expected = style.expect(game.home_id, game.away_id)
            means = {metric: model.model.expected_goals(game.home_id, game.away_id) for metric, model in events.items()}
            means['goals'] = goals.expected_goals(game.home_id, game.away_id)
            real = {key: game.counts(key) for key in PROFILE}
            yield (game, means, style.position(game.home_id, game.away_id), tempo_index(real, style.averages),
                   [depth(real, expected, side) for side in (0, 1)])


def counts(game, metric):
    return (game.home_goals, game.away_goals) if metric == 'goals' else game.counts(metric)


def ratio(rows, metric, sides=(0, 1)):
    """Return real counts over expected ones for the chosen sides of the matches."""
    known = [(counts(row[0], metric), row[1][metric]) for row in rows if counts(row[0], metric) is not None]
    return sum(real[side] for real, _ in known for side in sides) / sum(means[side] for _, means in known for side in sides)


def correlation(first, second):
    middle, other = mean(first), mean(second)
    return mean((x - middle) * (y - other) for x, y in zip(first, second)) / (pstdev(first) * pstdev(second))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--db', default=DEFAULT_DB)
    with closing(connect(parser.parse_args().db)) as db:
        games = load_games(db, datetime.now(timezone.utc))
        rows = list(observe(games, history(db), chances(db)))
    foresight = correlation([row[2] for row in rows], [row[3] for row in rows])
    print(f'Matches {len(rows)}. Correlation of expected and real tempo {foresight:.2f} ± {len(rows) ** -0.5:.2f}.\n')
    metrics = ('goals', *COUNTS)
    print('| Real character | Matches | ' + ' | '.join(metrics) + ' |\n|' + '---|' * (len(metrics) + 2))
    ordered, size = sorted(rows, key=lambda row: row[3]), len(rows) // 3
    for tempo, part in zip(TEMPOS, (ordered[:size], ordered[size:-size], ordered[-size:])):
        print(f'| {tempo} | {len(part)} | ' + ' | '.join(f'×{ratio(part, metric):.2f}' for metric in metrics) + ' |')
    for side, name in ((0, 'home'), (1, 'away')):
        deepest = sorted(rows, key=lambda row: row[4][side])[:len(rows) // 4]
        cells = [f'own ×{ratio(deepest, metric, (side,)):.2f}, rival ×{ratio(deepest, metric, (1 - side,)):.2f}' for metric in metrics]
        print(f'| {name} team deep | {len(deepest)} | ' + ' | '.join(cells) + ' |')


if __name__ == '__main__':
    main()
