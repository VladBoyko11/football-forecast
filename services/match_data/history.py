"""Season and match statistics of every Premier League player in the covered seasons.

Past seasons come from the Fantasy archive, the current one from Fantasy and match statistics.
"""
from dataclasses import dataclass
from typing import Optional

from services.match_data.matches import CURRENT_SEASON, PAST_SEASONS, league_matches, match_stats
from services.match_data.memory import remembered
from services.match_data.snapshots import archive_url, cached, player_url, saved
from services.match_data.squads import fantasy_players
from services.match_data.stored import season_facts

FANTASY_POSITIONS = {'1': 'GK', '2': 'DF', '3': 'MF', '4': 'FW'}


@dataclass(frozen=True)
class SeasonLine:
    """What a player did in the league in one season. Creation is expected goals plus expected assists."""
    position: str
    minutes: int
    points: int
    creation: Optional[float]


def history_rows(season, name):
    """Return rows of a table in the archive."""
    return saved(archive_url(season, name))


def season_line(raw):
    has_creation = raw.get('expected_goals') not in (None, '')
    return SeasonLine(
        position=FANTASY_POSITIONS.get(str(raw['element_type']), '—'),
        minutes=int(raw['minutes']),
        points=int(raw['bps']),
        creation=float(raw['expected_goals']) + float(raw['expected_assists']) if has_creation else None,
    )


@remembered
def season_lines(season):
    """Return {player id: SeasonLine}, without those who have no position. The id is the same in every season and source."""
    stored = season_facts(season).get('players')
    if stored:
        return {player: SeasonLine(*line) for player, line in stored.items()}
    rows = fantasy_players() if season == CURRENT_SEASON else history_rows(season, 'players_raw')
    lines = ((str(raw['code']), season_line(raw)) for raw in rows)
    return {player: line for player, line in lines if line.position != '—'}


def career_lines():
    return {season: season_lines(season) for season in PAST_SEASONS + (CURRENT_SEASON,)}


def match_appearances(season):
    """Return {(day, home team id, away team id): {team id: archive rows of players who played}}."""
    raw = history_rows(season, 'players_raw')
    return appearances_by_fixture(raw, history_rows(season, 'gws/merged_gw'))


def appearances_by_fixture(raw, match_rows):
    codes, teams = {row['id']: row['code'] for row in raw}, {row['team']: row['team_code'] for row in raw}
    fixtures, seen = {}, set()
    for row in match_rows:
        key = row['element'], row['fixture']
        if row['element'] in codes and key not in seen and int(row['minutes']):
            seen.add(key)
            sides = fixtures.setdefault(row['fixture'], {'True': [], 'False': []})
            sides[row['was_home']].append({**row, 'code': codes[row['element']]})
    found = {}
    for sides in fixtures.values():
        if sides['True'] and sides['False']:
            home, away = teams[sides['False'][0]['opponent_team']], teams[sides['True'][0]['opponent_team']]
            found[sides['True'][0]['kickoff_time'][:10], home, away] = {home: sides['True'], away: sides['False']}
    return found


def match_key(match):
    return match.kickoff.date().isoformat(), match.home_id, match.away_id


def archive_chances(season):
    """Return {match id: expected goals of both teams} as the sum over players in the archive."""
    played, found = match_appearances(season), {}
    for match in league_matches(season):
        sides = played.get(match_key(match)) if match.finished else None
        if sides:
            found[match.id] = tuple(sum(float(row['expected_goals']) for row in sides[team]) for team in (match.home_id, match.away_id))
    return found


def current_chances():
    """Return {match id: expected goals of both teams} from match statistics of this season."""
    found = {}
    for match in league_matches(CURRENT_SEASON):
        if match.finished:
            goals = tuple(match_stats(match.id).get(team, {}).get('expectedGoals') for team in (match.home_id, match.away_id))
            if None not in goals:
                found[match.id] = goals
    return found


@remembered
def league_chances():
    """Return {match id: expected goals of the home and the away team} of every covered season."""
    past = {match_id: goals for season in PAST_SEASONS for match_id, goals in archive_chances(season).items()}
    return {**past, **current_chances()}


@remembered
def fantasy_ids():
    return {str(raw['code']): raw['id'] for raw in fantasy_players()}


def played_rows(fantasy_id):
    """Return raw league matches of a Fantasy player this season where he played, None without data."""
    data = cached(player_url(fantasy_id))
    return None if data is None else [row for row in data['history'] if row['team_h_score'] is not None and row['minutes']]


def recent_matches(player_id):
    """Return finished league matches of the player this season, the oldest first."""
    fantasy_id = fantasy_ids().get(player_id)
    return sorted(played_rows(fantasy_id) or [], key=lambda row: row['kickoff_time']) if fantasy_id is not None else []
