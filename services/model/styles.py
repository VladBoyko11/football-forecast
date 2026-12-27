"""Tactical profile of league teams from match statistics."""
from collections import defaultdict
from dataclasses import dataclass, field
from statistics import mean

from services.match_data.matches import CURRENT_SEASON, all_match_stats
from services.model.formations import expected_history

STYLE_SEASONS = (CURRENT_SEASON - 1, CURRENT_SEASON)
LEADERS = 6


@dataclass(frozen=True)
class Metric:
    title: str
    digits: int
    count: object
    is_better_high: bool = True


@dataclass(frozen=True)
class Trait:
    """A tactic shown by the teams that rank highest in its metric."""
    slug: str
    title: str
    metric: str


@dataclass
class TeamStyle:
    season: int
    team_id: str
    matches: int = 0
    points: int = 0
    surplus: list = field(default_factory=list)
    sums: dict = field(default_factory=lambda: defaultdict(list))
    values: dict = field(default_factory=dict)
    ranks: dict = field(default_factory=dict)

    def has(self, trait):
        return self.ranks[trait.metric] <= LEADERS


def part(stats, top, bottom):
    whole = sum(stats.get(key, 0) for key in bottom)
    return 100 * sum(stats.get(key, 0) for key in top) / whole if whole else 0.0


RECOVERIES = ('possWonDef3rd', 'possWonMid3rd', 'possWonAtt3rd')
METRICS = {
    'possession': Metric('Possession, %', 1, lambda own, rival: own.get('possessionPercentage', 0)),
    'pressing': Metric('Final-third recoveries', 1, lambda own, rival: own.get('possWonAtt3rd', 0)),
    'direct': Metric('Long passes, % of total', 1, lambda own, rival: part(own, ['totalLongBalls'], ['totalPass'])),
    'deep': Metric('Defensive-third recoveries, % of total', 1, lambda own, rival: part(own, ['possWonDef3rd'], RECOVERIES)),
    'set_pieces': Metric('Set-piece shots, % of total', 1,
                         lambda own, rival: part(own, ['attSetpiece', 'attCorner'], ['totalScoringAtt'])),
    'counter': Metric('Fast breaks', 2, lambda own, rival: own.get('totalFastbreak', 0)),
    'crosses': Metric('Open-play crosses', 1, lambda own, rival: own.get('totalCrossNocorner', 0)),
    'shots': Metric('Shots', 1, lambda own, rival: own.get('totalScoringAtt', 0)),
    'attack': Metric('xG', 2, lambda own, rival: own.get('expectedGoals', 0)),
    'defence': Metric('xG against', 2, lambda own, rival: rival.get('expectedGoals', 0), False),
}
TRAITS = (
    Trait('possession', 'Possession', 'possession'),
    Trait('high-press', 'High press', 'pressing'),
    Trait('direct-play', 'Direct play', 'direct'),
    Trait('low-block', 'Low block', 'deep'),
    Trait('counter-attack', 'Counterattack', 'counter'),
    Trait('set-pieces', 'Set pieces', 'set_pieces'),
)


def finished_league(history, season):
    return [match for match in history if match.season == season and match.finished]


def season_styles(season, matches, stats, expected):
    """Average the metrics of every team and rank the teams, the first place is the highest value."""
    teams = {}
    for match in matches:
        extra = match.home_goals - match.away_goals - (expected[match.id][0] - expected[match.id][1])
        for team_id, side, other, sign in ((match.home_id, 'home', 'away', 1), (match.away_id, 'away', 'home', -1)):
            style = teams.setdefault(team_id, TeamStyle(season, team_id))
            style.matches += 1
            style.points += match.points(team_id)
            style.surplus.append(sign * extra)
            for key, metric in METRICS.items():
                style.sums[key].append(metric.count(stats[match.id][side], stats[match.id][other]))
    for key, metric in METRICS.items():
        for style in teams.values():
            style.values[key] = mean(style.sums[key])
        ordered = sorted(teams.values(), key=lambda style: style.values[key], reverse=metric.is_better_high)
        for place, style in enumerate(ordered, 1):
            style.ranks[key] = place
    return teams


def league_styles(history):
    """Return {season: {team id: TeamStyle}} for the last two seasons."""
    expected = expected_history(history, STYLE_SEASONS)
    seasons = {season: finished_league(history, season) for season in STYLE_SEASONS}
    return {season: season_styles(season, matches, all_match_stats(matches), expected) for season, matches in seasons.items()}


def trait_clashes(history, styles):
    """Return {(own trait, rival trait): goal differences beyond the expected ones}."""
    expected, clashes = expected_history(history, STYLE_SEASONS), defaultdict(list)
    for season, teams in styles.items():
        for match in finished_league(history, season):
            extra = match.home_goals - match.away_goals - (expected[match.id][0] - expected[match.id][1])
            home, away = teams[match.home_id], teams[match.away_id]
            for own in TRAITS:
                for rival in TRAITS:
                    if home.has(own) and away.has(rival):
                        clashes[own.slug, rival.slug].append(extra)
                    if away.has(own) and home.has(rival):
                        clashes[own.slug, rival.slug].append(-extra)
    return clashes
