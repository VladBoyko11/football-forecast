"""Price every BetKing selection for one match and name the most likely one."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from services.match_data.markdown import KYIV
from services.model.events import chance_more, chance_over
from services.model.goals import score_grid
from services.model.verdict import result_of

MAX_AGE = timedelta(minutes=60)
USUAL_MARGIN = 1.08
ODDS_RANGE = (1.3, 5.0)
LEAST_CHANCE = 0.3
VALUE, FAIR = 0.03, -0.03
GOAL_MARKETS = ('1x2', 'double_chance', 'btts', 'total_goals', 'home_goals', 'away_goals')
COUNT_MARKETS = {
    'total_corners': ('corners_taken', 'total'), 'home_corners': ('corners_taken', 'home'),
    'away_corners': ('corners_taken', 'away'), 'total_cards': ('card_points', 'total'),
    'home_cards': ('card_points', 'home'), 'away_cards': ('card_points', 'away'),
    'total_shots': ('shots', 'total'), 'total_shots_on_target': ('shots_on_target', 'total'),
}
MORE_MARKETS = {'corners_1x2': 'corners_taken', 'cards_1x2': 'card_points'}
ANALYSTS = {'card_points': 'cards', 'corners_taken': 'corners'}
TRUST = {
    '1x2': 0.3, 'double_chance': 0.3, 'btts': 0.25, 'total_goals': 0.25, 'home_goals': 0.3, 'away_goals': 0.3,
    'total_corners': 0.2, 'home_corners': 0.4, 'away_corners': 0.4, 'corners_1x2': 0.4,
    'total_cards': 0.35, 'home_cards': 0.35, 'away_cards': 0.35, 'cards_1x2': 0.3,
    'total_shots': 0.35, 'total_shots_on_target': 0.25, 'penalty': 0.1,
}
TITLES = {
    '1x2': 'match result', 'double_chance': 'double chance', 'btts': 'both teams to score', 'total_goals': 'total goals',
    'home_goals': '{home} goals', 'away_goals': '{away} goals', 'total_corners': 'total corners',
    'home_corners': '{home} corners', 'away_corners': '{away} corners', 'corners_1x2': 'most corners',
    'total_cards': 'total cards', 'home_cards': '{home} cards', 'away_cards': '{away} cards', 'cards_1x2': 'most cards',
    'total_shots': 'total shots', 'total_shots_on_target': 'total shots on target', 'penalty': 'penalty awarded',
}


@dataclass(frozen=True)
class Priced:
    """One selection: chances from the model, the league and the bookmaker, the blend, and the expected return."""
    market: str
    selection: str
    line: Optional[float]
    odds: float
    model: float
    league: float
    bookmaker: float
    chance: float
    edge: float

    @property
    def is_eligible(self):
        """A pick needs a usable price and a chance that is not a long shot."""
        return ODDS_RANGE[0] <= self.odds <= ODDS_RANGE[1] and self.chance >= LEAST_CHANCE

    @property
    def grade(self):
        return 'value' if self.edge >= VALUE else 'fair price' if self.edge >= FAIR else 'overpriced'

    @property
    def needed_odds(self):
        """The lowest price at which the pick would return a profit in the long run."""
        return 1 / self.chance


def title(market, selection, line, home, away):
    """Name a selection in words."""
    names = {'home': home, 'away': away, 'draw': 'draw'}
    words = ' or '.join(names.get(part, part) for part in selection.split('_'))
    name = TITLES[market].format(home=home, away=away)
    return f'{name[0].upper()}{name[1:]}: {words}{"" if line is None else f" {line:g}"}'


def book_problem(book, fixture, now):
    """Return why a price list does not suit this match, or None."""
    if not fixture.is_league or fixture.is_neutral:
        return 'the model covers Premier League matches only'
    captured = datetime.fromisoformat(book['captured_at'])
    if not captured <= now < fixture.kickoff:
        return 'prices are from the future or the match has started'
    if now - captured > MAX_AGE:
        return f'prices are older than {MAX_AGE.seconds // 60} minutes, read the page again'
    if book['kickoff_clock'] and book['kickoff_clock'] != f'{fixture.kickoff.astimezone(KYIV):%H:%M}':
        return 'the page shows another kickoff time'
    return None if book['quotes'] else 'the page had no known markets'


def goal_chance(grid, market, selection, line):
    """Add up the scores that win a goal market."""
    def wins(home, away):
        if market in ('1x2', 'double_chance'):
            return result_of(home, away) in selection.split('_')
        if market == 'btts':
            return bool(home and away) == (selection == 'yes')
        goals = {'total_goals': home + away, 'home_goals': home, 'away_goals': away}[market]
        return (goals > line) == (selection == 'over')
    return sum(chance for score, chance in grid.items() if wins(*score))


def count_chance(average, spread, selection, line):
    over = chance_over(average, spread, line)
    return over if selection in ('over', 'yes') else 1 - over


class Pricer:
    """Chances of any known selection from expected goals and expected counts."""

    def __init__(self, means, league_means, events):
        self.grids = {'model': score_grid(*means), 'league': score_grid(*league_means)}
        self.events = events

    def chances(self, market, selection, line):
        """Return (chance in this match, league chance), or None without data."""
        if market in GOAL_MARKETS:
            return tuple(goal_chance(self.grids[source], market, selection, line) for source in ('model', 'league'))
        if market == 'penalty':
            line, metric, side = 0.5, 'penalties', 'total'
        elif market in COUNT_MARKETS:
            metric, side = COUNT_MARKETS[market]
        else:
            metric, side = MORE_MARKETS[market], None
        expected = self.events.get(metric)
        if expected is None:
            return None
        if side is None:
            return chance_more(expected)[selection], chance_more(expected.league())[selection]
        return tuple(count_chance(average, expected.scatter(side), selection, line)
                     for average in (expected.mean(side), expected.league_mean(side)))


def bookmaker_chances(quotes):
    """Remove the margin. A market with a missing side gets the usual margin."""
    groups = defaultdict(list)
    for quote in quotes:
        groups[quote['market'], quote['line']].append(quote)
    found = {}
    for (market, line), group in groups.items():
        size = 3 if market in ('1x2', 'double_chance', *MORE_MARKETS) else 2
        ways = 2 if market == 'double_chance' else 1
        total = sum(1 / quote['odds'] for quote in group)
        margin = total / ways if len(group) == size else USUAL_MARGIN
        for quote in group:
            found[market, quote['selection'], line] = 1 / quote['odds'] / margin
    return found


def price(quotes, pricer):
    """Return every selection with known chances, the most likely first."""
    fair, found = bookmaker_chances(quotes), []
    for quote in quotes:
        key = quote['market'], quote['selection'], quote['line']
        chances = pricer.chances(*key)
        if chances is None:
            continue
        chance = fair[key] + TRUST[quote['market']] * (chances[0] - fair[key])
        found.append(Priced(*key, quote['odds'], *chances, fair[key], chance, chance * quote['odds'] - 1))
    return sorted(found, key=lambda item: (-item.chance, -item.edge))


def agrees(item, score):
    """Tell whether a selection wins at the forecast score. Cards, corners and shots never contradict it."""
    return item.market not in GOAL_MARKETS or is_won(item.market, item.selection, item.line, score, {})


def analyst_of(market):
    """Name who checks the market before the bet: cards, corners, or None for every other market."""
    metric = COUNT_MARKETS[market][0] if market in COUNT_MARKETS else MORE_MARKETS.get(market)
    return ANALYSTS.get(metric)


def rejection_of(item, rejected):
    """Return the analyst's rejection of the selection, or None. A rejection without a line holds every line."""
    return next((one for one in rejected if (one['market'], one['selection']) == (item.market, item.selection)
                 and one['line'] in (None, item.line)), None)


def pick_of(ranked, score, rejected=()):
    """Name the most likely eligible selection that wins at the forecast score, or the most likely one if none does.

    A selection rejected by an analyst is passed over. Its chance and price stay as they are.
    """
    eligible = [item for item in ranked if item.is_eligible and rejection_of(item, rejected) is None]
    return next((item for item in eligible if agrees(item, score)), eligible[0] if eligible else None)


def usual_lines(events):
    """Return the half line nearest to the league average for each count, to show leanings without prices."""
    for market, (metric, side) in COUNT_MARKETS.items():
        if metric in events:
            yield market, int(events[metric].league_mean(side)) + 0.5
    yield 'total_goals', 2.5


def leanings(pricer):
    """Return (market, selection, line, chance here, league chance), the biggest difference first."""
    found = []
    for market, line in usual_lines(pricer.events):
        here, league = pricer.chances(market, 'over', line)
        found.append((market, 'over', line, here, league) if here >= league else (market, 'under', line, 1 - here, 1 - league))
    return sorted(found, key=lambda row: row[4] - row[3])


def is_won(market, selection, line, score, counts):
    """Settle a selection after the match. Counts are {metric: (home, away)}. Return None without the count."""
    if market in GOAL_MARKETS:
        return goal_chance({score: 1}, market, selection, line) == 1
    metric = 'penalties' if market == 'penalty' else COUNT_MARKETS[market][0] if market in COUNT_MARKETS else MORE_MARKETS[market]
    values = counts.get(metric)
    if values is None:
        return None
    if market in MORE_MARKETS:
        return result_of(*values) == selection
    if market == 'penalty':
        return (sum(values) > 0) == (selection == 'yes')
    side = COUNT_MARKETS[market][1]
    return ({'total': sum(values), 'home': values[0], 'away': values[1]}[side] > line) == (selection == 'over')
