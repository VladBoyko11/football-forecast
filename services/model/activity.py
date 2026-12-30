"""How a match was played, apart from its score: who had the ball and who created big chances.

Active: both teams attack and create. Passive: one team keeps the ball but creates little, the other defends. Mixed: anything else.
"""
from dataclasses import dataclass
from typing import Optional

from services.model.events import SIDES
from services.model.verdict import LINE

ACTIVITIES = ('active', 'mixed', 'passive')
BOTH = 'both'
CONTROL = 58
FEW_CHANCES = 2
LEAST_OF_EACH, LEAST_TOGETHER = 2, 5


@dataclass(frozen=True)
class Behaviour:
    """What kind of match it was and who attacked, None when no team clearly did."""
    activity: str
    attacking_side: Optional[str] = None


@dataclass(frozen=True)
class Norm:
    """How often one kind of match happens and how many goals it brings."""
    matches: int
    share: float
    goals: Optional[float]
    over: Optional[float]


def other(side):
    return SIDES[side == 'home']


def behaviour(game):
    """Return how a finished match was played, None without possession or big chances."""
    possession, chances = game.counts('possession'), game.counts('big_chances')
    if possession is None or chances is None:
        return None
    if min(chances) >= LEAST_OF_EACH and sum(chances) >= LEAST_TOGETHER:
        return Behaviour('active', BOTH)
    if max(possession) >= CONTROL and max(chances) <= FEW_CHANCES:
        return Behaviour('passive', SIDES[possession.index(max(possession))])
    return Behaviour('mixed')


def activity_norms(games):
    """Return {activity: Norm} over the matches with data."""
    known = [(game, found.activity) for game in games if (found := behaviour(game))]
    norms = {}
    for name in ACTIVITIES:
        totals = [game.home_goals + game.away_goals for game, activity in known if activity == name]
        norms[name] = Norm(len(totals), len(totals) / len(known) if known else 0,
                           sum(totals) / len(totals) if totals else None,
                           sum(total > LINE for total in totals) / len(totals) if totals else None)
    return norms
