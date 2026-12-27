"""Matches, tables and team statistics in one shape for every competition."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from services.match_data.clubs import club_name
from services.match_data.source import PREMIER_LEAGUE, fetch, fetch_many

LEAGUE = '8'
CURRENT_SEASON = 2026
PAST_SEASONS = (2021, 2022, 2023, 2024, 2025)
SEASONS = PAST_SEASONS + (CURRENT_SEASON,)
COMPETITIONS = {
    'Premier League': 'Premier League',
    'English Football League - Championship': 'Championship',
    'English Football League - League One': 'League One',
    'English Football League Trophy': 'EFL Trophy',
    'English FA Cup': 'FA Cup',
    'English League Cup': 'League Cup',
    'UEFA Champions League': 'Champions League',
    'UEFA Europa League': 'Europa League',
    'UEFA Europa League Qualifying': 'Europa League qualifying',
    'UEFA Conference League': 'Conference League',
    'English Community Shield': 'Community Shield',
    'UEFA Super Cup': 'UEFA Super Cup',
    'FIFA Intercontinental Cup': 'FIFA Club World Cup',
    'Spanish La Liga': 'La Liga',
    'Spanish Copa Del Rey': 'Copa del Rey',
}
UEFA_COMPETITIONS = frozenset(title for name, title in COMPETITIONS.items() if name.startswith('UEFA ') and not name.endswith('Qualifying'))
WARM_UP_MARKS = ('friendl', 'summer series')


@dataclass(frozen=True)
class Match:
    """One match. Goals include extra time but not a penalty shootout."""
    id: str
    kickoff: datetime
    season: int
    competition: str
    is_league: bool
    is_friendly: bool
    finished: bool
    home_id: str
    away_id: str
    home: str
    away: str
    home_goals: Optional[int]
    away_goals: Optional[int]
    penalties: Optional[str]
    ground: str = ''
    is_neutral: bool = False
    stage: str = ''

    def side(self, team_id):
        """Return where the source lists the team, even on a neutral ground."""
        return 'home' if self.home_id == team_id else 'away'

    def at_neutral(self, neutral):
        return replace(self, is_neutral=neutral)

    def venue(self, team_id):
        return 'neutral' if self.is_neutral else self.side(team_id)

    def opponent(self, team_id):
        return self.away if self.home_id == team_id else self.home

    def opponent_id(self, team_id):
        return self.away_id if self.home_id == team_id else self.home_id

    def goals(self, team_id):
        """Return goals scored and conceded by the team."""
        pair = (self.home_goals, self.away_goals)
        return pair if self.home_id == team_id else pair[::-1]

    def shootout(self, team_id):
        """Return the penalty shootout score with the team first, or None."""
        if self.penalties is None:
            return None
        pair = self.penalties.split(':')
        return ':'.join(pair if self.home_id == team_id else pair[::-1])

    def points(self, team_id):
        scored, conceded = self.goals(team_id)
        return 3 if scored > conceded else 1 if scored == conceded else 0


def season_name(season):
    return f'{season}/{(season + 1) % 100:02d}'


def parse_match(raw):
    home, away = raw['homeTeam'], raw['awayTeam']
    zone = ZoneInfo(raw.get('kickoffTimezoneString') or 'Europe/London')
    kickoff = datetime.strptime(raw['kickoff'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=zone)
    finished = raw['period'] == 'FullTime' and home.get('score') is not None and away.get('score') is not None
    penalties = None
    if raw.get('homePenaltyScore') is not None:
        penalties = f"{raw['homePenaltyScore']}:{raw['awayPenaltyScore']}"
    return Match(
        id=raw['matchId'],
        kickoff=kickoff.astimezone(timezone.utc),
        season=int(raw['season']),
        competition=COMPETITIONS.get(raw['competition'], raw['competition']),
        is_league=raw['competitionId'] == LEAGUE,
        is_friendly=any(mark in raw['competition'].lower() for mark in WARM_UP_MARKS),
        finished=finished,
        home_id=home['id'],
        away_id=away['id'],
        home=club_name(home['id'], home.get('shortName') or home['name']),
        away=club_name(away['id'], away.get('shortName') or away['name']),
        home_goals=home['score'] if finished else None,
        away_goals=away['score'] if finished else None,
        penalties=penalties,
        ground=raw.get('ground') or '',
        stage=raw.get('round') or '',
    )


def season_settled(season):
    """Return the moment after which a season no longer changes."""
    return datetime(season + 1, 7, 15, tzinfo=timezone.utc)


def match_settled(match):
    """Return the moment after which a match no longer changes: two days are left for corrections."""
    return match.kickoff + timedelta(days=2)


def fetch_raw_matches(query, season):
    found, cursor = [], ''
    while True:
        page = fetch(f'{PREMIER_LEAGUE}/v2/matches?{query}&season={season}&_limit=100{cursor}',
                     settled=season_settled(season))
        found += page['data']
        following = page['pagination'].get('_next')
        if not following:
            return found
        cursor = f'&_next={following}'


def fetch_matches(query, season):
    return sorted((parse_match(raw) for raw in fetch_raw_matches(query, season)), key=lambda match: match.kickoff)


def team_matches(team_id, season):
    """Return official matches of the team in every competition, friendlies excluded."""
    grounds = home_grounds(season)
    return [replace(match, is_neutral=is_neutral(match, grounds))
            for match in fetch_matches(f'team={team_id}', season) if not match.is_friendly]


def home_grounds(season):
    """Return {team id: grounds where the team hosts league matches}."""
    grounds = {}
    for match in league_matches(season):
        grounds.setdefault(match.home_id, set()).add(match.ground)
    return grounds


def is_neutral(match, grounds):
    """Tell a final or a semi-final from a home match by the ground of the listed host.

    UEFA finals and Wembley cup ties can have a nominal host outside the league.
    """
    if match.stage == 'Final' and match.competition in UEFA_COMPETITIONS:
        return True
    if match.stage in ('Final', 'Semi-Finals') and match.ground.startswith('Wembley Stadium'):
        return True
    return bool(match.ground) and match.home_id in grounds and match.ground not in grounds[match.home_id]


def league_matches(season):
    return fetch_matches(f'competition={LEAGUE}', season)


def upcoming(matches):
    """Return matches that have not kicked off yet, a postponed one without a new date is left out."""
    now = datetime.now(timezone.utc)
    return [match for match in matches if not match.finished and match.kickoff > now]


def standing(team_id, season):
    """Return the table row of the team with overall, home and away parts, None outside the league."""
    url = f'{PREMIER_LEAGUE}/v5/competitions/{LEAGUE}/seasons/{season}/standings?live=false'
    entries = fetch(url, settled=season_settled(season))['tables'][0]['entries']
    return next((row for row in entries if row['team']['id'] == team_id), None)


def league_history():
    """Return league matches of every covered season, the oldest first."""
    return sorted((match for season in SEASONS for match in league_matches(season)), key=lambda match: match.kickoff)


def season_stats(team_id, season):
    url = f'{PREMIER_LEAGUE}/v2/competitions/{LEAGUE}/seasons/{season}/teams/{team_id}/stats'
    return fetch(url, settled=season_settled(season))['stats']


def match_stats(match):
    """Return statistics of a finished match as {'home': {...}, 'away': {...}}."""
    rows = fetch(f'{PREMIER_LEAGUE}/v3/matches/{match.id}/stats', settled=match_settled(match))
    return {row['side'].lower(): row['stats'] for row in rows}


def all_match_stats(matches):
    return dict(zip((match.id for match in matches), fetch_many(match_stats, matches)))
