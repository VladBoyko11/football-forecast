"""Cards, corners and set-piece goals over two years: events.md."""
from datetime import datetime, timezone

from services.match_data.clubs import CLUBS
from services.match_data.markdown import MISSING, day, number, table
from services.match_data.matches import SEASONS, team_matches
from services.match_data.restarts import match_counts, window

ROWS = (
    ('Yellow cards', 'yellow_events'), ('Red cards', 'red'), ('Card points', 'card_points'), ('Corners taken', 'corners_taken'),
    ('Goals from corners', 'corner_goals'), ('Goals from free kicks', 'free_kick_goals'), ('Goals from penalties', 'penalty_goals'),
    ('All set-piece goals', 'set_pieces'),
)
SET_PIECES = ('corner_goals', 'free_kick_goals', 'penalty_goals')
RECENT = 10
VENUES = (('Home', 'home'), ('Away', 'away'))


def read(start, end):
    """Return {team id: matches of the current clubs}, each with the counts of the team and its opponent."""
    return {club.id: [counted(match, club.id) for season in SEASONS for match in team_matches(club.id, season)
                      if match.finished and start <= match.kickoff < end] for club in CLUBS}


def counted(match, team_id):
    sides = match_counts(match)
    return dict(match=match, own=counts(sides[team_id]), rival=counts(sides[match.opponent_id(team_id)]))


def counts(row):
    values = {key: row[key] for _, key in ROWS if key != 'set_pieces'}
    goals = [row[key] for key in SET_PIECES]
    return {**values, 'set_pieces': None if None in goals else sum(goals)}


def known(matches, key):
    return [(item['own'][key], item['rival'][key]) for item in matches if None not in (item['own'][key], item['rival'][key])]


def average(matches, key):
    pairs = known(matches, key)
    return sum(own for own, _ in pairs) / len(pairs) if pairs else None


def summary_table(teams, team_id):
    matches, rows = teams[team_id], []
    for title, key in ROWS:
        pairs = known(matches, key)
        if not pairs:
            rows.append((title, *[MISSING] * 6, f'0 of {len(matches)}'))
            continue
        own, rival = (sum(pair[side] for pair in pairs) for side in (0, 1))
        rates = {club.id: average(teams[club.id], key) for club in CLUBS}
        place = 1 + sum(rate is not None and rate > rates[team_id] for rate in rates.values())
        rows.append((title, own, rival, number(own / len(pairs)), number(rival / len(pairs)), number((own + rival) / len(pairs)),
                     place, f'{len(pairs)} of {len(matches)}'))
    return table(['Count', 'Team, total', 'Opponents, total', 'Team per match', 'Opponents per match', 'Both per match',
                  'Rank out of 20', 'Matches with data'], rows)


def venue_table(matches, team_id):
    rows = []
    for title, venue in VENUES:
        part = [item for item in matches if item['match'].venue(team_id) == venue]
        cells = []
        for key in ('card_points', 'corners_taken', 'set_pieces'):
            pairs = known(part, key)
            cells.append(' : '.join(number(sum(pair[side] for pair in pairs) / len(pairs)) for side in (0, 1)) if pairs else MISSING)
        rows.append((title, len(part), *cells))
    return table(['Venue', 'Matches', 'Card points', 'Corners taken', 'Set-piece goals'], rows)


def pair_text(item, key):
    return ' : '.join(MISSING if side[key] is None else str(side[key]) for side in (item['own'], item['rival']))


def matches_table(matches, team_id):
    rows = []
    for item in matches[-RECENT:][::-1]:
        match = item['match']
        rows.append((day(match.kickoff), match.competition, match.side(team_id), match.opponent(team_id),
                     f'{match.home_goals}:{match.away_goals}',
                     *(pair_text(item, key) for key in ('yellow_events', 'red', 'corners_taken', 'set_pieces'))))
    return table(['Date', 'Competition', 'Venue', 'Opponent', 'Score', 'Yellow cards', 'Red cards', 'Corners', 'Set-piece goals'], rows)


def render(club, moment=None):
    start, end = window(moment or datetime.now(timezone.utc))
    teams = read(start, end)
    matches = teams[club.id]
    return f'''Official matches from {day(start)} to {day(end)}. Card points follow BetKing rules: a yellow is one, a red is two. A row uses only matches where the source gives both teams, so rows can cover different matches. The source has almost no Championship data, so recently promoted clubs have fewer matches. How this affects bets — in [betting rules](docs/rules/betting.md).

## Two-year totals

Rank 1 means the most among the 20 current Premier League clubs.

{summary_table(teams, club.id)}

## Home and away counts

Per match, this team : opponents.

{venue_table(matches, club.id)}

## Recent match counts

Last {RECENT} matches. Score — home : away. Other columns list this team first.

{matches_table(matches, club.id)}
'''
