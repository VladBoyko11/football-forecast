"""The local store: news history, search, upgrades and backups."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import json
import sqlite3

from services.database import SQL, VERSION, backup, connect, migrate, require_english, sync, texts
from services.database.news import find_news, line, save_news
from services.database.texts import export, restore, save_tactic, save_text
from services.match_data import restarts, store
from services.match_data.clubs import CLUBS
from services.match_data.source import SourceError
from services.teams import events

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)


def story(number, title='Striker injured in training', **changes):
    return {'date': f'2026-12-{number:02d}', 'title': title, 'why': 'The attack loses its main scorer.', 'source': 'Sky Sports',
            'url': f'https://www.skysports.com/{number}', 'outlets': 3, 'impact': -1, 'about': ['team'], **changes}


class NewsHistory(TestCase):
    def setUp(self):
        self.db = connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executemany('INSERT INTO teams VALUES(?,?,?)', [('1', 'one', 'One'), ('2', 'two', 'Two')])

    def test_story_that_left_the_top_ten_is_kept(self):
        save_news(self.db, '1', [story(1), story(2)], NOW)
        save_news(self.db, '1', [story(2), story(3)], NOW + timedelta(days=7))
        rows = {row['day']: row for row in find_news(self.db, '1')}
        self.assertEqual({day: row['is_current'] for day, row in rows.items()},
                         {'2026-12-01': 0, '2026-12-02': 1, '2026-12-03': 1})
        self.assertEqual(rows['2026-12-02']['first_saved'], NOW.isoformat(timespec='seconds'))
        self.assertGreater(rows['2026-12-02']['last_saved'], rows['2026-12-02']['first_saved'])

    def test_archive_and_legacy_history_survive_a_new_review_and_export(self):
        club = CLUBS[0]
        self.db.execute('INSERT OR IGNORE INTO teams VALUES(?,?,?)', (club.id, club.slug, club.name))
        earlier = story(1, date='2026-06-01')
        legacy = dict(updated='2026-06-01', news=[earlier])
        current = dict(updated='2026-12-27', news=[story(2)], archive=[earlier])
        save_text(self.db, club, 'morale', legacy)
        save_text(self.db, club, 'morale', current)
        save_text(self.db, club, 'morale', legacy)
        recent, archived = find_news(self.db, club.id)
        self.assertIn('current review', line(recent))
        self.assertIn('archive', line(archived))
        self.assertEqual(archived['url'], earlier['url'])
        with TemporaryDirectory() as folder, closing(connect(':memory:')) as copy:
            restore(copy, export(self.db, Path(folder) / 'context.json'))
            rows = copy.execute('SELECT content FROM team_texts ORDER BY updated').fetchall()
            self.assertEqual([json.loads(row[0]) for row in rows], [legacy, current])
            self.assertEqual([row['is_current'] for row in find_news(copy, club.id)], [1, 0])

    def test_backdated_review_inserts_only_unseen_stories_as_inactive(self):
        club = CLUBS[0]
        self.db.execute('INSERT OR IGNORE INTO teams VALUES(?,?,?)', (club.id, club.slug, club.name))
        save_text(self.db, club, 'morale', dict(updated='2026-12-27', news=[story(2)]))
        before = dict(find_news(self.db, club.id)[0])
        older = dict(updated='2026-12-10', news=[story(1, 'New historical story'), story(2, 'Old title')])
        save_text(self.db, club, 'morale', older)
        save_text(self.db, club, 'morale', older)
        current, historic = find_news(self.db, club.id)
        self.assertEqual(dict(current), before)
        self.assertEqual(historic['is_current'], 0)
        self.assertEqual(historic['title'], 'New historical story')
        self.assertEqual(len(find_news(self.db, club.id, words='historical')), 1)

    def test_earlier_events_recover_only_the_teams_known_names_at_review_time(self):
        club = CLUBS[0]
        self.db.execute('INSERT OR IGNORE INTO teams VALUES(?,?,?)', (club.id, club.slug, club.name))
        for day, event in (('2026-06-01', 'Injury'), ('2026-12-28', 'Recovery')):
            save_text(self.db, club, 'morale', dict(updated=day, news=[story(1, date='2026-06-01', event=event)]))
        with mock.patch.object(store, 'connection', return_value=self.db):
            saved = store.saved_news(club.id, NOW.date() - timedelta(days=365), NOW.date() - timedelta(days=91), NOW.date())
        self.assertEqual([item['event'] for item in saved], ['Injury'])

    def test_teams_do_not_touch_each_other(self):
        save_news(self.db, '1', [story(1)], NOW)
        save_news(self.db, '2', [story(1)], NOW)
        self.assertEqual([row['is_current'] for row in find_news(self.db)], [1, 1])

    def test_search_knows_word_forms_synonyms_and_dates(self):
        save_news(self.db, '1', [story(1), story(2, 'Coach sacked after three defeats', why='The third coach this season.'),
                                 story(3, 'Kadıoğlu signs a new contract', why='Stability on the left.')], NOW)
        found = lambda **options: [row['day'] for row in find_news(self.db, '1', **options)]
        self.assertEqual(found(words='injury'), [])
        self.assertEqual(found(words='injuries OR injured'), ['2026-12-01'])
        self.assertEqual(found(words='coaches'), ['2026-12-02'])
        self.assertEqual(found(words='kadioglu') or found(words='Kadıoğlu'), ['2026-12-03'])
        self.assertEqual(found(words='"new contract"'), ['2026-12-03'])
        self.assertEqual(found(since='2026-12-02', until='2026-12-02'), ['2026-12-02'])
        self.assertEqual(found(words="striker's (drop"), [])

    def test_changed_title_replaces_the_searchable_text(self):
        save_news(self.db, '1', [story(1)], NOW)
        save_news(self.db, '1', [story(1, 'Goalkeeper returns')], NOW)
        self.assertEqual(find_news(self.db, words='striker'), [])
        self.assertEqual(len(find_news(self.db, words='goalkeeper')), 1)

    def test_every_review_of_a_text_is_kept(self):
        club = CLUBS[0]
        self.db.execute('INSERT OR IGNORE INTO teams VALUES(?,?,?)', (club.id, club.slug, club.name))
        for updated, mood in (('2026-12-01', 'low'), ('2026-12-20', 'good'), ('2026-12-20', 'better')):
            save_text(self.db, club, 'morale', {'updated': updated, 'conclusion': mood, 'news': []})
        rows = self.db.execute('SELECT updated,content FROM team_texts ORDER BY updated').fetchall()
        self.assertEqual([row['updated'] for row in rows], ['2026-12-01', '2026-12-20'])
        self.assertIn('better', rows[1]['content'])


TACTIC = dict(slug='low-block', kind='style', title='Low block', recognised_by='Deep tackles', summary='Defends deep.',
              strengths='- No space', weaknesses='- Crosses', matchups='Useful against possession.', advice='The first goal matters.')


class TrackedCopy(TestCase):
    def test_texts_news_and_tactics_survive_the_loss_of_the_database(self):
        club = CLUBS[0]
        coach = dict(updated='2026-12-20', coach='A Coach', coach_id='77', conclusion='Attacks.', style=[],
                     career=[{'club': club.name, 'team_id': club.id, 'from': '2025-07-01', 'to': None}])
        with TemporaryDirectory() as folder:
            first, second, path = connect(':memory:'), connect(':memory:'), Path(folder) / 'context.json'
            for db in (first, second):
                self.addCleanup(db.close)
            first.execute('INSERT INTO teams VALUES(?,?,?)', (club.id, club.slug, club.name))
            save_text(first, club, 'profile', '# Profile', NOW.date())
            save_text(first, club, 'coach', coach)
            save_news(first, club.id, [story(1), story(2)], NOW)
            save_news(first, club.id, [story(2)], NOW)
            save_tactic(first, TACTIC)
            restore(second, export(first, path))
            for table in ('team_texts', 'news', 'tactics', 'coach_spells'):
                query = f'SELECT * FROM {table}'
                self.assertEqual([tuple(row) for row in second.execute(query)], [tuple(row) for row in first.execute(query)], table)
            self.assertEqual(len(find_news(second, words='striker')), 2)

    def test_interrupted_first_import_still_restores_forecast_runs(self):
        run = dict(id=5, match_id='m', observed_at='2026-12-01', kickoff='2026-12-02', evidence='{}', report='Report')
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'context.json'
            path.write_text(json.dumps({'team_texts': [], 'news': [], 'tactics': [TACTIC], 'forecast_runs': [run]}), encoding='utf-8')
            db = connect(':memory:')
            self.addCleanup(db.close)

            def importing(db, live, clubs):
                with db:
                    db.execute('''INSERT INTO matches(id,kickoff,season,competition,is_league,is_friendly,finished,home_id,away_id,home,away,is_neutral)
                                  VALUES('m','2026-12-02',2026,'Cup',0,0,0,?,?,'A','B',0)''', (CLUBS[0].id, CLUBS[1].id))
            restored = {'restore': restore, 'restore_runs': texts.restore_runs}
            with mock.patch.object(texts, 'EXPORT', path), \
                    mock.patch.object(texts, 'restore', lambda db: restored['restore'](db, path)), \
                    mock.patch.object(texts, 'restore_runs', lambda db: restored['restore_runs'](db, path)):
                with mock.patch.object(migrate, 'synchronize', side_effect=SourceError('down')), self.assertRaises(SourceError):
                    sync(db)
                self.assertFalse(migrate.is_filled(db))
                with mock.patch.object(migrate, 'synchronize', side_effect=importing):
                    sync(db)
        self.assertTrue(migrate.is_filled(db))
        self.assertEqual(db.execute('SELECT id FROM forecast_runs').fetchone()[0], 5)
        self.assertEqual(db.execute('SELECT slug FROM tactics').fetchone()[0], 'low-block')

    def test_export_never_shrinks_the_tracked_copy(self):
        with TemporaryDirectory() as folder:
            full, empty, path = connect(':memory:'), connect(':memory:'), Path(folder) / 'context.json'
            for db in (full, empty):
                self.addCleanup(db.close)
            save_tactic(full, TACTIC)
            before = export(full, path).read_text(encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'more rows than the database in tactics'):
                export(empty, path)
            self.assertEqual(path.read_text(encoding='utf-8'), before)

    def test_incomplete_or_foreign_tactic_is_refused(self):
        db = connect(':memory:')
        self.addCleanup(db.close)
        for change in ({'kind': 'trick'}, {'extra': '1'}, {'summary': chr(1040)}):
            with self.assertRaises(ValueError):
                save_tactic(db, {**TACTIC, **change})
        self.assertEqual(db.execute('SELECT count(*) FROM tactics').fetchone()[0], 0)


class TeamPage(TestCase):
    def test_totals_use_only_matches_known_for_both_sides(self):
        db = connect(':memory:')
        self.addCleanup(db.close)
        db.execute(restarts.SCHEMA)
        team, rival = CLUBS[0], CLUBS[1]
        db.executemany('INSERT INTO teams VALUES(?,?,?)', [(club.id, club.slug, club.name) for club in (team, rival)])
        for number, corners in ((1, (7, 3)), (2, (4, None))):
            db.execute('''INSERT INTO matches(id,kickoff,season,competition,is_league,is_friendly,finished,home_id,away_id,home,away,
                          home_goals,away_goals,is_neutral) VALUES(?,?,2026,'Premier League',1,0,1,?,?,?,?,1,0,0)''',
                       (str(number), (NOW - timedelta(days=number)).isoformat(), team.id, rival.id, team.name, rival.name))
            db.executemany('INSERT INTO restarts(match_id,team_id,corners_taken,commentary_checked) VALUES(?,?,?,0)',
                           [(str(number), club.id, count) for club, count in zip((team, rival), corners)])
        text = events.render(team, db, NOW)
        self.assertIn('| Corners taken | 7 | 3 | 7.00 | 3.00 | 10.00 | 1 | 1 of 2 |', text)
        self.assertIn('| Yellow cards | — | — | — | — | — | — | 0 of 2 |', text)
        self.assertIn('4 : —', text)


VERSION_1 = '''CREATE TABLE teams(id TEXT PRIMARY KEY,slug TEXT UNIQUE,name TEXT);
    CREATE TABLE players(id TEXT PRIMARY KEY,name TEXT); CREATE TABLE matches(id TEXT PRIMARY KEY);
    CREATE TABLE lineups(match_id TEXT,team_id TEXT); CREATE TABLE match_players(match_id TEXT,player_id TEXT);
    CREATE TABLE team_context(team_id TEXT PRIMARY KEY,profile TEXT,coach TEXT,morale TEXT);
    CREATE TABLE sync_state(resource TEXT,version TEXT,observed_at TEXT);
    CREATE TABLE news(team_id TEXT,title TEXT); INSERT INTO news VALUES('1','Old');
    INSERT INTO teams VALUES('1','one','One');
    INSERT INTO team_context VALUES('1','# One','{"updated":"2026-12-01"}','{"updated":"2026-12-02"}');
    CREATE TABLE forecast_runs(id INTEGER); INSERT INTO forecast_runs VALUES(7); PRAGMA user_version=1;'''


class Versions(TestCase):
    def test_older_database_is_copied_then_upgraded(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'football.db'
            old = sqlite3.connect(str(path))
            old.executescript(VERSION_1)
            old.close()
            db = connect(path)
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], VERSION)
            self.assertEqual(db.execute('SELECT id FROM forecast_runs').fetchone()[0], 7)
            self.assertEqual([tuple(row) for row in db.execute('SELECT kind,updated FROM team_texts ORDER BY kind')],
                             [('coach', '2026-12-01'), ('morale', '2026-12-02'), ('profile', '2026-12-02')])
            db.close()
            self.assertEqual(len(list((Path(folder) / 'backups').glob('*.db'))), 1)

    def test_newer_database_is_refused(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'football.db'
            db = sqlite3.connect(str(path))
            db.execute(f'PRAGMA user_version={VERSION + 1}')
            db.close()
            with self.assertRaises(ValueError):
                connect(path)

    def test_new_and_upgraded_databases_share_the_added_tables(self):
        fresh = (SQL / 'schema.sql').read_text(encoding='utf-8')
        for name in ('coaches', 'standings', 'season_stats', 'fantasy_players', 'player_matches', 'tactics', 'team_texts'):
            upgrade = (SQL / 'upgrade_3.sql').read_text(encoding='utf-8')
            start = upgrade.index(f'CREATE TABLE {name}(')
            self.assertIn(upgrade[start:upgrade.index(');', start)], fresh, name)

    def test_backup_is_a_readable_copy(self):
        with TemporaryDirectory() as folder:
            db = connect(':memory:')
            self.addCleanup(db.close)
            db.execute("INSERT INTO teams VALUES('1','one','One')")
            db.commit()
            copy = sqlite3.connect(str(backup(db, folder)))
            with closing(copy):
                self.assertEqual(copy.execute('SELECT name FROM teams').fetchone()[0], 'One')

    def test_only_english_text_is_stored(self):
        require_english('Arsenal, Kadıoğlu')
        with self.assertRaises(ValueError):
            require_english(chr(1040))
