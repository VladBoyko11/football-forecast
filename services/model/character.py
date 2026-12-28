"""What kind of match to expect: tempo, who sits deep, and what that changes in the numbers."""
from dataclasses import dataclass
from math import erf, sqrt
from statistics import mean, pstdev

from services.model.events import HALF_LIFE_DAYS, NO_VENUE_SPLIT, LEAST_MATCHES, SIDES
from services.model.goals import fit

TEMPOS = ('cautious', 'balanced', 'open')
TEMPO_INPUTS = ('shots', 'box_touches')
STYLE_INPUTS = ('pressing', 'possession', 'entries')
PROFILE = TEMPO_INPUTS + STYLE_INPUTS
STYLE_PRIOR = 15
FORESIGHT = 0.21
THIRD = 0.4307
CONFIDENCE = {'low': 0.15, 'medium': 0.3, 'high': 0.45}
TEMPO_EFFECT = {
    'goals': {'cautious': 0.86, 'balanced': 0.99, 'open': 1.08},
    'corners_taken': {'cautious': 0.90, 'balanced': 1.01, 'open': 1.10},
    'shots': {'cautious': 0.81, 'balanced': 1.01, 'open': 1.22},
    'shots_on_target': {'cautious': 0.82, 'balanced': 1.02, 'open': 1.17},
}
DEEP_EFFECT = {'corners_taken': (0.83, 1.21), 'shots': (0.87, 1.14), 'shots_on_target': (0.88, 1.08)}
DEEP_LIMIT = 0.93
CLEAR_TEMPO = 0.4
THIRDS = (0.92, 1.07)


@dataclass(frozen=True)
class Character:
    """The tempo expected from statistics, the tempo after the analyst's call, and the side likely to sit deep."""
    statistical: dict
    expected: dict
    tempo: str
    deep_side: str
    deep_weight: float
    profile: dict

    def tempo_factor(self, metric):
        """Return how the analyst's call moves a count. Without a call the tested model stays untouched."""
        effect = TEMPO_EFFECT.get(metric)
        if effect is None:
            return 1.0
        return (sum(self.expected[tempo] * effect[tempo] for tempo in TEMPOS)
                / sum(self.statistical[tempo] * effect[tempo] for tempo in TEMPOS))

    def factors(self, metric):
        """Return multipliers of the home and the away team's count."""
        tempo, own, rival = self.tempo_factor(metric), *DEEP_EFFECT.get(metric, (1.0, 1.0))
        own, rival = 1 + self.deep_weight * (own - 1), 1 + self.deep_weight * (rival - 1)
        if self.deep_side == 'home':
            return tempo * own, tempo * rival
        if self.deep_side == 'away':
            return tempo * rival, tempo * own
        return tempo, tempo


def share_below(value):
    """Return the share of a normal distribution below the value."""
    return (1 + erf(value / sqrt(2))) / 2


def tempo_chances(position, foresight=FORESIGHT):
    """Turn a pre-match position in standard deviations into chances of each third of real tempo."""
    noise = sqrt(1 - foresight ** 2)
    low = share_below((-THIRD - foresight * position) / noise)
    below_high = share_below((THIRD - foresight * position) / noise)
    return {'cautious': low, 'balanced': below_high - low, 'open': 1 - below_high}


def leading(chances):
    """Return the most likely tempo, balanced when no tempo clearly leads."""
    tempo = max(chances, key=chances.get)
    return tempo if chances[tempo] >= CLEAR_TEMPO else 'balanced'


def called(statistical, tempo=None, confidence='medium'):
    """Mix the analyst's call into the statistical chances."""
    if tempo is None:
        return dict(statistical)
    weight = CONFIDENCE[confidence]
    return {name: (1 - weight) * chance + weight * (name == tempo) for name, chance in statistical.items()}


def tempo_index(counts, averages):
    """Return shots and touches in the box of both teams against the league average. 1 is an average match."""
    return mean(sum(counts[key]) / sum(averages[key]) for key in TEMPO_INPUTS)


class StyleModel:
    """Team rates of shots, box touches, high recoveries, possession and final-third entries."""

    def __init__(self, games, moment):
        self.games = [game for game in games if game.kickoff < moment
                      and all(game.counts(key) is not None for key in PROFILE)]
        self.is_ready = len(self.games) >= LEAST_MATCHES
        if not self.is_ready:
            return
        self.models, self.averages = {}, {}
        for key in PROFILE:
            values = {game.id: game.counts(key) for game in self.games}
            average = mean(count for pair in values.values() for count in pair)
            self.models[key] = fit(self.games, moment, values, half_life=HALF_LIFE_DAYS,
                                   strength_prior=STYLE_PRIOR * average, venue_prior=NO_VENUE_SPLIT, chances_weight=1)
            self.averages[key] = self.models[key].home_goals, self.models[key].away_goals
        indexes = [self.index(game.home_id, game.away_id) for game in self.games]
        self.middle, self.width = mean(indexes), pstdev(indexes)

    def expect(self, home_id, away_id):
        return {key: self.models[key].expected_goals(home_id, away_id) for key in PROFILE}

    def index(self, home_id, away_id):
        return tempo_index(self.expect(home_id, away_id), self.averages)

    def position(self, home_id, away_id):
        return (self.index(home_id, away_id) - self.middle) / self.width


def depth(expected, averages, side):
    """Return high recoveries, possession and final-third entries against the league average. Low means deep."""
    return mean(expected[key][side] / averages[key][side] for key in STYLE_INPUTS)


def foresee(games, moment, home_id, away_id, call=None):
    """Return the expected character. The call is the analyst's {tempo, confidence, deep_side}."""
    call = call or {}
    model = StyleModel(games, moment)
    if model.is_ready:
        statistical = tempo_chances(model.position(home_id, away_id))
        expected = model.expect(home_id, away_id)
        depths = [depth(expected, model.averages, side) for side in (0, 1)]
        profile = {'matches': len(model.games), 'expected': expected, 'averages': model.averages, 'depth': depths}
    else:
        statistical, depths = tempo_chances(0), [1, 1]
        profile = {'matches': len(model.games), 'expected': {}, 'averages': {}, 'depth': depths}
    chances = called(statistical, call.get('tempo'), call.get('confidence', 'medium'))
    likely_deep = SIDES[depths.index(min(depths))] if min(depths) < DEEP_LIMIT else None
    deep_side = call.get('deep_side') or likely_deep
    weight = CONFIDENCE[call.get('confidence', 'medium')] if call.get('deep_side') else 0.0
    return Character(statistical, chances, call.get('tempo') or leading(chances), deep_side, weight, profile)


def real_tempo(game, games):
    """Return (tempo index, its name) of a finished match against the league average before it, None without data."""
    model = StyleModel(games, game.kickoff)
    counts = {key: game.counts(key) for key in TEMPO_INPUTS}
    if not model.is_ready or None in counts.values():
        return None
    index = tempo_index(counts, model.averages)
    return index, TEMPOS[(index > THIRDS[0]) + (index > THIRDS[1])]
