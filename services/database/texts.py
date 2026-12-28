"""Texts written by agents: team profiles, coaches, morale, tactics, and the tracked copy of what cannot be downloaded again."""
from datetime import date
from pathlib import Path
import json
import os

from services.database import require_english
from services.database.news import save_news
from services.match_data.clubs import CLUBS
from services.match_data.source import ROOT

RUN_TABLE = """CREATE TABLE IF NOT EXISTS forecast_runs(
    id INTEGER PRIMARY KEY, match_id TEXT NOT NULL REFERENCES matches(id),
    observed_at TEXT NOT NULL, kickoff TEXT NOT NULL, evidence TEXT NOT NULL,
    report TEXT NOT NULL, CHECK(observed_at < kickoff)
)"""
EXPORT = ROOT / 'data' / 'context.json'
KINDS = ('profile', 'coach', 'morale')
TACTIC_FIELDS = ('slug', 'kind', 'title', 'recognised_by', 'summary', 'strengths', 'weaknesses', 'matchups', 'advice')
TABLES = {
    'team_texts': 'team_id,kind,updated',
    'news': 'team_id,day,url',
    'tactics': 'kind,slug',
    'forecast_runs': 'id',
}


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def save_text(db, club, kind, content, today=None):
    """Store a validated text of a team. An earlier review date keeps its own version."""
    text = content if kind == 'profile' else encode(content)
    require_english(text)
    updated = (today or date.today()).isoformat() if kind == 'profile' else content['updated']
    db.execute('INSERT OR REPLACE INTO team_texts VALUES (?,?,?,?)', (club.id, kind, updated, text))
    if kind == 'morale':
        latest = db.execute("SELECT max(updated) FROM team_texts WHERE team_id=? AND kind='morale'", (club.id,)).fetchone()[0]
        save_news(db, club.id, content['news'], current=updated == latest)
    if kind == 'coach':
        db.execute('DELETE FROM coach_spells WHERE coach_id=?', (content['coach_id'],))
        db.executemany('INSERT INTO coach_spells VALUES (?,?,?,?,?,?,?)',
                       [(content['coach_id'], content['coach'], job['from'], job.get('to'), job.get('team_id'), job['club'], encode(job))
                        for job in content['career']])


def save_tactic(db, tactic):
    """Store the description of a formation or a style."""
    if set(tactic) != set(TACTIC_FIELDS) or tactic['kind'] not in ('formation', 'style'):
        raise ValueError(f'A tactic needs exactly these fields: {", ".join(TACTIC_FIELDS)}. Kind is formation or style')
    require_english(encode(tactic))
    db.execute(f"INSERT OR REPLACE INTO tactics({','.join(TACTIC_FIELDS)}) VALUES({','.join('?' * len(TACTIC_FIELDS))})",
               [tactic[field] for field in TACTIC_FIELDS])


def has_table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def export(db, path=EXPORT):
    """Write texts, news, tactics and saved forecast runs to a file that git keeps.

    These tables only grow, so an export with fewer rows means the database was not restored. It is refused.
    """
    data = {}
    for table, order in TABLES.items():
        found = db.execute(f'SELECT * FROM {table} ORDER BY {order}').fetchall() if has_table(db, table) else []
        data[table] = [dict(row) for row in found]
    path = Path(path)
    before = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    lost = [table for table in TABLES if len(data[table]) < len(before.get(table, []))]
    if lost:
        raise ValueError(f'{path.name} has more rows than the database in {", ".join(lost)}. Restore them first: python3 -m services.database')
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix(f'.{os.getpid()}.tmp')
    draft.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    draft.replace(path)
    return path


def restore(db, path=EXPORT):
    """Add what the database lacks from the tracked copy. Forecast runs need their matches, so they come after the import."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    db.executemany('INSERT OR IGNORE INTO teams VALUES (?,?,?)', [(club.id, club.slug, club.name) for club in CLUBS])
    for table in ('team_texts', 'news', 'tactics'):
        insert(db, table, data.get(table, []))
    clubs = {club.id: club for club in CLUBS}
    latest = {row['team_id']: json.loads(row['content']) for row in data.get('team_texts', []) if row['kind'] == 'coach'}
    for team_id, content in latest.items():
        if db.execute('SELECT 1 FROM coach_spells WHERE coach_id=?', (content['coach_id'],)).fetchone() is None:
            save_text(db, clubs[team_id], 'coach', content)


def restore_runs(db, path=EXPORT):
    """Bring back saved forecast runs whose matches are already imported."""
    runs = json.loads(Path(path).read_text(encoding='utf-8')).get('forecast_runs', [])
    known = {row[0] for row in db.execute('SELECT id FROM matches')}
    db.execute(RUN_TABLE)
    insert(db, 'forecast_runs', [run for run in runs if run['match_id'] in known])


def insert(db, table, found):
    for row in found:
        db.execute(f"INSERT OR IGNORE INTO {table}({','.join(row)}) VALUES({','.join('?' * len(row))})", list(row.values()))
