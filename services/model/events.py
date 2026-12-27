"""How many cards, corners, shots, penalties and set-piece goals one match should bring."""
from dataclasses import dataclass, replace
from datetime import datetime
from functools import lru_cache
from math import exp, lgamma, log
from statistics import mean
from typing import Optional
import json

from services.match_data.matches import SEASONS
from services.model.goals import fit

HALF_LIFE_DAYS = 365
NO_VENUE_SPLIT = 1e9
REFEREE_PRIOR = 15
LEVEL_HALF_LIFE_DAYS = 60
LEVEL_PRIOR = 20
DAY = 86400
LEAST_MATCHES = 80
SIDES = ('home', 'away')


@dataclass(frozen=True)
class Metric:
    """What is counted, how strongly team rates are shrunk, and how much of the spread in match totals to keep.

    Team rates of set-piece goals and penalties do not repeat, so those two stay at the league average.
    """
    title: str
    prior: float
    keep: float = 1.0
    uses_referee: bool = False


METRICS = {
    'card_points': Metric('Card points', 20, uses_referee=True),
    'corners_taken': Metric('Corners taken', 15, 0.5),
    'shots': Metric('Shots', 10),
    'shots_on_target': Metric('Shots on target', 20, 0.5),
    'set_piece_goals': Metric('Set-piece goals', 400, 0),
    'penalties': Metric('Penalties awarded', 400, 0),
}
STATS = {'shots': 'totalScoringAtt', 'shots_on_target': 'ontargetScoringAtt', 'penalties': 'penaltyWon',
         'box_touches': 'touchesInOppBox', 'pressing': 'possWonAtt3rd', 'possession': 'possessionPercentage',
         'entries': 'finalThirdEntries'}
ZERO_WHEN_ABSENT = ('ontargetScoringAtt', 'penaltyWon', 'possWonAtt3rd')


@dataclass(frozen=True)
class Game:
    """A finished league match with the counts of both teams. An unknown count is None."""
    id: str
    kickoff: datetime
    season: int
    home_id: str
    away_id: str
    home_goals: int
    away_goals: int
    referee: Optional[str]
    sides: tuple
    finished: bool = True

    def counts(self, metric):
        values = tuple(side.get(metric) for side in self.sides)
        return None if None in values else values

    def total(self, metric):
        values = self.counts(metric)
        return None if values is None else sum(values)


def side_counts(row, side):
    stats = json.loads(row[f'{side}_stats'] or '{}')
    found = {}
    for name, key in STATS.items():
        value = stats.get(key)
        found[name] = 0 if value is None and key in ZERO_WHEN_ABSENT and 'totalPass' in stats else value
    set_pieces = [row[f'{side}_{key}'] for key in ('corner_goals', 'free_kick_goals', 'penalty_goals')]
    return {**found, 'card_points': row[f'{side}_card_points'], 'corners_taken': row[f'{side}_corners_taken'],
            'set_piece_goals': None if None in set_pieces else sum(set_pieces)}


def load_games(db, before):
    """Read every finished Premier League match that kicked off before the moment."""
    fields = ', '.join(f'{side}.{key} AS {side}_{key}' for side in SIDES
                       for key in ('card_points', 'corners_taken', 'corner_goals', 'free_kick_goals', 'penalty_goals'))
    rows = db.execute(f'''
        SELECT m.id,m.kickoff,m.season,m.home_id,m.away_id,m.home_goals,m.away_goals,o.referee,
               hs.stats AS home_stats,aws.stats AS away_stats,{fields}
          FROM matches m
          LEFT JOIN officials o ON o.match_id=m.id
          LEFT JOIN match_stats hs ON hs.match_id=m.id AND hs.team_id=m.home_id
          LEFT JOIN match_stats aws ON aws.match_id=m.id AND aws.team_id=m.away_id
          LEFT JOIN restarts home ON home.match_id=m.id AND home.team_id=m.home_id
          LEFT JOIN restarts away ON away.match_id=m.id AND away.team_id=m.away_id
         WHERE m.finished AND m.is_league AND m.season>={SEASONS[0]} AND m.kickoff < ? ORDER BY m.kickoff,m.id''', (before.isoformat(),))
    return [Game(row['id'], datetime.fromisoformat(row['kickoff']), row['season'], row['home_id'], row['away_id'],
                 row['home_goals'], row['away_goals'], row['referee'], tuple(side_counts(row, side) for side in SIDES))
            for row in rows]


@dataclass(frozen=True)
class Expectation:
    """Expected counts of one match, how far results scatter around them, and the league averages."""
    metric: str
    home: float
    away: float
    total: float
    league_home: float
    league_away: float
    spread: float
    side_spread: float
    referee_factor: float
    matches: int

    def mean(self, side):
        return getattr(self, side)

    def league_mean(self, side):
        return self.league_home + self.league_away if side == 'total' else getattr(self, f'league_{side}')

    def scatter(self, side):
        return self.spread if side == 'total' else self.side_spread

    def league(self):
        """Return the expectation of an average match with the same scatter."""
        return replace(self, home=self.league_home, away=self.league_away, total=self.league_mean('total'))

    def scaled(self, home_factor, away_factor):
        """Return the same expectation after the match script changed both teams' counts."""
        home, away = self.home * home_factor, self.away * away_factor
        return replace(self, home=home, away=away, total=self.total * (home + away) / (self.home + self.away))


class EventModel:
    """Attack and concession rates of every team for one metric, learned from matches before the moment."""

    def __init__(self, games, moment, metric):
        self.metric, self.rule = metric, METRICS[metric]
        self.games = [game for game in games if game.kickoff < moment and game.counts(metric) is not None]
        self.moment = moment
        values = {game.id: game.counts(metric) for game in self.games}
        average = mean(count for pair in values.values() for count in pair) if values else 0
        self.is_ready = len(self.games) >= LEAST_MATCHES and average > 0
        if not self.is_ready:
            return
        self.model = fit(self.games, moment, values, half_life=HALF_LIFE_DAYS, strength_prior=self.rule.prior * average,
                         venue_prior=NO_VENUE_SPLIT, chances_weight=1)
        fitted = [(game, self.model.expected_goals(game.home_id, game.away_id)) for game in self.games]
        self.level = self.recent_level(fitted)
        self.model.home_goals, self.model.away_goals = self.model.home_goals * self.level, self.model.away_goals * self.level
        self.referees = self.referee_factors(fitted) if self.rule.uses_referee else {}
        pairs = [(values[game.id], self.with_referee(means, game.referee)) for game, means in fitted]
        self.spread = scatter([(sum(count), sum(means)) for count, means in pairs])
        self.side_spread = scatter([(count[side], means[side]) for count, means in pairs for side in (0, 1)])

    def recent_level(self, fitted):
        """Return how the whole league differs lately. Shots and cards shift from season to season for every team."""
        actual = expected = LEVEL_PRIOR * (self.model.home_goals + self.model.away_goals)
        for game, means in fitted:
            weight = 0.5 ** ((self.moment - game.kickoff).total_seconds() / DAY / LEVEL_HALF_LIFE_DAYS)
            actual += weight * game.total(self.metric)
            expected += weight * sum(means)
        return actual / expected

    def referee_factors(self, fitted):
        prior = REFEREE_PRIOR * (self.model.home_goals + self.model.away_goals)
        actual, expected = {}, {}
        for game, means in fitted:
            if game.referee:
                actual[game.referee] = actual.get(game.referee, 0) + game.total(self.metric)
                expected[game.referee] = expected.get(game.referee, 0) + sum(means)
        return {name: (actual[name] + prior) / (expected[name] + prior) for name in actual}

    def with_referee(self, means, referee):
        factor = self.referees.get(referee, 1)
        return means[0] * factor, means[1] * factor

    def expect(self, home_id, away_id, referee=None):
        home, away = self.with_referee(self.model.expected_goals(home_id, away_id), referee)
        league = self.model.home_goals, self.model.away_goals
        total = sum(league) + self.rule.keep * (home + away - sum(league))
        return Expectation(self.metric, home, away, total, *league, self.spread, self.side_spread,
                           self.referees.get(referee, 1), len(self.games))


def scatter(pairs):
    """Return variance over mean around the expectation, at least 1 as in a Poisson count."""
    return max(1.0, mean((actual - expected) ** 2 / expected for actual, expected in pairs))


@lru_cache(maxsize=4096)
def count_chances(average, spread, most):
    """Return chances of 0, 1, … most events. A spread above 1 gives a negative binomial count."""
    if spread <= 1.001:
        chances = [exp(-average + count * log(average) - lgamma(count + 1)) for count in range(most + 1)]
    else:
        size, stay = average / (spread - 1), 1 / spread
        chances = [exp(lgamma(count + size) - lgamma(size) - lgamma(count + 1) + size * log(stay) + count * log(1 - stay))
                   for count in range(most + 1)]
    return tuple(chances)


def chance_over(average, spread, line):
    """Return the chance of more events than a half line."""
    return 1 - sum(count_chances(average, spread, int(line)))


def chance_more(expectation, most=60):
    """Return chances that the home team, nobody or the away team has more events."""
    home = count_chances(expectation.home, expectation.side_spread, most)
    away = count_chances(expectation.away, expectation.side_spread, most)
    level = sum(a * b for a, b in zip(home, away))
    behind, ahead = 0.0, 0.0
    for count in range(1, most + 1):
        behind += away[count - 1]
        ahead += home[count] * behind
    return {'home': ahead, 'draw': level, 'away': max(0.0, 1 - ahead - level)}


def expectations(games, moment, home_id, away_id, referee=None):
    """Return {metric: Expectation} for every metric with enough earlier matches."""
    found = {}
    for metric in METRICS:
        model = EventModel(games, moment, metric)
        if model.is_ready:
            found[metric] = model.expect(home_id, away_id, referee)
    return found
