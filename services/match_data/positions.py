"""Roles on the pitch: where a formation puts a player and where he has really started."""
from collections import Counter, defaultdict
from statistics import mean

from services.match_data.lines import split_rows
from services.match_data.matches import CURRENT_SEASON, league_matches
from services.match_data.source import fetch_many
from services.match_data.squads import match_rows

GOALKEEPER, RIGHT_BACK, CENTRE_BACK, LEFT_BACK = 'goalkeeper', 'right-back', 'centre-back', 'left-back'
MIDFIELDER, ATTACKING = 'central midfielder', 'attacking midfielder'
RIGHT_WING, LEFT_WING, FORWARD = 'right winger', 'left winger', 'forward'
ROLES = (GOALKEEPER, RIGHT_BACK, CENTRE_BACK, LEFT_BACK, MIDFIELDER, RIGHT_WING, ATTACKING, LEFT_WING, FORWARD)
RELATED = {frozenset(pair) for pair in (
    (RIGHT_BACK, LEFT_BACK), (RIGHT_BACK, CENTRE_BACK), (LEFT_BACK, CENTRE_BACK), (RIGHT_BACK, RIGHT_WING),
    (LEFT_BACK, LEFT_WING), (CENTRE_BACK, MIDFIELDER), (MIDFIELDER, ATTACKING), (ATTACKING, RIGHT_WING),
    (ATTACKING, LEFT_WING), (ATTACKING, FORWARD), (RIGHT_WING, LEFT_WING), (RIGHT_WING, FORWARD), (LEFT_WING, FORWARD),
)}
ROLE_SEASONS = (CURRENT_SEASON - 2, CURRENT_SEASON - 1, CURRENT_SEASON)
OWN, FAMILIAR, NEAR, STRANGE, UNKNOWN = 'regular', 'familiar', 'related', 'unfamiliar', 'insufficient data'
OWN_SHARE, FAMILIAR_STARTS, FAMILIAR_SHARE, KNOWN_STARTS = 0.5, 3, 0.25, 3
POSITION_VALUES = {OWN: 1.0, FAMILIAR: 0.85, NEAR: 0.6, STRANGE: 0.0}
STOPGAP_FIT = 0.3
ROLE_LINES = {
    GOALKEEPER: ('GK',), RIGHT_BACK: ('DF',), CENTRE_BACK: ('DF',), LEFT_BACK: ('DF',), MIDFIELDER: ('MF',),
    ATTACKING: ('MF', 'FW'), RIGHT_WING: ('MF', 'FW'), LEFT_WING: ('MF', 'FW'), FORWARD: ('FW',),
}
DEFENCES = {
    3: [CENTRE_BACK] * 3,
    4: [RIGHT_BACK, CENTRE_BACK, CENTRE_BACK, LEFT_BACK],
    5: [RIGHT_BACK, CENTRE_BACK, CENTRE_BACK, CENTRE_BACK, LEFT_BACK],
}
ATTACKS = {
    1: [FORWARD],
    2: [FORWARD] * 2,
    3: [RIGHT_WING, FORWARD, LEFT_WING],
    4: [RIGHT_WING, FORWARD, FORWARD, LEFT_WING],
}


def midfield_roles(size, is_first, is_last, has_wing_backs):
    """Name a row between the defence and the attack, from the right to the left."""
    right, left = (RIGHT_BACK, LEFT_BACK) if has_wing_backs else (RIGHT_WING, LEFT_WING)
    if size >= 4:
        return [right] + [MIDFIELDER] * (size - 2) + [left]
    if is_first or not is_last and size == 2:
        return [MIDFIELDER] * size
    return {1: [ATTACKING], 2: [ATTACKING] * 2, 3: [RIGHT_WING, ATTACKING, LEFT_WING]}[size]


def formation_roles(formation):
    """Return eleven roles in the order of the line-up, empty for a shape that is not understood.

    Behind a pair of forwards, or right in front of three defenders, wide midfielders are wing-backs.
    """
    sizes = [int(size) for size in formation.split('-') if size.isdigit()]
    if len(sizes) < 3 or sum(sizes) != 10 or sizes[0] not in DEFENCES or sizes[-1] not in ATTACKS:
        return []
    roles, rows = [GOALKEEPER] + DEFENCES[sizes[0]], sizes[1:-1]
    for index, size in enumerate(rows):
        has_wing_backs = sizes[0] == 3 and (index == 0 or sizes[-1] > 1)
        roles += midfield_roles(size, index == 0, index == len(rows) - 1, has_wing_backs)
    return roles + ATTACKS[sizes[-1]]


def lineup_roles(lineup):
    """Return {player id: role} of the starters, empty when the formation is unknown."""
    roles = formation_roles(lineup.formation)
    return {player.player_id: role for player, role in zip(lineup.starters, roles)} if len(lineup.starters) == len(roles) else {}


def role_starts(lineups):
    """Return {player id: Counter of roles} over the line-ups."""
    found = defaultdict(Counter)
    for lineup in lineups:
        for player, role in lineup_roles(lineup).items():
            found[player][role] += 1
    return found


def league_role_history(before=None):
    """Count starts of every player by role in league matches of three seasons, whatever club he played for."""
    matches = [match for season in ROLE_SEASONS for match in league_matches(season)
               if match.finished and (before is None or match.kickoff < before)]
    history = defaultdict(Counter)
    for sides in fetch_many(match_rows, matches):
        for formation, rows in sides:
            players, roles = [player for row in rows for player in row], formation_roles(formation)
            if len(players) == len(roles):
                for player, role in zip(players, roles):
                    history[player][role] += 1
    return history


def role_history(matches, lineups, before=None):
    """Add cup and European starts of the team this season to the league history."""
    history = league_role_history(before)
    for match, lineup in zip(matches, lineups):
        if not match.is_league:
            for player, role in lineup_roles(lineup).items():
                history[player][role] += 1
    return history


def familiar_roles(starts):
    """Return roles a player is used to, the most frequent first: enough starts there, or a fair part of all."""
    total = sum(starts.values())
    return [role for role, count in sorted(starts.items(), key=lambda item: (-item[1], ROLES.index(item[0])))
            if count >= FAMILIAR_STARTS or count / total >= FAMILIAR_SHARE]


def position_status(role, starts):
    """Tell how usual a role is: the player's own, familiar, next to a familiar one, or strange."""
    total = sum(starts.values())
    if total < KNOWN_STARTS:
        return UNKNOWN
    familiar = familiar_roles(starts)
    if starts[role] == max(starts.values()) or starts[role] / total >= OWN_SHARE:
        return OWN
    if role in familiar:
        return FAMILIAR
    return NEAR if any(frozenset((role, other)) in RELATED for other in familiar) else STRANGE


def role_fit(role, starts, position):
    """Tell from 0 to 1 how well a player suits a place, None when he should not take it.

    Whoever plays next to the place is a stopgap. So is one who has not started yet, if his line fits.
    """
    if not starts:
        return STOPGAP_FIT if position in ROLE_LINES[role] else None
    familiar = familiar_roles(starts)
    if starts[role] == max(starts.values()):
        return POSITION_VALUES[OWN]
    if role in familiar:
        return POSITION_VALUES[FAMILIAR]
    return STOPGAP_FIT if any(frozenset((role, other)) in RELATED for other in familiar) else None


def shared_places(formation, roles):
    """Return groups of places which have the same role in the same row, from the right to the left."""
    groups = defaultdict(list)
    for index, row in enumerate(split_rows(formation, list(range(len(roles))))):
        for place in row:
            groups[index, roles[place]].append(place)
    return [places for places in groups.values() if len(places) > 1]


def role_sides(lineups):
    """Return {(player id, role): usual side among those who share the role in a row}, from 0 on the right to 1 on the left."""
    found = defaultdict(list)
    for lineup in lineups:
        starters, roles = [player.player_id for player in lineup.starters], list(lineup_roles(lineup).values())
        for places in shared_places(lineup.formation, roles):
            for index, place in enumerate(places):
                found[starters[place], roles[place]].append(index / (len(places) - 1))
    return {key: mean(values) for key, values in found.items()}


def best_places(values, size):
    """Give every place one player so that the sum of values is the largest. Values are {player: [value or None]}."""
    best = {0: (0, ())}
    for player, options in values.items():
        updated = dict(best)
        for taken, (total, chosen) in best.items():
            for place in range(size):
                if options[place] is None or taken & 1 << place:
                    continue
                offer = total + options[place], chosen + ((place, player),)
                key = taken | 1 << place
                if key not in updated or offer[0] > updated[key][0]:
                    updated[key] = offer
        best = updated
    return dict(max(best.items(), key=lambda item: (bin(item[0]).count('1'), item[1][0]))[1][1])
