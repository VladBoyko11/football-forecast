"""Import saved source responses into normalized facts. Requests happen before, in download.py."""
from dataclasses import astuple
from datetime import datetime, timezone
import json

from services.database import read_matches, require_english
from services.database.download import career_seasons, download, expected_lineups, recent
from services.match_data import history as fantasy, restarts, snapshots
from services.match_data.clubs import CLUBS
from services.match_data.coaches import coach_in_charge, head_of
from services.match_data.matches import CURRENT_SEASON, SEASONS
from services.match_data.source import FANTASY, FANTASY_HISTORY, ROOT, cache_file, fetch
from services.match_data.squads import parse_lineup, player_name
from services.match_data.store import forget

PARTS = ('overall', 'home', 'away')
FULL_IMPORT = 'full import'


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def stamp(url):
    path = cache_file(url)
    return path.stat().st_mtime_ns if path.exists() else 0


def changed(db, key, stamps):
    version = encode(stamps)
    row = db.execute('SELECT version FROM sync_state WHERE resource=?', (key,)).fetchone()
    if row and row[0] == version:
        return False
    observed = datetime.fromtimestamp(max(stamps) / 1e9, timezone.utc).isoformat()
    db.execute('INSERT OR REPLACE INTO sync_state VALUES (?,?,?)', (key, version, observed))
    return True


def fixtures(db, games):
    for c in CLUBS:
        db.execute('INSERT INTO teams VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET slug=excluded.slug,name=excluded.name',
                   (c.id, c.slug, c.name))
    db.executemany('INSERT OR IGNORE INTO teams VALUES (?,NULL,?)',
                   (pair for m in games for pair in [(m.home_id, m.home), (m.away_id, m.away)]))
    columns = list(games[0].__dataclass_fields__)
    update = ','.join(f'{key}=excluded.{key}' for key in columns[1:])
    sql = f"INSERT INTO matches ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})"
    db.executemany(sql + ' ON CONFLICT(id) DO UPDATE SET ' + update,
                   ((m.id, m.kickoff.isoformat(), *astuple(m)[2:]) for m in games))


def player_data(db, season, rows):
    db.execute('DELETE FROM player_seasons WHERE season=?', (season,))
    for raw in rows:
        line = fantasy.season_line(raw)
        if line.position == '—':
            continue
        pid = str(raw['code'])
        name = ' '.join((raw.get('first_name') or '', raw.get('second_name') or '')).strip()
        db.execute('INSERT INTO players(id,name) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name',
                   (pid, name or raw['web_name']))
        metrics = {k: raw.get(k) for k in ('goals_scored', 'assists', 'starts', 'yellow_cards', 'red_cards',
                                           'expected_goals', 'expected_assists', 'team_code')}
        db.execute('INSERT OR REPLACE INTO player_seasons VALUES (?,?,?,?,?,?,?)',
                   (season, pid, *astuple(line), encode(metrics)))


def fantasy_list(db, rows, observed):
    """Replace the Fantasy list and record every change of a player's availability."""
    columns = [row[1] for row in db.execute('PRAGMA table_info(fantasy_players)')]
    db.execute('DELETE FROM fantasy_players')
    db.executemany(f"INSERT INTO fantasy_players({','.join(columns)}) VALUES({','.join('?' * len(columns))})",
                   ([str(raw[key]) if key in ('code', 'team_code') else raw[key] for key in columns] for raw in rows))
    last = {row[0]: tuple(row)[1:] for row in db.execute('''SELECT player_id,team_id,status,chance,news FROM availability a
        WHERE observed_at=(SELECT max(observed_at) FROM availability WHERE player_id=a.player_id)''')}
    known = {row[0] for row in db.execute('SELECT id FROM players')}
    for raw in rows:
        state = str(raw['team_code']), raw['status'], raw['chance_of_playing_next_round'], raw['news']
        if str(raw['code']) in known and last.get(str(raw['code'])) != state:
            db.execute('INSERT OR REPLACE INTO availability VALUES (?,?,?,?,?,?,?)',
                       (str(raw['code']), state[0], observed, *state[1:], raw.get('news_added')))


def archive(db, games):
    for year in fantasy.PAST_SEASONS:
        root = f'{FANTASY_HISTORY}/{fantasy.season_folder(year)}/'
        names = ['players_raw'] + (['gws/merged_gw'] if year in fantasy.CHANCE_SEASONS else [])
        urls = [root + n + '.csv' for n in names]
        if not changed(db, root, [stamp(url) for url in urls]):
            continue
        rows = snapshots.cached(urls[0], required=True)
        player_data(db, year, rows)
        if len(names) == 1:
            continue
        played = fantasy.appearances_by_fixture(rows, snapshots.cached(urls[1], required=True))
        db.execute('DELETE FROM match_xg WHERE match_id IN (SELECT id FROM matches WHERE season=?)', (year,))
        for m in games:
            if m.season == year and m.is_league and m.finished:
                sides = played.get(fantasy.match_key(m))
                if sides:
                    goals = [sum(float(r['expected_goals']) for r in sides[t]) for t in (m.home_id, m.away_id)]
                    db.execute('INSERT INTO match_xg VALUES (?,?,?,?)', (m.id, *goals, 'Fantasy archive'))
    url = FANTASY + '/bootstrap-static/'
    data = snapshots.cached(url, required=True)
    if changed(db, url, [stamp(url)]):
        player_data(db, CURRENT_SEASON, data['elements'])
        fantasy_list(db, data['elements'], datetime.fromtimestamp(cache_file(url).stat().st_mtime, timezone.utc).isoformat())


def lineup_data(db, m, team, sheet, events):
    """Store one team sheet. Slots number those who played, starters in the order of the formation."""
    if not sheet:
        return
    lineup = parse_lineup(sheet, events or {})
    coach_id, coach = head_of(sheet)
    db.execute('INSERT INTO lineups(match_id,team_id,formation,manager,coach_id,coach,shape) VALUES (?,?,?,?,?,?,?)',
               (m.id, team, lineup.formation, lineup.manager, coach_id, coach, encode((sheet.get('formation') or {}).get('lineup') or [])))
    roster = {p.player_id: (i, p) for i, p in enumerate(lineup.starters + lineup.substitutes)}
    for raw in sheet.get('players', []):
        name = player_name(raw)
        db.execute('INSERT OR IGNORE INTO players(id,name) VALUES (?,?)', (raw['id'], name))
        slot, player = roster.get(raw['id'], (None, None))
        performance = (None, None, None) if not events else (player.minutes, player.goals, player.assists) if player else (0, 0, 0)
        db.execute('INSERT INTO match_players VALUES (?,?,?,?,?,?,?,?,?,?)',
                   (m.id, team, raw['id'], slot, player.position if player else None, int(bool(player and player.started)), *performance, name))


def details(db, m):
    urls = snapshots.match_resources(m)
    stamps = [stamp(u) for u in urls]
    if not any(stamps) or not changed(db, 'match/' + m.id, stamps):
        return
    stats, sheets, events, officials = map(snapshots.cached, urls)
    referee = next((row['official']['name'] for row in (officials or {}).get('matchOfficials', [])
                    if row['type'] == 'Referee'), None)
    if referee:
        db.execute('INSERT OR REPLACE INTO officials VALUES (?,?)', (m.id, referee))
    by_team = {str(row['teamId']): row['stats'] for row in stats or []}
    if stats is not None:
        db.execute('DELETE FROM match_stats WHERE match_id=?', (m.id,))
        for tid, data in by_team.items():
            db.execute('INSERT INTO match_stats VALUES (?,?,?)', (m.id, tid, encode(data)))
        if m.season == CURRENT_SEASON and m.is_league:
            db.execute('DELETE FROM match_xg WHERE match_id=?', (m.id,))
            xg = [by_team.get(tid, {}).get('expectedGoals') for tid in (m.home_id, m.away_id)]
            if None not in xg:
                db.execute('INSERT INTO match_xg VALUES (?,?,?,?)', (m.id, *xg, 'Premier League'))
    if events is not None:
        db.execute('DELETE FROM events WHERE match_id=?', (m.id,))
    if sheets is not None:
        db.execute('DELETE FROM match_players WHERE match_id=?', (m.id,))
        db.execute('DELETE FROM lineups WHERE match_id=?', (m.id,))
    for side, team in [('home', m.home_id), ('away', m.away_id)]:
        actions = (events or {}).get(side + 'Team') or {}
        for key in ('goals', 'cards', 'subs'):
            db.executemany('INSERT INTO events VALUES (?,?,?,?,?)',
                           ((m.id, team, key, i, encode(e)) for i, e in enumerate(actions.get(key, []))))
        lineup_data(db, m, team, (sheets or {}).get(side + '_team'), actions)


def tables(db, seasons, clubs):
    """Store league tables, season totals and coaches in charge."""
    for season in seasons:
        entries = snapshots.standings(season, False)
        for entry in entries:
            for part in PARTS:
                row = entry[part]
                db.execute('INSERT OR REPLACE INTO standings VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                           (season, entry['team']['id'], part, row['position'], row['played'], row['won'], row['drawn'], row['lost'],
                            row['goalsFor'], row['goalsAgainst'], row['points']))
        present = {entry['team']['id'] for entry in entries}
        for club in clubs:
            totals = snapshots.season_totals(club.id, season, False) if club.id in present else None
            if totals:
                db.execute('INSERT OR REPLACE INTO season_stats VALUES (?,?,?)', (season, club.id, encode(totals)))


def coaches(db, managers):
    for club in CLUBS:
        coach = coach_in_charge(managers, club.id)
        db.execute('DELETE FROM coaches WHERE team_id=?', (club.id,))
        if coach:
            db.execute('INSERT INTO coaches VALUES (?,?,?,?,?)', (club.id, *astuple(coach)))


def appearances(db, clubs):
    """Store recent league matches of every player of the clubs, for the rating of the last games."""
    teams = {club.id for club in clubs}
    players = [(row['code'], row['id']) for row in db.execute('SELECT code,id,team_code FROM fantasy_players') if row['team_code'] in teams]
    known = {row[0] for row in db.execute('SELECT id FROM players')}
    for code, fantasy_id in players:
        rows = snapshots.recent_appearances(fantasy_id, False)
        if rows is not None and code in known:
            db.execute('DELETE FROM player_matches WHERE player_id=?', (code,))
            db.executemany('INSERT OR REPLACE INTO player_matches VALUES (?,?,?,?)',
                           ((code, row['kickoff_time'], row['minutes'], row['bps']) for row in rows))


def careers(db, clubs):
    """Store matches and team sheets from the coaches' jobs at any club, back to the first season of the source."""
    grounds = {}
    for row in db.execute('SELECT season,home_id,ground FROM matches WHERE is_league AND season>=?', (SEASONS[0],)):
        grounds.setdefault(row['season'], {}).setdefault(row['home_id'], set()).add(row['ground'])
    for team_id, season in career_seasons(db, clubs):
        games = snapshots.saved_schedule(team_id, season, grounds.get(season))
        if games:
            fixtures(db, games)
        for m in games:
            if m.finished:
                details(db, m)


def saved_forecasts(db):
    """Link forecast files to their matches."""
    for path in (ROOT / 'forecasts').glob('????-??-??-*.md'):
        text = path.read_text(encoding='utf-8')
        require_english(text)
        found = db.execute("""SELECT m.id FROM matches m JOIN teams h ON m.home_id=h.id
                            JOIN teams a ON m.away_id=a.id
                            WHERE substr(m.kickoff,1,10)||'-'||h.slug||'-'||a.slug=?""", (path.stem,)).fetchone()
        db.execute('INSERT OR REPLACE INTO forecasts VALUES (?,?,?)', (path.name, found[0] if found else None, text))


def refresh_lineups(db, match):
    """Store the line-ups of an upcoming match as soon as the source publishes them."""
    fetch(snapshots.match_resources(match)[1], max_age=0)
    with db:
        details(db, match)
    forget()


def refreshed(db, clubs):
    """Remember how old the data of each team is, by the age of its saved schedule."""
    for club in clubs:
        moment = snapshots.schedule_moment(club.id, CURRENT_SEASON)
        db.execute('INSERT OR REPLACE INTO sync_state VALUES (?,?,?)', (f'team/{club.id}', '1', moment.isoformat(timespec='seconds')))


def import_saved(db, clubs, is_full):
    """Replace facts from the saved responses in one transaction."""
    seasons = SEASONS if is_full else (CURRENT_SEASON,)
    games = list(snapshots.calendar(clubs, seasons, False, with_league=is_full))
    managers = snapshots.saved_managers(CURRENT_SEASON)
    with db:
        fixtures(db, games)
        archive(db, read_matches(db))
        finished = sorted((m for m in games if m.finished), key=lambda m: m.kickoff)
        if not is_full:
            imported = {r[0] for r in db.execute('SELECT DISTINCT match_id FROM restarts')}
            changing = {m.id for m in recent(finished)}
            finished = [m for m in finished if m.id not in imported or m.id in changing]
        restarts.populate(db, finished)
        for m in finished + expected_lineups(games):
            details(db, m)
        tables(db, seasons, clubs)
        coaches(db, managers)
        appearances(db, clubs)
        careers(db, clubs)
        saved_forecasts(db)
        refreshed(db, clubs)
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Foreign key check failed')
    forget()


def is_filled(db):
    """Tell whether a full import, with the tracked copy, has ever finished."""
    return db.execute('SELECT 1 FROM sync_state WHERE resource=?', (FULL_IMPORT,)).fetchone() is not None


def mark_filled(db):
    with db:
        db.execute('INSERT OR REPLACE INTO sync_state VALUES (?,?,?)', (FULL_IMPORT, '1', datetime.now(timezone.utc).isoformat()))


def synchronize(db, live, clubs):
    """Refresh the given clubs in the current season. Without clubs, or in a new database, import all clubs and seasons."""
    is_full = not clubs or not is_filled(db)
    clubs = CLUBS if is_full else clubs
    if live:
        download(db, clubs, is_full)
    import_saved(db, clubs, is_full)
