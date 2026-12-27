"""Every story ever saved about a team: python3 -m services.database.news <team> [--search words] [--since YYYY-MM-DD]."""
from argparse import ArgumentParser
from contextlib import closing
from datetime import datetime, timezone
import json
import re
import sqlite3

from services.database import DEFAULT_DB, connect
from services.match_data.clubs import find_club

SHOWN = 40


def save_news(db, team_id, stories, moment=None):
    """Add new stories and refresh known ones. A story that left the top ten stays with is_current=0."""
    saved = (moment or datetime.now(timezone.utc)).isoformat(timespec='seconds')
    db.execute('UPDATE news SET is_current=0 WHERE team_id=? AND is_current=1', (team_id,))
    db.executemany('''INSERT INTO news(team_id,day,url,title,why,source,outlets,impact,about,first_saved,last_saved)
                      VALUES(?,?,?,?,?,?,?,?,?,?,?)
                      ON CONFLICT(team_id,url,day) DO UPDATE SET title=excluded.title,why=excluded.why,
                      source=excluded.source,outlets=excluded.outlets,impact=excluded.impact,about=excluded.about,
                      is_current=1,last_saved=excluded.last_saved''',
                   [(team_id, item['date'], item['url'], item['title'], item['why'], item['source'], item.get('outlets'),
                     item['impact'], json.dumps(item['about'], ensure_ascii=False), saved, saved) for item in stories])


def save_version(db, team_id, kind, content):
    """Keep one copy of an assessment for each review date."""
    db.execute('INSERT OR REPLACE INTO context_history VALUES(?,?,?,?)',
               (team_id, kind, content['updated'], json.dumps(content, ensure_ascii=False)))


def expression(words):
    """Quote plain words for FTS5 and keep its OR, AND and NOT operators."""
    tokens = re.findall(r'"[^"]+"|\S+', words)
    return ' '.join(token if token in ('OR', 'AND', 'NOT') or token.startswith('"') else '"' + token.replace('"', '') + '"'
                    for token in tokens)


def find_news(db, team_id=None, words=None, since=None, until=None, limit=SHOWN):
    """Return saved stories, the best text match first, otherwise the newest first."""
    query, values = 'SELECT n.*,t.name AS team FROM news n JOIN teams t ON t.id=n.team_id', []
    conditions = []
    if words:
        query += ' JOIN news_search s ON s.rowid=n.id'
        conditions.append('news_search MATCH ?')
        values.append(expression(words))
    for condition, value in (('n.team_id=?', team_id), ('n.day>=?', since), ('n.day<=?', until)):
        if value:
            conditions.append(condition)
            values.append(value)
    if conditions:
        query += ' WHERE ' + ' AND '.join(conditions)
    query += ' ORDER BY ' + ('bm25(news_search),' if words else '') + 'n.day DESC,n.id LIMIT ?'
    return db.execute(query, (*values, limit)).fetchall()


def line(row):
    state = 'top 10' if row['is_current'] else 'archive'
    return f"{row['day']} | {row['team']} | {row['impact']:+d} | {state} | {row['title']} | {row['why']} | {row['url']}"


def main(args=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('team', nargs='?', help='Team slug, all teams when omitted')
    parser.add_argument('--search', help='Words to find. Join synonyms with OR')
    parser.add_argument('--since', help='First day, YYYY-MM-DD')
    parser.add_argument('--limit', type=int, default=SHOWN)
    parser.add_argument('--db', default=DEFAULT_DB)
    options = parser.parse_args(args)
    team_id = find_club(options.team).id if options.team else None
    with closing(connect(options.db)) as db:
        try:
            rows = find_news(db, team_id, options.search, options.since, limit=options.limit)
        except sqlite3.OperationalError as error:
            raise SystemExit(f'Cannot read this search: {error}')
    print('\n'.join(map(line, rows)) or 'No saved stories match')


if __name__ == '__main__':
    main()
