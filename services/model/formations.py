"""How formations do against each other beyond the strength of the teams."""
from collections import defaultdict
from dataclasses import dataclass, field
import json

from services.match_data.history import league_chances
from services.match_data.matches import SEASONS
from services.match_data.source import CACHE, unfinished_refresh
from services.match_data.squads import all_match_formations
from services.model.goals import CHANCES_WEIGHT, HALF_LIFE_DAYS, STRENGTH_PRIOR, VENUE_PRIOR, WARM_UP, fit

PRIOR_MATCHES = 115
LOWEST_MEAN = 0.2


@dataclass(frozen=True)
class FormationMatch:
    """One side of a league match. Surplus is the goal difference beyond the expected one."""
    season: int
    own: str
    rival: str
    points: int
    scored: int
    conceded: int
    surplus: float


@dataclass
class Effect:
    matches: int = 0
    surplus: list = field(default_factory=list)

    @property
    def shrunk(self):
        """Return goals per match the pair is worth, close to zero when there are few matches."""
        return sum(self.surplus) / (len(self.surplus) + PRIOR_MATCHES)


def expected_file():
    return CACHE / f'expected-{SEASONS[0]}-{HALF_LIFE_DAYS}-{STRENGTH_PRIOR:g}-{VENUE_PRIOR:g}-{CHANCES_WEIGHT:g}.json'


def expected_history(history, seasons, chances=None):
    """Return {match id: expected goals before the match}. Computed once, since the past does not change.

    The first matches of the covered seasons are left out: there is too little before them to know the teams.
    After an unfinished refresh some xG may be missing, so nothing is stored until it is repeated.
    """
    file = expected_file()
    known = json.loads(file.read_text(encoding='utf-8')) if file.exists() else {}
    days, finished = defaultdict(list), sorted((match for match in history if match.finished), key=lambda match: match.kickoff)
    for match in finished[WARM_UP:]:
        if match.season in seasons and match.id not in known:
            days[match.kickoff.date()].append(match)
    if days and chances is None:
        chances = league_chances()
    for played in days.values():
        model = fit(history, min(match.kickoff for match in played), chances)
        known.update({match.id: model.expected_goals(match.home_id, match.away_id) for match in played})
    if days and unfinished_refresh() is None:
        CACHE.mkdir(exist_ok=True)
        file.write_text(json.dumps(known), encoding='utf-8')
    return known


def formation_matches(history, before=None, formations=None, chances=None):
    """Return both sides of finished league matches with known formations."""
    expected = expected_history(history, SEASONS, chances)
    matches = [match for match in history if match.id in expected and match.finished and (before is None or match.kickoff < before)]
    shapes = (all_match_formations(matches) if formations is None
              else (formations.get(match.id, (None, None)) for match in matches))
    rows = []
    for match, (home, away) in zip(matches, shapes):
        if home and away:
            home_mean, away_mean = expected[match.id]
            surplus = match.home_goals - match.away_goals - (home_mean - away_mean)
            rows.append(FormationMatch(match.season, home, away, match.points(match.home_id), match.home_goals,
                                       match.away_goals, surplus))
            rows.append(FormationMatch(match.season, away, home, match.points(match.away_id), match.away_goals,
                                       match.home_goals, -surplus))
    return rows


def pair_effects(rows):
    """Return {(own formation, rival formation): Effect}, same formations are left out."""
    effects = defaultdict(Effect)
    for row in rows:
        if row.own != row.rival:
            effects[row.own, row.rival].surplus.append(row.surplus)
            effects[row.own, row.rival].matches += 1
    return effects


def shift(means, effect):
    """Move the expected goal difference by the effect, half to each team."""
    home, away = means
    return max(LOWEST_MEAN, home + effect / 2), max(LOWEST_MEAN, away - effect / 2)
