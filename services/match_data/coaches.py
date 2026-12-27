"""Coaches: who leads a club now and every match of a coach the source knows, whatever club it was with.

Only season_managers and find_teams go online: the first for the database refresh, the second to look up a club id.
"""
from dataclasses import dataclass
from datetime import date, timedelta

from services.match_data import store
from services.match_data.clubs import CLUBS
from services.match_data.matches import CURRENT_SEASON, SEASONS, fetch_raw_matches, league_history, team_matches
from services.match_data.source import PREMIER_LEAGUE, fetch
from services.match_data.squads import sheets

SEARCHED_COMPETITIONS = ('8', '10', '1', '2', '5', '6', '1125', '335')
DATE_SLACK = timedelta(days=7)
FIRST_AUTUMN_MONTH = 7


@dataclass(frozen=True)
class Coach:
    id: str
    name: str
    joined: str
    born: str


@dataclass(frozen=True)
class CoachMatch:
    """One match of a coach. Formations and the rival coach are empty when the source does not name them.

    A match is dated when the sheet names no coach and only the dates of the job tell whose it was.
    """
    match: object
    team_id: str
    formation: str
    rival_formation: str
    rival_id: str
    rival_name: str
    is_dated: bool = False


def full_name(raw):
    return raw.get('knownName') or f"{raw.get('firstName', '')} {raw.get('lastName', '')}".strip()


def season_managers(season):
    """Return everyone who managed a Premier League club in the season."""
    found, cursor = [], ''
    while True:
        page = fetch(f'{PREMIER_LEAGUE}/v1/competitions/8/seasons/{season}/managers?_limit=100{cursor}')
        found += page['data']
        following = page['pagination'].get('_next')
        if not following:
            return found
        cursor = f'&_next={following}'


def coach_in_charge(managers, team_id):
    """Pick the coach in charge from the source list, None when the post is empty."""
    active = [raw for raw in managers if raw.get('activelyManaging') == team_id]
    if not active:
        return None
    raw = max(active, key=lambda one: one['dates'].get('joinedClub', ''))
    return Coach(raw['id'], f"{raw['name']['first']} {raw['name']['last']}", raw['dates'].get('joinedClub', ''),
                 raw['dates'].get('birth', ''))


def current_coach(club):
    """Return the coach in charge now, None when the post is empty."""
    found = store.rows('SELECT coach_id,name,joined,born FROM coaches WHERE team_id=?', (club.id,))
    return Coach(*found[0]) if found else None


def head_of(team):
    """Return (coach id, coach name) from a raw team sheet, empty strings when it names no head coach."""
    head = next((raw for raw in team.get('managers') or [] if raw.get('type') == 'Manager'), {})
    return head.get('id', ''), full_name(head) if head else ''


def match_sides(matches):
    """Return {side: (coach id, coach name, formation)} for each match, empty strings for what the source does not know."""
    known, found = sheets(tuple(match.id for match in matches)), []
    for match in matches:
        pair = {side: known.get((match.id, team)) for side, team in (('home', match.home_id), ('away', match.away_id))}
        found.append({side: (sheet['coach_id'] or '', sheet['coach'] or '', (sheet['formation'] or '').replace(' diamond', ', diamond'))
                      if sheet else ('', '', '') for side, sheet in pair.items()})
    return found


def season_of(day):
    """Return the season a day belongs to, a season starts in July."""
    return day.year if day.month >= FIRST_AUTUMN_MONTH else day.year - 1


def league_jobs(coach):
    """Return {team id: (name, days of his league matches)} before the present job, from team sheets, which always name a coach."""
    matches = [match for match in league_history() if match.finished]
    jobs = {}
    for match, sides in zip(matches, match_sides(matches)):
        day = match.kickoff.date()
        for side, team_id, name in (('home', match.home_id, match.home), ('away', match.away_id, match.away)):
            if sides[side][0] == coach.id and day.isoformat() < coach.joined:
                jobs.setdefault(team_id, (name, []))[1].append(day)
    return jobs


def is_his(coach_id, named_id, day, start, end):
    """Trust the team sheet. Where it names nobody, trust the dates of the job.

    Exact dates also keep two jobs at one club apart. A week of slack covers the days around an appointment.
    """
    if named_id and named_id != coach_id:
        return False
    slack = DATE_SLACK if named_id else timedelta(0)
    return start - slack <= day and (end is None or day <= end + slack)


def spell_seasons(start, end):
    """Return seasons a job touched, up to the current one."""
    return range(season_of(start), min(season_of(end or date.today()), CURRENT_SEASON) + 1)


def spell_matches(coach_id, team_id, start, end, has_exact_dates=False):
    """Return official matches of the club in these years where this very coach was in charge."""
    matches = [match for season in spell_seasons(start, end) for match in team_matches(team_id, season) if match.finished]
    found = []
    for match, sides in zip(matches, match_sides(matches)):
        own, rival = sides[match.side(team_id)], sides['away' if match.side(team_id) == 'home' else 'home']
        if is_his(coach_id, own[0], match.kickoff.date(), start, end) if has_exact_dates else own[0] == coach_id:
            found.append(CoachMatch(match, team_id, own[2], rival[2], rival[0], rival[1], not own[0]))
    return found


def find_teams(text):
    """Search clubs of the covered competitions by a part of any of their names. Return {team id: name}."""
    found = {club.id: club.name for club in CLUBS if text.lower() in f"{club.slug.replace('-', ' ')} {club.name}".lower()}
    for season in SEASONS:
        for competition in SEARCHED_COMPETITIONS:
            for raw in fetch_raw_matches(f'competition={competition}', season):
                for team in (raw['homeTeam'], raw['awayTeam']):
                    if text.lower() in f"{team['name']} {team.get('shortName') or ''}".lower():
                        found.setdefault(team['id'], team['name'])
    return found
