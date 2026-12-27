"""Form, minutes and line-up conclusions shared by the team docs and the forecast."""
from dataclasses import dataclass, field, replace

from services.match_data.positions import best_places, lineup_roles, role_fit, role_sides, role_starts, shared_places

LAST = 5
LINEUP_WINDOW = 6
RECENCY = 0.5
REGULAR_SHARE = 0.5
PLACE_WEIGHTS = {'recent starts': 1.0, 'recent starts there': 1.0, 'season starts there': 0.5, 'fit': 1.0}
KEPT_PLACE_STEP, RANK_STEP = 1e-3, 1e-6
VENUE_NAMES = {'home': 'at home', 'away': 'away', 'neutral': 'at a neutral ground'}


@dataclass
class Record:
    """Totals of a set of matches for one team."""
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    scored: int = 0
    conceded: int = 0
    clean_sheets: int = 0
    expected_for: list = field(default_factory=list)
    expected_against: list = field(default_factory=list)

    @property
    def points(self):
        return 3 * self.won + self.drawn

    @property
    def points_per_match(self):
        return self.points / self.played if self.played else 0.0


@dataclass
class PlayerSeason:
    """Everything a player did in official matches of the season."""
    player_id: str
    name: str
    position: str
    starts: int = 0
    appearances: int = 0
    minutes: int = 0
    goals: int = 0
    assists: int = 0
    recent_starts: int = 0
    recent_minutes: int = 0


@dataclass(frozen=True)
class Place:
    """One place of the formation. The player is None when nobody available plays there."""
    role: str
    player: object


@dataclass
class ExpectedLineup:
    """A line-up before the match. The left out are available regulars who found no place in it."""
    formation: str
    starters: list
    missing: list
    is_complete: bool
    is_official: bool = False
    is_formation_known: bool = True
    places: list = field(default_factory=list)
    left_out: list = field(default_factory=list)

    @property
    def has_rows(self):
        """Tell whether the starters stand in the order of the formation."""
        return self.is_formation_known if self.is_official else bool(self.places)


def side_stats(stats, match, team_id):
    """Return match statistics of the team and of its opponent."""
    side = match.side(team_id)
    return stats.get(side, {}), stats.get('away' if side == 'home' else 'home', {})


def result_letter(match, team_id):
    return {3: 'W', 1: 'D', 0: 'L'}[match.points(team_id)]


def record(matches, team_id, stats=None):
    """Sum results, and expected goals over the matches where the source has them."""
    total = Record()
    for match in matches:
        scored, conceded = match.goals(team_id)
        total.played += 1
        total.won += scored > conceded
        total.drawn += scored == conceded
        total.lost += scored < conceded
        total.scored += scored
        total.conceded += conceded
        total.clean_sheets += conceded == 0
        own, rival = side_stats((stats or {}).get(match.id, {}), match, team_id)
        if 'expectedGoals' in own and 'expectedGoals' in rival:
            total.expected_for.append(own['expectedGoals'])
            total.expected_against.append(rival['expectedGoals'])
    return total


def player_seasons(lineups):
    """Sum appearances of every player. The line-ups go from the oldest to the newest."""
    players = {}
    for index, lineup in enumerate(lineups):
        is_recent = index >= len(lineups) - LAST
        for appearance in lineup.starters + lineup.substitutes:
            player = players.setdefault(
                appearance.player_id, PlayerSeason(appearance.player_id, appearance.name, appearance.position))
            player.position = player.position if appearance.position == '—' else appearance.position
            player.appearances += 1
            player.starts += appearance.started
            player.minutes += appearance.minutes
            player.goals += appearance.goals
            player.assists += appearance.assists
            player.recent_starts += is_recent and appearance.started
            player.recent_minutes += appearance.minutes if is_recent else 0
    return players


def start_shares(lineups, recency=1.0):
    """Return {player id: share of starts}. Each older line-up weighs recency times the next one."""
    recent = lineups[-LINEUP_WINDOW:][::-1]
    total = sum(recency ** index for index in range(len(recent)))
    shares = {}
    for index, lineup in enumerate(recent):
        for starter in lineup.starters:
            shares[starter.player_id] = shares.get(starter.player_id, 0) + recency ** index / total
    return shares


def lineup_changes(lineups):
    """Return how many starters changed before each match except the first."""
    starters = [{starter.player_id for starter in lineup.starters} for lineup in lineups]
    return [len(current - previous) for previous, current in zip(starters, starters[1:])]


def role_shares(lineups, recency):
    """Return {(player id, role): share of recent starts in this role}, weighed like start_shares."""
    recent = lineups[-LINEUP_WINDOW:][::-1]
    total = sum(recency ** index for index in range(len(recent)))
    shares = {}
    for index, lineup in enumerate(recent):
        for place in lineup_roles(lineup).items():
            shares[place] = shares.get(place, 0) + recency ** index / total
    return shares


def fill_lines(latest, ranked):
    """Take the best ranked players of each line, as many as the latest line-up had."""
    starters = []
    for position in ('GK', 'DF', 'MF', 'FW'):
        needed = sum(starter.position == position for starter in latest.starters)
        starters += [player for player in ranked if player.position == position][:needed]
    return starters


def fill_places(lineups, known, ranked, shares):
    """Give every place of the latest formation to one player who starts lately and plays there.

    Returns places in the order of the formation, None when the formation is not understood.
    """
    latest, roles = lineups[-1], list(lineup_roles(lineups[-1]).values())
    if not roles:
        return None
    lately, starts = role_shares(lineups, RECENCY), role_starts(known)

    def value(order, player, role, starter):
        fit = role_fit(role, starts.get(player.player_id), player.position)
        if fit is None:
            return None
        signs = {'recent starts': shares.get(player.player_id, 0), 'recent starts there': lately.get((player.player_id, role), 0),
                 'season starts there': starts[player.player_id][role] / len(known) if player.player_id in starts else 0, 'fit': fit}
        steps = (player.player_id == starter.player_id) * KEPT_PLACE_STEP - order * RANK_STEP
        return sum(PLACE_WEIGHTS[name] * sign for name, sign in signs.items()) + steps

    chosen = best_places({order: [value(order, player, role, starter) for role, starter in zip(roles, latest.starters)] for order, player in enumerate(ranked)}, len(roles))
    taken, sides = {place: ranked[order] for place, order in chosen.items()}, role_sides(known)
    for places in shared_places(latest.formation, roles):
        filled = [place for place in places if place in taken]
        taken.update(zip(filled, sorted((taken[place] for place in filled), key=lambda player: sides.get((player.player_id, roles[places[0]]), 0.5))))
    return [Place(role, replace(taken[index], position=starter.position) if index in taken else None)
            for index, (role, starter) in enumerate(zip(roles, latest.starters))]


def expected_lineup(lineups, statuses, gone, every_lineup=(), by_place=True):
    """Expect the latest league formation with available players who start lately, each where he plays.

    The league decides the order. Line-ups of every competition only add roles and backups who play in cups.
    """
    shares, regular = start_shares(lineups, RECENCY), start_shares(lineups)
    known = list(every_lineup) or list(lineups)
    seasons = player_seasons(known)
    players = {appearance.player_id: appearance for lineup in known for appearance in lineup.starters + lineup.substitutes}
    ranked = sorted(players.values(), key=lambda player: (
        -shares.get(player.player_id, 0), -seasons[player.player_id].minutes, player.name))
    unavailable = gone | {player_id for player_id, status in statuses.items() if status.is_out}
    missing = [player for player in ranked
               if player.player_id in unavailable and regular.get(player.player_id, 0) >= REGULAR_SHARE]
    available = [player for player in ranked if player.player_id not in unavailable]
    places = fill_places(lineups, known, available, shares) if by_place else None
    starters = fill_lines(lineups[-1], available) if places is None else [place.player for place in places if place.player]
    chosen = {player.player_id for player in starters}
    left_out = [player for player in available
                if player.player_id not in chosen and regular.get(player.player_id, 0) >= REGULAR_SHARE]
    return ExpectedLineup(lineups[-1].formation, starters, missing, len(starters) == 11, places=places or [], left_out=left_out)


def compare_lineup(lineup, lineups):
    """Return regulars absent from the published line-up and the starters who replace them."""
    shares = start_shares(lineups)
    names = {starter.player_id: starter for past in lineups[-LINEUP_WINDOW:] for starter in past.starters}
    published = {starter.player_id for starter in lineup.starters}
    absent = [names[player_id] for player_id, share in shares.items()
              if share >= REGULAR_SHARE and player_id not in published]
    new = [starter for starter in lineup.starters if shares.get(starter.player_id, 0) < REGULAR_SHARE]
    return absent, new
