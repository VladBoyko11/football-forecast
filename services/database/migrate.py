"""Import snapshots into normalized facts. Only live mode may request data."""
from dataclasses import astuple
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path

from services.database import require_english, read_matches
from services.database.news import save_news, save_version
from services.match_data import history as fantasy, restarts, snapshots
from services.match_data.clubs import CLUBS
from services.match_data.matches import SEASONS, CURRENT_SEASON, match_settled
from services.match_data.source import FANTASY, FANTASY_HISTORY, ROOT, cache_file, fetch, fetch_many
from services.match_data.squads import parse_lineup, player_name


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


def player_data(db, season, rows, observed):
    db.execute('DELETE FROM player_seasons WHERE season=?', (season,))
    for raw in rows:
        line = fantasy.season_line(raw)
        if line.position == '—':
            continue
        pid = str(raw['code'])
        name = ' '.join((raw.get('first_name') or '', raw.get('second_name') or '')).strip()
        db.execute('INSERT INTO players VALUES (?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name',
                   (pid, name or raw['web_name']))
        metrics = {k: raw.get(k) for k in ('goals_scored', 'assists', 'starts', 'yellow_cards', 'red_cards',
                                           'expected_goals', 'expected_assists', 'team_code')}
        db.execute('INSERT OR REPLACE INTO player_seasons VALUES (?,?,?,?,?,?,?)',
                   (season, pid, *astuple(line), encode(metrics)))
        if season == CURRENT_SEASON:
            db.execute('INSERT OR REPLACE INTO availability VALUES (?,?,?,?,?,?,?)',
                       (pid, str(raw['team_code']), observed, raw['status'], raw['chance_of_playing_next_round'],
                        raw['news'], raw.get('news_added')))


def archive(db, games, live):
    for year in fantasy.PAST_SEASONS:
        root = f'{FANTASY_HISTORY}/{fantasy.season_folder(year)}/'
        names = ['players_raw'] + (['gws/merged_gw'] if year in fantasy.CHANCE_SEASONS else [])
        urls = [root + n + '.csv' for n in names]
        if not changed(db, root, [stamp(url) for url in urls]):
            continue
        if live:
            for name in names:
                fantasy.history_rows(year, name)
        rows = snapshots.cached(urls[0], required=True)
        player_data(db, year, rows, None)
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
    data = fetch(url) if live else snapshots.cached(url, required=True)
    if changed(db, url, [stamp(url)]):
        player_data(db, CURRENT_SEASON, data['elements'], datetime.fromtimestamp(
            cache_file(url).stat().st_mtime, timezone.utc).isoformat())


def lineup_data(db, m, side, team, sheet, events):
    if not sheet:
        return
    lineup = parse_lineup(sheet, events or {})
    managers = sheet.get('managers') or []
    db.execute('INSERT INTO lineups VALUES (?,?,?,?,?)',
               (m.id, team, lineup.formation, lineup.manager, managers[0].get('id') if managers else None))
    roster = {p.player_id: (i, p) for i, p in enumerate(lineup.starters + lineup.substitutes)}
    for raw in sheet.get('players', []):
        pid = raw['id']
        db.execute('INSERT OR IGNORE INTO players VALUES (?,?)', (pid, player_name(raw)))
        index, player = roster.get(pid, (None, None))
        values = (index if player and player.started else None, player.position if player else None,
                  int(player.started) if player else 0)
        performance = (player.minutes, player.goals, player.assists) if player else (0, 0, 0)
        if not events:
            performance = (None, None, None)
        db.execute('INSERT INTO match_players VALUES (?,?,?,?,?,?,?,?,?)', (m.id, team, pid, *values, *performance))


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
        lineup_data(db, m, side, team, (sheets or {}).get(side + '_team'), actions)


def context(db, clubs):
    from services.model import coach, morale
    for club in clubs:
        folder = ROOT / 'docs' / 'teams' / club.slug
        paths = [folder / name for name in ('README.md', 'coach.json', 'morale.json')]
        if not changed(db, 'context/' + club.slug, [p.stat().st_mtime_ns for p in paths]):
            continue
        profile, coach_text, morale_text = [p.read_text(encoding='utf-8') for p in paths]
        require_english(profile + coach_text + morale_text)
        manager, assessment = coach.load(club), morale.load(club)
        db.execute('INSERT OR REPLACE INTO team_context VALUES (?,?,?,?)',
                   (club.id, profile, encode(manager), encode(assessment)))
        save_news(db, club.id, assessment['news'])
        save_version(db, club.id, 'morale', assessment)
        save_version(db, club.id, 'coach', manager)
        db.execute('DELETE FROM coach_spells WHERE coach_id=?', (manager['coach_id'],))
        for job in manager['career']:
            db.execute('INSERT INTO coach_spells VALUES (?,?,?,?,?,?,?)',
                       (manager['coach_id'], manager['coach'], job['from'], job['to'], job['team_id'],
                        job['club'], encode(job)))
    for path in (ROOT / 'forecasts').glob('????-??-??-*.md'):
        text = path.read_text(encoding='utf-8')
        require_english(text)
        found = db.execute("""SELECT m.id FROM matches m JOIN teams h ON m.home_id=h.id
                            JOIN teams a ON m.away_id=a.id
                            WHERE substr(m.kickoff,1,10)||'-'||h.slug||'-'||a.slug=?""", (path.stem,)).fetchone()
        db.execute('INSERT OR REPLACE INTO forecasts VALUES (?,?,?)', (path.name, found[0] if found else None, text))


def synchronize(db, live, clubs):
    """A full migration imports all 20 clubs. Routine runs only refresh the current season."""
    subset = bool(clubs) and db.execute('SELECT count(*) FROM team_context').fetchone()[0] == len(CLUBS)
    selected = clubs if subset else CLUBS
    games = list(snapshots.calendar(selected, [CURRENT_SEASON] if subset else SEASONS, live))
    now = datetime.now(timezone.utc)
    if live:
        fetch_many(snapshots.refresh_match, [m for m in games if m.is_league and m.finished
                                            and m.season == CURRENT_SEASON])
    with db:
        fixtures(db, games)
        context(db, selected)
        all_games = list(read_matches(db))
        archive(db, all_games, live)
        finished = [m for m in games if m.finished]
        if subset:
            imported = {r[0] for r in db.execute('SELECT DISTINCT match_id FROM restarts')}
            finished = [m for m in finished if m.id not in imported or match_settled(m) >= now - timedelta(days=1)]
        restarts.populate(db, finished, live=live)
        for m in finished:
            details(db, m)
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Foreign key check failed')
