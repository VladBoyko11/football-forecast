"""Local SQLite store. Match facts can be rebuilt from sources, news history and saved forecasts cannot."""
from datetime import datetime
from pathlib import Path
import re
import sqlite3

from services.match_data.history import SeasonLine
from services.match_data.matches import SEASONS, stored_match
from services.match_data.store import DEFAULT_DB, VERSION

SQL = Path(__file__).parent


def require_english(text):
    """Reject Cyrillic text. The reviewer still checks the wording."""
    if re.search(r'[\u0400-\u052f]', text):
        raise ValueError('Use English in stored project context')


def backup(db, folder, moment=None):
    """Copy a live database into the folder and return the new file."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f'football-{moment or datetime.now():%Y%m%d-%H%M%S}.db'
    copy = sqlite3.connect(str(target))
    try:
        db.backup(copy)
    finally:
        copy.close()
    return target


def run_script(db, name):
    sql = (SQL / name).read_text(encoding='utf-8')
    try:
        db.executescript('BEGIN IMMEDIATE;\n' + sql + '\nCOMMIT;')
    except sqlite3.Error:
        if db.in_transaction:
            db.rollback()
        raise


def connect(path=DEFAULT_DB):
    """Open the store, create it when missing, and upgrade an older version after a backup."""
    is_file = str(path) != ':memory:'
    if is_file:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=30)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version > VERSION:
            raise ValueError(f'Unsupported database version {version}')
        if not version:
            run_script(db, 'schema.sql')
        elif version < VERSION:
            if is_file:
                backup(db, Path(path).parent / 'backups')
            for step in range(version + 1, VERSION + 1):
                run_script(db, f'upgrade_{step}.sql')
    except Exception:
        db.close()
        raise
    return db


def read_matches(db, league=False):
    """Return stored matches. League means the covered seasons, older ones belong to coaches' careers."""
    condition = f' WHERE is_league=1 AND season>={SEASONS[0]}' if league else ''
    return [stored_match(row) for row in db.execute(f'SELECT * FROM matches{condition} ORDER BY kickoff,id')]


def history(db):
    return read_matches(db, league=True)


def chances(db):
    return {r[0]: (r[1], r[2]) for r in db.execute('SELECT match_id,home,away FROM match_xg')}


def career(db):
    data = {}
    for season, player, *values in db.execute('SELECT season,player_id,position,minutes,bps,creation FROM player_seasons'):
        data.setdefault(season, {})[player] = SeasonLine(*values)
    return data


def sync(db, live=False, clubs=()):
    """Refresh the clubs, or everything in a database that was never filled.

    A new database first gets agents' texts, news and tactics from the tracked copy, and forecast runs after the matches.
    """
    from services.database import migrate, texts
    is_new = not migrate.is_filled(db) and texts.EXPORT.is_file()
    if is_new:
        with db:
            texts.restore(db)
    migrate.synchronize(db, live, clubs)
    if is_new:
        with db:
            texts.restore_runs(db)
    if not migrate.is_filled(db):
        migrate.mark_filled(db)
