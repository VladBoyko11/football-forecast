"""Read source snapshots for the local import. Offline mode never contacts a provider."""
import json
from dataclasses import replace
from collections import defaultdict

from services.match_data import matches as fixtures
from services.match_data.source import PREMIER_LEAGUE, cache_file, fetch, SourceError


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


def calendar(clubs, seasons, live):
    """League fixture status takes precedence over an older per-club schedule."""
    for season in seasons:
        league = schedule(f'competition={fixtures.LEAGUE}', season, live)
        grounds, games = defaultdict(set), {}
        for match in league:
            grounds[match.home_id].add(match.ground)
        for club in clubs:
            for match in schedule(f'team={club.id}', season, live):
                if not match.is_friendly:
                    games[match.id] = replace(match, is_neutral=fixtures.is_neutral(match, grounds))
        games.update((match.id, match) for match in league)
        yield from games.values()


def match_resources(match):
    prefix = f'{PREMIER_LEAGUE}/v3/matches/{match.id}'
    older = f'{PREMIER_LEAGUE}/v1/matches/{match.id}'
    return f'{prefix}/stats', f'{prefix}/lineups', f'{older}/events', f'{older}/officials'


def refresh_match(match):
    """Refresh everything stored about one finished match."""
    for url in match_resources(match):
        fetch(url, settled=fixtures.match_settled(match))
