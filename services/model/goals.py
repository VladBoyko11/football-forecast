"""Poisson goal model of the Premier League with separate home and away strength."""
from dataclasses import dataclass, field
from math import exp, factorial

HALF_LIFE_DAYS = 240
STRENGTH_PRIOR = 3.0
VENUE_PRIOR = 40.0
CHANCES_WEIGHT = 0.7
WARM_UP = 100
ROUNDS = 25
MAX_GOALS = 10
DAY = 86400
VENUES = ('home', 'away')


@dataclass
class Strength:
    """Multipliers of the league average. Above 1 means more goals scored or conceded."""
    attack: float = 1.0
    defence: float = 1.0
    venue_attack: dict = field(default_factory=lambda: dict.fromkeys(VENUES, 1.0))
    venue_defence: dict = field(default_factory=lambda: dict.fromkeys(VENUES, 1.0))


@dataclass
class Model:
    home_goals: float
    away_goals: float
    teams: dict

    def strength(self, team_id):
        return self.teams.get(team_id, Strength())

    def expected_goals(self, home_id, away_id):
        """Return expected goals of the home and the away team."""
        home, away = self.strength(home_id), self.strength(away_id)
        return (
            self.home_goals * home.attack * home.venue_attack['home'] * away.defence * away.venue_defence['away'],
            self.away_goals * away.attack * away.venue_attack['away'] * home.defence * home.venue_defence['home'],
        )


@dataclass(frozen=True)
class Outcome:
    home: float
    draw: float
    away: float
    over: float
    both_score: float
    scores: tuple


def shrunk(actual, expected, prior):
    """Pull a ratio towards 1 when it rests on few expected goals."""
    return (actual + prior) / (expected + prior)


def performance(match, chances, weight):
    """Mix goals with expected goals, which tell more about strength than a lucky finish."""
    goals = match.home_goals, match.away_goals
    created = chances.get(match.id)
    return goals if created is None else tuple((1 - weight) * a + weight * b for a, b in zip(goals, created))


def fit(matches, moment, chances, half_life=HALF_LIFE_DAYS, strength_prior=STRENGTH_PRIOR, venue_prior=VENUE_PRIOR,
        chances_weight=CHANCES_WEIGHT):
    """Fit the model on finished league matches played before the moment.

    Chances are {match id: expected goals of both teams}. A match without them counts by goals.
    """
    rows = []
    for match in matches:
        age = (moment - match.kickoff).total_seconds() / DAY
        if match.finished and age > 0:
            rows.append((0.5 ** (age / half_life), match.home_id, match.away_id,
                         *performance(match, chances, chances_weight)))
    if not rows:
        raise ValueError('No completed matches for the model')
    total = sum(row[0] for row in rows)
    model = Model(
        home_goals=sum(row[0] * row[3] for row in rows) / total,
        away_goals=sum(row[0] * row[4] for row in rows) / total,
        teams={team: Strength() for row in rows for team in row[1:3]},
    )
    for _ in range(ROUNDS):
        balance(model, rows, strength_prior)
    split_by_venue(model, rows, venue_prior)
    return model


def balance(model, rows, prior):
    """Update attack from current defence, then defence from the new attack."""
    for side in ('attack', 'defence'):
        actual, expected = dict.fromkeys(model.teams, 0.0), dict.fromkeys(model.teams, 0.0)
        for weight, home, away, home_goals, away_goals in rows:
            for scorer, rival, goals, average in (
                (home, away, home_goals, model.home_goals),
                (away, home, away_goals, model.away_goals),
            ):
                team = scorer if side == 'attack' else rival
                other = model.teams[rival].defence if side == 'attack' else model.teams[scorer].attack
                actual[team] += weight * goals
                expected[team] += weight * average * other
        for team, strength in model.teams.items():
            setattr(strength, side, shrunk(actual[team], expected[team], prior))


def split_by_venue(model, rows, prior):
    """Measure how much better or worse each team does at home and away than its own level."""
    sums = {(team, venue, side): [0.0, 0.0] for team in model.teams for venue in VENUES for side in ('attack', 'defence')}
    for weight, home, away, home_goals, away_goals in rows:
        home_expected = model.home_goals * model.teams[home].attack * model.teams[away].defence
        away_expected = model.away_goals * model.teams[away].attack * model.teams[home].defence
        for key, goals, expected in (
            ((home, 'home', 'attack'), home_goals, home_expected),
            ((away, 'away', 'defence'), home_goals, home_expected),
            ((away, 'away', 'attack'), away_goals, away_expected),
            ((home, 'home', 'defence'), away_goals, away_expected),
        ):
            sums[key][0] += weight * goals
            sums[key][1] += weight * expected
    for (team, venue, side), (actual, expected) in sums.items():
        getattr(model.teams[team], f'venue_{side}')[venue] = shrunk(actual, expected, prior)


def poisson(goals, mean):
    return exp(-mean) * mean ** goals / factorial(goals)


def score_grid(home_mean, away_mean):
    """Return the probability of every score."""
    grid = {
        (home, away): poisson(home, home_mean) * poisson(away, away_mean)
        for home in range(MAX_GOALS + 1) for away in range(MAX_GOALS + 1)
    }
    total = sum(grid.values())
    return {score: chance / total for score, chance in grid.items()}


def outcome(home_mean, away_mean):
    """Turn expected goals into probabilities of results and scores."""
    grid = score_grid(home_mean, away_mean)
    return Outcome(
        home=sum(chance for (home, away), chance in grid.items() if home > away),
        draw=sum(chance for (home, away), chance in grid.items() if home == away),
        away=sum(chance for (home, away), chance in grid.items() if home < away),
        over=sum(chance for (home, away), chance in grid.items() if home + away > 2),
        both_score=sum(chance for (home, away), chance in grid.items() if home and away),
        scores=tuple(sorted(grid.items(), key=lambda item: -item[1])[:5]),
    )
