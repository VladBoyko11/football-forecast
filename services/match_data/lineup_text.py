"""Line-ups as English text."""
from services.match_data.analysis import LINEUP_WINDOW
from services.match_data.lines import formation_rows, split_rows


def names(players):
    return ', '.join(player.name for player in players)


def title(player, statuses=None):
    """Name a player, a doubtful one with his chance to play."""
    status = (statuses or {}).get(player.player_id)
    return f'{player.name} ({status.chance or 0}%)' if status and status.is_doubtful else player.name


def titles(players, statuses=None):
    return ', '.join(title(player, statuses) for player in players)


def by_lines(players, statuses=None):
    """Group a line-up by position, lines separated by a semicolon."""
    lines = ([player for player in players if player.position == position] for position in ('GK', 'DF', 'MF', 'FW', '—'))
    return '; '.join(titles(line, statuses) for line in lines if line)


def by_places(lineup, statuses):
    """Write the places of an expected line-up row by row and name the empty ones."""
    return '; '.join(', '.join(title(place.player, statuses) if place.player else f'unfilled position “{place.role}”' for place in row)
                     for row in split_rows(lineup.formation, lineup.places))


def expected_text(lineup, statuses):
    shown = by_places(lineup, statuses) if lineup.places else by_lines(lineup.starters, statuses)
    text = f'**{lineup.formation}** — {shown}.'
    if not lineup.is_complete:
        text += f'\n\nPlayers available among this season’s participants fill {len(lineup.starters)} of 11. Check the squad and club news for the remaining places.'
    if lineup.left_out:
        text += f'\n\nAvailable players who started at least half of the last {LINEUP_WINDOW} Premier League matches, but are missing here: {titles(lineup.left_out, statuses)}. Check club news for possible returns.'
    if lineup.missing:
        text += f'\n\nUnavailable players among recent starters: {names(lineup.missing)}.'
    return text


def by_rows(lineup, statuses=None):
    """Write a line-up row by row of its formation, from the right to the left, rows separated by a semicolon."""
    rows = formation_rows(lineup)
    return '; '.join(titles(row, statuses) for row in rows if row) if rows else by_lines(lineup.starters, statuses)
