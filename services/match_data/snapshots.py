"""Addresses of every source response the project uses and their saved copies in .cache. Nothing here goes online."""
from datetime import datetime, timezone
import json

from services.match_data.source import FANTASY, FANTASY_HISTORY, PREMIER_LEAGUE, SourceError, cache_file

LEAGUE = '8'
NO_DATA = 'no saved response for {url}. Download the data first: python3 -m services.teams --refresh <team>'


def cached(url, required=False):
    """Return a saved response. Without one return None, or name the command that downloads it."""
    file = cache_file(url)
    if file.exists():
        return json.loads(file.read_bytes())
    if required:
        raise SourceError(NO_DATA.format(url=url))
    return None


def saved(url):
    """Return a response that a complete download always leaves."""
    return cached(url, required=True)


def final(url, moment):
    """Return a response saved after the moment when the source stops changing it, otherwise None."""
    file = cache_file(url)
    return cached(url) if file.exists() and file.stat().st_mtime >= moment.timestamp() else None


def all_pages(url, read):
    """Read every page of a list with the given function."""
    found, cursor = [], ''
    while True:
        page = read(url + cursor)
        found += page['data']
        following = page['pagination'].get('_next')
        if not following:
            return found
        cursor = f'&_next={following}'


def schedule_url(query, season):
    return f'{PREMIER_LEAGUE}/v2/matches?{query}&season={season}&_limit=100'


def standings_url(season):
    return f'{PREMIER_LEAGUE}/v5/competitions/{LEAGUE}/seasons/{season}/standings?live=false'


def totals_url(team_id, season):
    return f'{PREMIER_LEAGUE}/v2/competitions/{LEAGUE}/seasons/{season}/teams/{team_id}/stats'


def managers_url(season):
    return f'{PREMIER_LEAGUE}/v1/competitions/{LEAGUE}/seasons/{season}/managers?_limit=100'


def fantasy_url():
    return f'{FANTASY}/bootstrap-static/'


def player_url(fantasy_id):
    return f'{FANTASY}/element-summary/{fantasy_id}/'


def archive_url(season, name):
    """Return the address of a table in the Fantasy archive, whose folders look like 2025-26."""
    return f'{FANTASY_HISTORY}/{season}-{(season + 1) % 100:02d}/{name}.csv'


def match_resources(match_id):
    """Return addresses of match statistics, line-ups, events and officials."""
    newer, older = f'{PREMIER_LEAGUE}/v3/matches/{match_id}', f'{PREMIER_LEAGUE}/v1/matches/{match_id}'
    return f'{newer}/stats', f'{newer}/lineups', f'{older}/events', f'{older}/officials'


def schedule_moment(team_id, season):
    """Return when the schedule of the club was downloaded, None when it was not."""
    file = cache_file(schedule_url(f'team={team_id}', season))
    return datetime.fromtimestamp(file.stat().st_mtime, timezone.utc) if file.exists() else None
