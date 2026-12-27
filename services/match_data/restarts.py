"""Per-side records from Premier League match stats, events and English commentary.

Use python3 -m services.match_data.restarts [--team slug] [--as-of YYYY-MM-DD].
The CLI never accesses the network. Live population uses the regular source cache.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from services.match_data.clubs import CLUBS, find_club
from services.match_data.matches import match_settled
from services.match_data.source import PREMIER_LEAGUE, ROOT, SourceError, cache_file, fetch, fetch_many

COLUMNS = ('yellow', 'red', 'card_points', 'corners', 'corners_taken', 'corner_goals', 'free_kick_goals',
           'penalty_goals', 'direct_fk_goals', 'yellow_events', 'unclassified_goals')
SCHEMA = f"""CREATE TABLE IF NOT EXISTS restarts (
    match_id TEXT NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    team_id TEXT NOT NULL REFERENCES teams(id),
    {', '.join(f'{column} INTEGER CHECK ({column} >= 0)' for column in COLUMNS)},
    commentary_checked INTEGER NOT NULL,
    PRIMARY KEY (match_id, team_id)
)"""
VIEW = """CREATE VIEW IF NOT EXISTS restart_sides AS
    SELECT r.*, m.kickoff, m.competition, m.is_league,
           CASE WHEN m.is_neutral THEN 'neutral'
                WHEN m.home_id = r.team_id THEN 'home' ELSE 'away' END AS venue,
           opp.team_id AS opponent_id,
           r.corners + opp.corners AS match_corners,
           r.corners_taken + opp.corners_taken AS match_corners_taken,
           opp.corners AS corners_against,
           opp.corner_goals AS corners_conceded_goals,
           opp.free_kick_goals AS free_kicks_conceded_goals,
           opp.penalty_goals AS penalties_conceded_goals,
           r.corner_goals + r.free_kick_goals + r.penalty_goals AS set_piece_goals,
           opp.corner_goals + opp.free_kick_goals + opp.penalty_goals AS set_piece_conceded
      FROM restarts r JOIN matches m ON m.id = r.match_id
      JOIN restarts opp ON r.match_id = opp.match_id AND opp.team_id <> r.team_id
     WHERE m.finished = 1"""
FIELDS = ['match_id', 'team_id', *COLUMNS, 'commentary_checked']
UPSERT = f"""INSERT INTO restarts ({', '.join(FIELDS)}) VALUES ({', '.join('?' for _ in FIELDS)})
    ON CONFLICT(match_id, team_id) DO UPDATE SET {', '.join(f'{k}=excluded.{k}' for k in FIELDS[2:])}"""


def window(as_of=None):
    """Two calendar years ending just before the UTC cut-off."""
    end = as_of or datetime.now(timezone.utc)
    end = end.astimezone(timezone.utc) if end.tzinfo else end.replace(tzinfo=timezone.utc)
    try:
        start = end.replace(year=end.year - 2)
    except ValueError:
        start = end.replace(year=end.year - 2, day=28)
    return start, end


def feed(match, path, live):
    url = f'{PREMIER_LEAGUE}/{path}'
    if live:
        return fetch(url, settled=match_settled(match))
    file = cache_file(url)
    return json.loads(file.read_bytes()) if file.exists() else None


def commentary(match, live):
    """Return every page, or nothing: a partial download must not look like zero goals."""
    rows, cursors, cursor = [], set(), ''
    while cursor not in cursors:
        cursors.add(cursor)
        result = feed(match, f'v1/matches/{match.id}/commentary?_limit=100{cursor}', live)
        if result is None:
            return []
        rows.extend(result['data'])
        next_page = result['pagination'].get('_next')
        if not next_page:
            return rows
        cursor = f'&_next={next_page}'
    raise SourceError(f'Repeated commentary cursor for match {match.id}')


def after_free_kick(rows, goal):
    """Require an explicit restart label and the same side's preceding free kick.

    Ignore only intervening administrative events and translations of the paired foul.
    A rebound after a saved penalty is not a free kick.
    """
    for row in reversed(rows):
        if row.get('type') == 'goal' and row.get('timestamp') == goal.get('timestamp'):
            continue
        if row.get('type') in ('attempt saved', 'attempt blocked', 'post') and row.get('team1') == goal.get('team1'):
            continue
        if row.get('type') in ('free kick lost', 'yellow card', 'red card', 'substitution',
                           'delay over', 'delay', 'added time'):
            continue
        if row.get('type') != 'free kick won' or row.get('team1') != goal.get('team1'):
            return False
        if not goal.get('timestamp') or not row.get('timestamp'):
            return False
        delay = datetime.fromisoformat(goal['timestamp']) - datetime.fromisoformat(row['timestamp'])
        return 0 <= delay.total_seconds() <= 180
    return False


def goal_counts(match, rows):
    """Reconcile both teams with the final score, excluding shootouts and cancelled goals."""
    counts = {match.home_id: Counter(), match.away_id: Counter()}
    for index, row in enumerate(rows):
        text = (row.get('comment') or '').lower()
        event = row.get('type')
        if event == 'own goal' and text.startswith('own goal'):
            team_id, kind = row.get('team2'), 'own'
        elif event in ('goal', 'penalty goal') and text.startswith('goal!'):
            team_id = row.get('team1')
            if event == 'penalty goal' or 'converts the penalty' in text:
                kind = 'penalty'
            elif 'following a corner' in text or 'directly from a corner' in text:
                kind = 'corner'
            elif 'from a free kick' in text:
                kind = 'direct'
            elif 'following a free kick' in text:
                kind = 'indirect'
            elif 'following a set piece' in text:
                kind = 'indirect' if after_free_kick(rows[:index], row) else 'unknown'
            else:
                kind = 'other'
        else:
            continue
        if team_id not in counts:
            return {}
        counts[team_id][kind] += 1
    if (sum(counts[match.home_id].values()), sum(counts[match.away_id].values())) != (
            match.home_goals, match.away_goals):
        return {}
    return counts


def with_zeros(by_id, team_ids):
    """Restore zeros. The source drops a corner count that is zero, but never for both teams of a covered match."""
    for key in ('wonCorners', 'cornerTaken'):
        if any(key in by_id.get(team_id, {}) for team_id in team_ids):
            for team_id in team_ids:
                if by_id.get(team_id):
                    by_id[team_id].setdefault(key, 0)


def count(stats, key):
    value = stats.get(key)
    return int(value) if isinstance(value, (float, int)) and value >= 0 and int(value) == value else None


def side_record(match, team_id, goals, stats, events, classified):
    """Keep official card totals separate from individual yellow events.

    Card points follow the BetKing rule: a yellow is one, a red is two, a second yellow makes three in total.
    """
    yellow, red = count(stats, 'totalYelCard'), count(stats, 'totalRedCard')
    yellow_events = points = None
    if events and 'cards' in events and any(events.get(k) for k in ('goals', 'subs', 'cards')):
        cards = Counter(e['type'] for e in events['cards'])
        yellow_events = cards['Yellow']
        points = yellow_events + 2 * (cards['StraightRed'] + cards['SecondYellow'])
        if red is None:
            red = cards['StraightRed'] + cards['SecondYellow']
        if yellow is None:
            yellow = max(0, yellow_events - cards['SecondYellow'])

    corner = free = unknown = None
    penalty = count(stats, 'attPenGoal')
    direct = count(stats, 'attFreekickGoal')
    if goals == 0 and (classified is not None or stats or yellow_events is not None):
        corner = free = unknown = direct = penalty = 0
    elif classified is not None:
        corner = classified['corner']
        unknown = classified['unknown']
        if penalty is None:
            penalty = classified['penalty']
        if direct is None:
            direct = classified['direct']
        if not unknown and direct == classified['direct']:
            free = direct + classified['indirect']
        if penalty != classified['penalty']:
            corner = free = None
    if penalty is None and goals and events and len(events.get('goals', [])) == goals:
        penalty = sum(goal.get('goalType') == 'Penalty' for goal in events['goals'])
    return (match.id, team_id, yellow, red, points, count(stats, 'wonCorners'), count(stats, 'cornerTaken'),
            corner, free, penalty, direct, yellow_events, unknown, int(classified is not None))


def extract(match, live=False):
    """Read one match. Corner awards come from the commentary when the statistics have none."""
    stats = feed(match, f'v3/matches/{match.id}/stats', live) or []
    by_id = {row['teamId']: dict(row['stats']) for row in stats}
    events = feed(match, f'v1/matches/{match.id}/events', live) or {}
    rows = commentary(match, live) if match.home_goals or match.away_goals or not stats else []
    classified = goal_counts(match, rows) if rows or stats else {}
    if rows and rows[-1].get('type') == 'end 14' and any(row.get('type') == 'start' for row in rows):
        awards = {(row.get('timestamp'), row.get('team2')) for row in rows if row.get('type') == 'corner'}
        if all(ts and team in (match.home_id, match.away_id) for ts, team in awards):
            for team in (match.home_id, match.away_id):
                by_id.setdefault(team, {}).setdefault('wonCorners', sum(t == team for _, t in awards))
    with_zeros(by_id, (match.home_id, match.away_id))
    return [side_record(match, team_id, goals, by_id.get(team_id, {}), events.get(side),
                        classified.get(team_id))
            for side, team_id, goals in (('homeTeam', match.home_id, match.home_goals),
                                         ('awayTeam', match.away_id, match.away_goals))]


def populate(db, matches, live=False):
    """Upsert all cached data. Only backfill missing/expired sources within two years."""
    db.execute(SCHEMA)
    db.execute('CREATE INDEX IF NOT EXISTS restarts_team ON restarts(team_id,match_id)')
    db.execute(VIEW)
    start, end = window()
    clubs = {club.id for club in CLUBS}
    unique = {m.id: m for m in matches if m.finished and not m.is_friendly and m.kickoff < end
              and (m.home_id in clubs or m.away_id in clubs)}

    def collect(match):
        return extract(match, live and start <= match.kickoff)

    for pair in fetch_many(collect, unique.values()) if live else map(collect, unique.values()):
        db.executemany(UPSERT, pair)


METRICS = {
    'Yellow cards': 'yellow_events', 'Red cards': 'red', 'Card points': 'card_points', 'Corners won': 'corners',
    'Corners taken': 'corners_taken', 'Both teams, corners won': 'match_corners',
    'Corner goals for': 'corner_goals', 'Corner goals against': 'corners_conceded_goals',
    'Free-kick goals for': 'free_kick_goals', 'Free-kick goals against': 'free_kicks_conceded_goals',
    'Penalty goals for': 'penalty_goals', 'Penalty goals against': 'penalties_conceded_goals',
    'Set-piece goals for': 'set_piece_goals', 'Set-piece goals against': 'set_piece_conceded',
}


def summary(db, team_id, as_of=None):
    start, end = window(as_of)
    columns = ', '.join(f'SUM({k}), COUNT({k})' for k in METRICS.values())
    row = db.execute(f"""SELECT COUNT(*), {columns} FROM restart_sides
                     WHERE team_id=? AND kickoff >= ? AND kickoff < ?""",
                     (team_id, start.isoformat(), end.isoformat())).fetchone()
    return row[0], dict(zip(METRICS, zip(row[1::2], row[2::2])))


def markdown(db, team_id, as_of=None):
    total, metrics = summary(db, team_id, as_of)
    lines = [f'Last two years, {total} official matches. Missing values are excluded.',
             '', '| Metric | Total | Matches with data | Per match |', '|---|---:|---:|---:|']
    for label, (value, n) in metrics.items():
        average = f'{value / n:.2f}' if n else '—'
        lines.append(f'| {label} | {value if n else "—"} | {n}/{total} | {average} |')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--team', help='Team slug, default all Premier League clubs')
    parser.add_argument('--as-of', type=datetime.fromisoformat, help='Exclusive cut-off in UTC')
    parser.add_argument('--database', type=Path, default=ROOT / 'data' / 'football.db')
    args = parser.parse_args()
    clubs = [find_club(args.team)] if args.team else CLUBS
    db = sqlite3.connect(args.database.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        for club in clubs:
            print(f'## {club.name}\n\n{markdown(db, club.id, args.as_of)}\n')
    finally:
        db.close()


if __name__ == '__main__':
    main()
