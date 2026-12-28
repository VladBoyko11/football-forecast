"""Read-only access to the local database. Every reader of matches, players and team texts goes through here."""
from functools import lru_cache, wraps
from pathlib import Path
import json
import sqlite3
import threading

from services.match_data.source import ROOT, SourceError

DEFAULT_DB = ROOT / 'data' / 'football.db'
VERSION = 3
CHUNK = 500
_state = {'path': DEFAULT_DB}
_threads = threading.local()
_memories = []


def use(path):
    """Read from another database file and return the previous one."""
    previous, _state['path'] = _state['path'], Path(path)
    known = getattr(_threads, 'known', None)
    if known:
        known[1].close()
    _threads.known = None
    forget()
    return previous


def connection():
    """Return this thread's connection. The file is never created by a reader."""
    path = _state['path']
    known = getattr(_threads, 'known', None)
    if known is None or known[0] != path:
        if not path.is_file():
            raise SourceError('the local database is missing, run python3 -m services.database --live')
        db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=30)
        db.row_factory = sqlite3.Row
        if db.execute('PRAGMA user_version').fetchone()[0] != VERSION:
            db.close()
            raise SourceError('the local database has another version, run python3 -m services.database')
        _threads.known = known = path, db
    return known[1]


def rows(query, values=()):
    return connection().execute(query, values).fetchall()


def rows_for(query, keys, values=()):
    """Run a query with an IN ({keys}) placeholder over any number of keys."""
    keys, found = list(keys), []
    for start in range(0, len(keys), CHUNK):
        part = keys[start:start + CHUNK]
        found += rows(query.format(keys=','.join('?' * len(part))), (*values, *part))
    return found


def remembered(function):
    """Keep results of a heavy reader until the data changes."""
    memory = lru_cache(maxsize=None)(function)
    _memories.append(memory)

    @wraps(function)
    def reader(*arguments):
        return memory(*arguments)
    return reader


def forget():
    """Drop remembered results after a refresh."""
    for memory in _memories:
        memory.cache_clear()


def refreshed(team_id):
    """Return when the data of the team was downloaded, None when it was not."""
    found = rows('SELECT observed_at FROM sync_state WHERE resource=?', (f'team/{team_id}',))
    return found[0]['observed_at'] if found else None


def saved_news(team_id, since, until, reviewed):
    """Return every archived candidate in the window in the same format as the review."""
    found = rows("""SELECT day AS date,title,source,url,outlets,about,impact,why FROM news
                    WHERE team_id=? AND day BETWEEN ? AND ? ORDER BY day DESC,id""",
                 (team_id, since.isoformat(), until.isoformat()))
    # Event names live in review JSON. Use the latest name known at the review date.
    reviews = rows("SELECT content FROM team_texts WHERE team_id=? AND kind='morale' AND updated<=? ORDER BY updated",
                   (team_id, reviewed.isoformat()))
    events = {(item['date'], item['url']): item['event'] for review in reviews
              for item in json.loads(review['content']).get('news', []) if 'event' in item}
    stories = []
    for row in found:
        item = dict(row, about=json.loads(row['about']))
        event = events.get((row['date'], row['url']))
        if event:
            item['event'] = event
        stories.append(item)
    return stories


def team_text(team_id, kind):
    """Return the latest profile, or the latest coach or morale description as an object. None when there is none."""
    found = rows('SELECT content FROM team_texts WHERE team_id=? AND kind=? ORDER BY updated DESC LIMIT 1', (team_id, kind))
    if not found:
        return None
    return found[0]['content'] if kind == 'profile' else json.loads(found[0]['content'])
