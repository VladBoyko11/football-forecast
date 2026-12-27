"""Lines of a team over a set of matches: who starts together and how it goes."""
from dataclasses import dataclass, field

DEFENCE, HOLDING, ATTACK = 'defence', 'holding', 'attack'


@dataclass
class LineUse:
    """The same players starting in the same line. Swapped sides do not make a new line."""
    names: str
    matches: list = field(default_factory=list)


def split_rows(formation, places):
    """Split places by the formation, goalkeeper first. Empty when they do not fit it."""
    sizes = [1] + [int(size) for size in formation.split('-') if size.isdigit()]
    if sum(sizes) != len(places) or len(sizes) < 4:
        return []
    rows, start = [], 0
    for size in sizes:
        rows.append(places[start:start + size])
        start += size
    return rows


def formation_rows(lineup):
    """Split starters by the formation, goalkeeper first. Empty when they do not fit it."""
    return split_rows(lineup.formation, lineup.starters)


def line_players(lineup, line):
    """Return players of the defence, of the row in front of it, or of everyone further up."""
    rows = formation_rows(lineup)
    if not rows:
        return []
    return {DEFENCE: rows[1], HOLDING: rows[2], ATTACK: [player for row in rows[3:] for player in row]}[line]


def centre_backs(lineup):
    """Return central defenders: the middle two of four, all of three, the middle three of five."""
    defence = line_players(lineup, DEFENCE)
    return defence[1:-1] if len(defence) > 3 else defence


def line_uses(matches, lineups, pick):
    """Group matches by the players a function picks, the most used group first.

    The names come from the latest match, so the order of players shows their present places.
    """
    found = {}
    for match, lineup in zip(matches, lineups):
        players = pick(lineup)
        if players:
            use = found.setdefault(frozenset(player.player_id for player in players), LineUse(''))
            use.names = ' – '.join(player.name for player in players)
            use.matches.append(match)
    return sorted(found.values(), key=lambda use: (-len(use.matches), -use.matches[-1].kickoff.timestamp()))
