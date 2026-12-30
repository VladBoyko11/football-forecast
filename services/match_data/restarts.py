"""Cards, corners and set-piece goals of each side from Premier League match statistics, events and English commentary."""
from collections import Counter
from datetime import datetime, timezone

from services.match_data.clubs import CLUBS
from services.match_data.matches import match_settled
from services.match_data.memory import remembered
from services.match_data.snapshots import cached
from services.match_data.source import PREMIER_LEAGUE, SourceError, fetch

COLUMNS = ('yellow', 'red', 'card_points', 'corners', 'corners_taken', 'corner_goals', 'free_kick_goals',
           'penalty_goals', 'direct_fk_goals', 'yellow_events', 'unclassified_goals')
FIELDS = ['match_id', 'team_id', *COLUMNS, 'commentary_checked']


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
    return fetch(url, settled=match_settled(match)) if live else cached(url)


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


@remembered
def match_counts(match):
    """Return {team id: {column: count}} of a finished match, None for an unknown count.

    A match of two clubs outside the current league gives nothing: its commentary was never downloaded.
    """
    covered = {club.id for club in CLUBS}
    if not match.finished or not {match.home_id, match.away_id} & covered:
        return {}
    records = (dict(zip(FIELDS, row)) for row in extract(match))
    return {record['team_id']: {column: record[column] for column in COLUMNS} for record in records}
