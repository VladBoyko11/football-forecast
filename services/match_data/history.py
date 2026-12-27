"""Season and match statistics of every Premier League player since 2021/22.

Readers use the local database. history_rows and match_appearances read the archive, for the refresh and model checks.
"""
from dataclasses import dataclass
from typing import Optional

from services.match_data import store
from services.match_data.matches import CURRENT_SEASON, PAST_SEASONS, season_settled
from services.match_data.source import FANTASY_HISTORY, fetch, parse_csv
from services.match_data.squads import fantasy_players

CHANCE_SEASONS = tuple(season for season in PAST_SEASONS if season >= 2022)
FANTASY_POSITIONS = {'1': 'GK', '2': 'DF', '3': 'MF', '4': 'FW'}


@dataclass(frozen=True)
class SeasonLine:
    """What a player did in the league in one season. Creation is expected goals plus expected assists."""
    position: str
    minutes: int
    points: int
    creation: Optional[float]


def season_folder(season):
    return f'{season}-{(season + 1) % 100:02d}'


def history_rows(season, name):
    return fetch(f'{FANTASY_HISTORY}/{season_folder(season)}/{name}.csv', settled=season_settled(season), parse=parse_csv)


def season_line(raw):
    has_creation = raw.get('expected_goals') not in (None, '')
    return SeasonLine(
        position=FANTASY_POSITIONS.get(str(raw['element_type']), '—'),
        minutes=int(raw['minutes']),
        points=int(raw['bps']),
        creation=float(raw['expected_goals']) + float(raw['expected_assists']) if has_creation else None,
    )


@store.remembered
def season_lines(season):
    """Return {player id: SeasonLine}. The id is the same in every season and source."""
    if season != CURRENT_SEASON:
        return {row['player_id']: SeasonLine(row['position'], row['minutes'], row['bps'], row['creation'])
                for row in store.rows('SELECT * FROM player_seasons WHERE season=? ORDER BY rowid', (season,))}
    lines = {str(raw['code']): season_line(raw) for raw in fantasy_players()}
    return {player: line for player, line in lines.items() if line.position != '—'}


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


def league_chances():
    """Return {match id: expected goals of the home and the away team} since 2022/23."""
    return {row['match_id']: (row['home'], row['away']) for row in store.rows('SELECT * FROM match_xg')}


def recent_matches(player_id):
    """Return finished league matches of the player this season, the oldest first."""
    return store.rows('SELECT minutes,bps FROM player_matches WHERE player_id=? ORDER BY kickoff', (player_id,))
