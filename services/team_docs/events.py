"""Cards, corners and set-piece goals over two years: events.md. The numbers come from the local database."""
from contextlib import closing
from datetime import datetime, timezone

from services.database import connect
from services.match_data.clubs import CLUBS
from services.match_data.markdown import MISSING, day, number, table
from services.match_data.restarts import window

ROWS = (
    ('Yellow cards', 'yellow_events'), ('Red cards', 'red'), ('Card points', 'card_points'), ('Corners taken', 'corners_taken'),
    ('Goals from corners', 'corner_goals'), ('Goals from free kicks', 'free_kick_goals'), ('Goals from penalties', 'penalty_goals'),
    ('All set-piece goals', 'set_pieces'),
)
SET_PIECES = ('corner_goals', 'free_kick_goals', 'penalty_goals')
RECENT = 10
VENUES = (('Home', 'home'), ('Away', 'away'))


def read(db, start, end):
    """Return {team id: matches}, each with the counts of the team and its opponent."""
    rows = db.execute('''SELECT r.*,m.kickoff,m.competition,m.is_league,m.is_neutral,m.home_id,m.home,m.away,m.home_goals,m.away_goals
        FROM restarts r JOIN matches m ON m.id=r.match_id
        WHERE m.finished AND m.kickoff>=? AND m.kickoff<? ORDER BY m.kickoff,m.id''', (start.isoformat(), end.isoformat())).fetchall()
    sides = {(row['match_id'], row['team_id']): counts(row) for row in rows}
    pairs, found = {}, {}
    for (match_id, team_id), values in sides.items():
        pairs.setdefault(match_id, {})[team_id] = values
    for row in rows:
        own, others = row['team_id'], pairs[row['match_id']]
        rival = next((values for team_id, values in others.items() if team_id != own), None)
        if rival:
            found.setdefault(own, []).append(dict(row=row, own=others[own], rival=rival))
    return found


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
    matches, rows = teams.get(team_id, []), []
    for title, key in ROWS:
        pairs = known(matches, key)
        if not pairs:
            rows.append((title, *[MISSING] * 6, f'0 of {len(matches)}'))
            continue
        own, rival = (sum(pair[side] for pair in pairs) for side in (0, 1))
        rates = {club.id: average(teams.get(club.id, []), key) for club in CLUBS}
        place = 1 + sum(rate is not None and rate > rates[team_id] for rate in rates.values())
        rows.append((title, own, rival, number(own / len(pairs)), number(rival / len(pairs)), number((own + rival) / len(pairs)),
                     place, f'{len(pairs)} of {len(matches)}'))
    return table(['Count', 'Team, total', 'Opponents, total', 'Team per match', 'Opponents per match', 'Both per match',
                  'Rank out of 20', 'Matches with data'], rows)


def venue_table(matches, team_id):
    rows = []
    for title, venue in VENUES:
        part = [item for item in matches if not item['row']['is_neutral'] and (item['row']['home_id'] == team_id) == (venue == 'home')]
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
        row, is_home = item['row'], item['row']['home_id'] == team_id
        rows.append((day(datetime.fromisoformat(row['kickoff'])), row['competition'], 'home' if is_home else 'away',
                     row['away'] if is_home else row['home'], f"{row['home_goals']}:{row['away_goals']}",
                     *(pair_text(item, key) for key in ('yellow_events', 'red', 'corners_taken', 'set_pieces'))))
    return table(['Date', 'Competition', 'Venue', 'Opponent', 'Score', 'Yellow cards', 'Red cards', 'Corners', 'Set-piece goals'], rows)


def render(club, db=None, moment=None):
    start, end = window(moment or datetime.now(timezone.utc))
    if db is None:
        with closing(connect()) as opened:
            teams = read(opened, start, end)
    else:
        teams = read(db, start, end)
    matches = teams.get(club.id, [])
    return f'''Official matches from {day(start)} to {day(end)}. Card points follow BetKing rules: a yellow is one, a red is two. A row uses only matches where the source gives both teams, so rows can cover different matches. The source has almost no Championship data, so recently promoted clubs have fewer matches. How this affects bets — in [betting rules](../../rules/betting.md).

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
