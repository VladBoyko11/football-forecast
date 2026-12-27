"""Player ratings from five past seasons and the current one, and the creative strength of a line-up."""
from dataclasses import dataclass
from math import exp
from statistics import mean, pstdev

from services.match_data.history import career_lines, recent_matches
from services.match_data.matches import CURRENT_SEASON
from services.match_data.squads import fantasy_players

AVERAGE = 6.5
STEP = 0.6
LIMITS = (3.0, 10.0)
SEASON_DECAY = 0.7
RATING_PRIOR_MINUTES = 1500
CREATION_PRIOR_MINUTES = 600
REGULAR_PART = 900 / 3420
SHOWN_PART = 0.2
USUAL_LINEUPS = 10
LINEUP_WEIGHT = 0.2
RECENT = 5
TREND = 0.4
LEAST_LINEUPS = 5
RELIABLE_MINUTES = (1500, 4000)
CREATION_BY_POSITION = {'GK': 0.0, 'DF': 0.08, 'MF': 0.22, 'FW': 0.42}


@dataclass(frozen=True)
class PlayerRating:
    """Ratings on a scale where 6.5 is an average regular of the same position."""
    player_id: str
    name: str
    team_id: str
    position: str
    seasons: dict
    before: float
    current: float
    recent: float
    estimate: float
    minutes: int
    evidence: float
    creation: float

    @property
    def reliability(self):
        low, high = RELIABLE_MINUTES
        return 'low' if self.evidence < low else 'medium' if self.evidence < high else 'high'

    @property
    def verdict(self):
        if self.current is None:
            return 'limited time this season'
        if self.before is None:
            return 'no previous comparison'
        change = self.current - self.before
        return 'better than before' if change >= TREND else 'worse than before' if change <= -TREND else 'at usual level'


def full_season(lines):
    return max((line.minutes for line in lines.values()), default=0)


def baselines(lines):
    """Return the mean and the deviation of points per 90 minutes among regulars of each position."""
    least = full_season(lines) * REGULAR_PART
    found = {}
    for position in CREATION_BY_POSITION:
        values = [line.points * 90 / line.minutes for line in lines.values()
                  if line.position == position and line.minutes and line.minutes >= least]
        if len(values) > 1 and pstdev(values):
            found[position] = mean(values), pstdev(values)
    return found


def standard_score(line, base):
    average, deviation = base[line.position]
    return (line.points * 90 / line.minutes - average) / deviation


def to_rating(value):
    low, high = LIMITS
    return max(low, min(high, AVERAGE + STEP * value))


def blend(scores, upto=CURRENT_SEASON):
    """Average {season: (score, minutes)}: newer seasons weigh more, few minutes stay close to the average."""
    weighted = [(score, minutes * SEASON_DECAY ** (upto - season)) for season, (score, minutes) in scores.items()]
    evidence = sum(weight for _, weight in weighted)
    return sum(score * weight for score, weight in weighted) / (evidence + RATING_PRIOR_MINUTES), evidence


def weighted_level(scores):
    """Average seasons without pulling them to 6.5, so that the level compares fairly with one season."""
    weights = {season: minutes * SEASON_DECAY ** (CURRENT_SEASON - season) for season, (_, minutes) in scores.items()}
    return sum(scores[season][0] * weight for season, weight in weights.items()) / sum(weights.values())


def creation_rate(player_id, career, upto=CURRENT_SEASON):
    """Return expected goals and assists per 90 minutes, pulled to the usual level of the position."""
    total = minutes = 0.0
    position = None
    for season, lines in career.items():
        line = lines.get(player_id)
        if line is None or season > upto:
            continue
        position = line.position
        if line.creation is not None:
            weight = SEASON_DECAY ** (upto - season)
            total += line.creation * 90 * weight
            minutes += line.minutes * weight
    usual = CREATION_BY_POSITION.get(position, CREATION_BY_POSITION['MF'])
    return (total + CREATION_PRIOR_MINUTES * usual) / (minutes + CREATION_PRIOR_MINUTES)


def recent_rating(fantasy_id, position, base):
    matches = recent_matches(fantasy_id)[-RECENT:]
    minutes = sum(row['minutes'] for row in matches)
    if minutes < 90 or position not in base:
        return None
    average, deviation = base[position]
    return to_rating((sum(row['bps'] for row in matches) * 90 / minutes - average) / deviation)


def rate_player(raw, career, bases, with_recent=False):
    """Rate one Fantasy player, None when there is not a single league minute to judge by."""
    player_id = str(raw['code'])
    played = {season: lines[player_id] for season, lines in career.items()
              if player_id in lines and lines[player_id].minutes and lines[player_id].position in bases[season]}
    if not played:
        return None
    scores = {season: (standard_score(line, bases[season]), line.minutes) for season, line in played.items()}
    shown = {season: to_rating(score) for season, (score, minutes) in scores.items()
             if minutes >= full_season(career[season]) * SHOWN_PART}
    past = {season: value for season, value in scores.items() if season != CURRENT_SEASON and season in shown}
    value, evidence = blend(scores)
    position = played[max(played)].position
    return PlayerRating(
        player_id=player_id, name=raw['web_name'], team_id=str(raw['team_code']), position=position,
        seasons={season: rating for season, rating in shown.items() if season != CURRENT_SEASON},
        before=to_rating(weighted_level(past)) if past else None,
        current=shown.get(CURRENT_SEASON),
        recent=recent_rating(raw['id'], position, bases[CURRENT_SEASON]) if with_recent else None,
        estimate=to_rating(value), minutes=played[CURRENT_SEASON].minutes if CURRENT_SEASON in played else 0,
        evidence=evidence, creation=creation_rate(player_id, career),
    )


def league_ratings(recent_for=None):
    """Return ratings of everyone now in the league. Recent matches are read only for one team."""
    career = career_lines()
    bases = {season: baselines(lines) for season, lines in career.items()}
    rated = (rate_player(raw, career, bases, str(raw['team_code']) == recent_for)
             for raw in fantasy_players() if raw['status'] != 'u' and str(raw['element_type']) in '1234')
    return [rating for rating in rated if rating]


def lineup_creation(player_ids, career):
    return sum(creation_rate(player_id, career) for player_id in player_ids)


def lineup_factor(starters, lineups, career):
    """Compare the creators in a line-up with the recent league line-ups of the team.

    Return the multiplier of expected goals and the difference in expected goals and assists per match,
    None for the difference when there are too few players or earlier line-ups to compare.
    """
    usual = [lineup_creation([player.player_id for player in lineup.starters], career)
             for lineup in lineups[-USUAL_LINEUPS:]]
    if len(usual) < LEAST_LINEUPS or len(starters) < 11:
        return 1.0, None
    change = lineup_creation([player.player_id for player in starters], career) - mean(usual)
    return exp(LINEUP_WEIGHT * change), change
