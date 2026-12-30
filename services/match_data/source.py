"""Cached read-only access to the Premier League and Fantasy Premier League APIs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv
import hashlib
import io
import json
import os
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / '.cache'
PREMIER_LEAGUE = 'https://sdp-prem-prod.premier-league-prod.pulselive.com/api'
FANTASY = 'https://fantasy.premierleague.com/api'
FANTASY_HISTORY = 'https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data'
USER_AGENT = 'football-forecast/0.1'
HOUR = 3600
WORKERS = 4
ATTEMPTS = 4
BUSY = 429
BUSY_PAUSE = 10
UNFINISHED = 'unfinished-refresh'


class SourceError(RuntimeError):
    """A source did not answer, so nothing may be computed from it."""


def cache_file(url):
    return CACHE / f'{hashlib.sha256(url.encode()).hexdigest()[:24]}.json'


def unfinished_refresh():
    """Return the teams whose refresh is running or broke off, None when there is nothing to repeat."""
    file = CACHE / UNFINISHED
    return file.read_text(encoding='utf-8').split() if file.is_file() else None


def mark_unfinished(teams):
    """Remember the teams whose refresh has not finished. Without teams drop the marker."""
    file = CACHE / UNFINISHED
    if teams:
        CACHE.mkdir(exist_ok=True)
        file.write_text(' '.join(teams), encoding='utf-8')
    else:
        file.unlink(missing_ok=True)


def is_fresh(file, max_age, settled):
    if not file.exists():
        return False
    saved = file.stat().st_mtime
    return time.time() - saved < max_age or (settled is not None and saved >= settled.timestamp())


def parse_csv(body):
    return list(csv.DictReader(io.StringIO(body.decode('utf-8'))))


def download(url, parse=json.loads):
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    for attempt in range(ATTEMPTS):
        pause = 1
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return parse(response.read())
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != BUSY:
                raise SourceError(f'{url} — HTTP {error.code}') from error
            failure = f'HTTP {error.code}'
            pause = BUSY_PAUSE if error.code == BUSY else pause
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as error:
            failure = str(error)
        if attempt < ATTEMPTS - 1:
            time.sleep(pause * 2 ** attempt)
    raise SourceError(f'{url} — {failure}')


def fetch(url, max_age=HOUR, settled=None, parse=json.loads):
    """Return parsed data, from the cache when it is younger than max_age seconds.

    A copy saved after the settled moment, when the source stops changing the data, never expires.
    """
    file = cache_file(url)
    if is_fresh(file, max_age, settled):
        return json.loads(file.read_text(encoding='utf-8'))
    data = download(url, parse)
    CACHE.mkdir(exist_ok=True)
    draft = file.with_suffix(f'.{os.getpid()}.{id(data)}.tmp')
    draft.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    draft.replace(file)
    return data


def fetch_many(function, items):
    """Run a fetching function over items with a small, polite number of parallel requests."""
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(function, items))
