"""Read source snapshots for the local import. Offline mode never contacts a provider."""
import json
from dataclasses import replace
from datetime import datetime, timezone

from services.match_data import matches as fixtures
from services.match_data.source import FANTASY, PREMIER_LEAGUE, SourceError, cache_file, fetch


def cached(url, required=False):
    path = cache_file(url)
    if path.exists():
        return json.loads(path.read_bytes())
    if required:
        raise SourceError(f'Missing snapshot for {url}. Run the live migration.')
    return None


def schedule(query, season, live):
    if live:
        return fixtures.fetch_matches(query, season)
    result, cursor = [], ''
    while True:
        url = f'{PREMIER_LEAGUE}/v2/matches?{query}&season={season}&_limit=100{cursor}'
        page = cached(url, required=True)
        result.extend(fixtures.parse_match(item) for item in page['data'])
        token = page['pagination'].get('_next')
        if not token:
            return result
        cursor = f'&_next={token}'


def refresh_schedules(clubs):
    """Fetch the current schedules before a post-match import, including the league's authoritative results."""
    for query in (f'competition={fixtures.LEAGUE}', *(f'team={club.id}' for club in clubs)):
        fixtures.fetch_raw_matches(query, fixtures.CURRENT_SEASON, max_age=0)


def calendar(clubs, seasons, live, with_league=False):
    """Yield the league and club matches of the seasons. The league status takes precedence over an older club schedule.

    With the league every club of that season counts, also those relegated since: model checks need their cups.
    """
    for season in seasons:
        league = schedule(f'competition={fixtures.LEAGUE}', season, live)
        grounds, games = fixtures.home_grounds(league), {}
        teams = sorted({club.id for club in clubs} | (set(grounds) if with_league else set()), key=int)
        for team_id in teams:
            games.update((match.id, match) for match in club_schedule(team_id, season, live, grounds))
        games.update((match.id, match) for match in league)
        yield from games.values()


def club_schedule(team_id, season, live, grounds=None):
    """Return official matches of any club in the season, with neutral grounds marked."""
    return [replace(match, is_neutral=fixtures.is_neutral(match, grounds or {}))
            for match in schedule(f'team={team_id}', season, live) if not match.is_friendly]


def saved_schedule(team_id, season, grounds=None):
    """Return the saved schedule of any club, empty when it was never downloaded."""
    if cached(f'{PREMIER_LEAGUE}/v2/matches?team={team_id}&season={season}&_limit=100') is None:
        return []
    return club_schedule(team_id, season, False, grounds)


def schedule_moment(team_id, season):
    """Return when the schedule of the club was downloaded."""
    file = cache_file(f'{PREMIER_LEAGUE}/v2/matches?team={team_id}&season={season}&_limit=100')
    return datetime.fromtimestamp(file.stat().st_mtime, timezone.utc)


def resource(url, live, **age):
    """Return a source response: fresh in live mode, saved or None otherwise."""
    return fetch(url, **age) if live else cached(url)


def standings(season, live):
    """Return the raw league table."""
    data = resource(f'{PREMIER_LEAGUE}/v5/competitions/{fixtures.LEAGUE}/seasons/{season}/standings?live=false', live,
                    settled=fixtures.season_settled(season))
    return data['tables'][0]['entries'] if data else []


def season_totals(team_id, season, live):
    """Return season statistics of a league team, None without data."""
    data = resource(f'{PREMIER_LEAGUE}/v2/competitions/{fixtures.LEAGUE}/seasons/{season}/teams/{team_id}/stats', live,
                    settled=fixtures.season_settled(season))
    return data['stats'] if data else None


def saved_managers(season):
    """Return the saved list of managers of the season."""
    found, cursor = [], ''
    while True:
        page = cached(f'{PREMIER_LEAGUE}/v1/competitions/{fixtures.LEAGUE}/seasons/{season}/managers?_limit=100{cursor}', required=True)
        found += page['data']
        token = page['pagination'].get('_next')
        if not token:
            return found
        cursor = f'&_next={token}'


def recent_appearances(fantasy_id, live):
    """Return raw league matches of a Fantasy player this season where he played, None without data."""
    data = resource(f'{FANTASY}/element-summary/{fantasy_id}/', live)
    return None if data is None else [row for row in data['history'] if row['team_h_score'] is not None and row['minutes']]


def match_resources(match):
    prefix = f'{PREMIER_LEAGUE}/v3/matches/{match.id}'
    older = f'{PREMIER_LEAGUE}/v1/matches/{match.id}'
    return f'{prefix}/stats', f'{prefix}/lineups', f'{older}/events', f'{older}/officials'


def refresh_sheet(match):
    """Refresh only the line-ups of a finished match."""
    fetch(match_resources(match)[1], settled=fixtures.match_settled(match))


def refresh_match(match):
    """Refresh everything stored about one finished match."""
    for url in match_resources(match):
        fetch(url, settled=fixtures.match_settled(match))
