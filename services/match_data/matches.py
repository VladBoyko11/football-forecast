"""Matches, tables and team statistics in one shape for every competition, read from saved responses.

Only fetch_raw_matches goes online, for the refresh and the search of a club.
"""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from services.match_data.clubs import CLUBS, club_name
from services.match_data.memory import remembered
from services.match_data.snapshots import (
    LEAGUE, all_pages, cached, match_resources, saved, schedule_url, standings_url, totals_url)
from services.match_data.source import HOUR, fetch
from services.match_data.stored import part, season_facts

CURRENT_SEASON = 2026
PAST_SEASONS = (2024, 2025)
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
STANDING_PARTS = ('overall', 'home', 'away')
STANDING_FIELDS = {'position': 'position', 'played': 'played', 'won': 'won', 'drawn': 'drawn', 'lost': 'lost',
                   'goals_for': 'goalsFor', 'goals_against': 'goalsAgainst', 'points': 'points'}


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
    half_time: Optional[tuple] = None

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
    half_time = home.get('halfTimeScore'), away.get('halfTimeScore')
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
        half_time=half_time if finished and None not in half_time else None,
    )


def season_settled(season):
    """Return the moment after which a season no longer changes."""
    return datetime(season + 1, 7, 15, tzinfo=timezone.utc)


def match_settled(match):
    """Return the moment after which a match no longer changes: two days are left for corrections."""
    return match.kickoff + timedelta(days=2)


def fetch_raw_matches(query, season, *, max_age=HOUR):
    """Download a schedule of a team or a competition."""
    return all_pages(schedule_url(query, season), lambda url: fetch(url, max_age=max_age, settled=season_settled(season)))


def schedule(query, season):
    """Return a saved schedule in the order of kickoffs."""
    return in_order(parse_match(raw) for raw in all_pages(schedule_url(query, season), saved))


def in_order(matches):
    return sorted(matches, key=lambda match: (match.kickoff, match.id))


def is_downloaded(team_id, season):
    """Tell whether to read the schedule of a team. A current club must have one, others only when a coach worked there."""
    is_covered = season in SEASONS and any(club.id == team_id for club in CLUBS)
    return is_covered or cached(schedule_url(f'team={team_id}', season)) is not None


@remembered
def team_matches(team_id, season):
    """Return official matches of the team in every competition, friendlies excluded.

    The league schedule wins for its own matches: the saved schedule of a club can be older.
    """
    if not is_downloaded(team_id, season):
        return []
    league = league_matches(season)
    grounds = home_grounds(league)
    found = {match.id: match.at_neutral(is_neutral(match, grounds)) for match in schedule(f'team={team_id}', season) if not match.is_friendly}
    found.update((match.id, match) for match in league if team_id in (match.home_id, match.away_id))
    return in_order(found.values())


def home_grounds(matches):
    """Return {team id: grounds where the team hosts league matches}."""
    grounds = {}
    for match in matches:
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


@remembered
def league_matches(season):
    """Return the Premier League season. Seasons before the covered ones are known only from the careers of coaches."""
    return schedule(f'competition={LEAGUE}', season) if season in SEASONS else []


def upcoming(matches):
    """Return matches that have not kicked off yet, a postponed one without a new date is left out."""
    now = datetime.now(timezone.utc)
    return [match for match in matches if not match.finished and match.kickoff > now]


def table_rows(response):
    """Return {team id: {'overall', 'home', 'away'} rows} from a response with the league table."""
    return {entry['team']['id']: {place: {name: entry[place][key] for name, key in STANDING_FIELDS.items()} for place in STANDING_PARTS}
            for entry in response['tables'][0]['entries']}


@remembered
def standings(season):
    """Return {team id: {'overall', 'home', 'away'} rows} of the league table."""
    return season_facts(season).get('table') or table_rows(saved(standings_url(season)))


def standing(team_id, season):
    """Return the rows of the team in the league table, None outside the league."""
    return standings(season).get(team_id)


def league_history():
    """Return league matches of every covered season, the oldest first."""
    return in_order(match for season in SEASONS for match in league_matches(season))


def season_stats(team_id, season):
    """Return season totals of the team, empty when the source has none."""
    stored = (season_facts(season).get('totals') or {}).get(team_id)
    if stored:
        return stored
    found = cached(totals_url(team_id, season))
    return found['stats'] if found else {}


@remembered
def match_stats(match_id):
    """Return {team id: statistics} of a match. A team without data is left out. A stored match has only the statistics in stored.STATS."""
    stored = part(match_id, 'stats')
    return stored if stored is not None else {str(row['teamId']): row['stats'] for row in cached(match_resources(match_id)[0]) or []}


def all_match_stats(matches):
    """Return {match id: {'home': statistics, 'away': statistics}}. A side without data is left out, never zero."""
    found = {}
    for match in matches:
        known = match_stats(match.id)
        found[match.id] = {side: known[team] for side, team in (('home', match.home_id), ('away', match.away_id)) if team in known}
    return found


def referee_in(officials):
    """Return the referee named in a response about match officials, None before the appointment."""
    return next((row['official']['name'] for row in (officials or {}).get('matchOfficials', []) if row['type'] == 'Referee'), None)


@remembered
def referee(match_id):
    return part(match_id, 'referee') or referee_in(cached(match_resources(match_id)[3]))
