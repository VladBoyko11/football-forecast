"""The local store: news history, search, upgrades and backups."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import sqlite3

from services.database import SQL, VERSION, backup, connect, require_english
from services.database.news import find_news, save_news, save_version
from services.match_data import restarts
from services.match_data.clubs import CLUBS
from services.team_docs import events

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

    def test_assessments_keep_one_copy_per_review_date(self):
        for updated, mood in (('2026-12-01', 'low'), ('2026-12-20', 'good'), ('2026-12-20', 'better')):
            save_version(self.db, '1', 'morale', {'updated': updated, 'conclusion': mood})
        rows = self.db.execute('SELECT updated,content FROM context_history ORDER BY updated').fetchall()
        self.assertEqual([row['updated'] for row in rows], ['2026-12-01', '2026-12-20'])
        self.assertIn('better', rows[1]['content'])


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


class Versions(TestCase):
    def test_older_database_is_copied_then_upgraded(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'football.db'
            old = sqlite3.connect(str(path))
            old.executescript('''CREATE TABLE teams(id TEXT PRIMARY KEY,slug TEXT,name TEXT);
                CREATE TABLE matches(id TEXT PRIMARY KEY); CREATE TABLE sync_state(resource TEXT);
                CREATE TABLE news(team_id TEXT,title TEXT); INSERT INTO news VALUES('1','Old');
                CREATE TABLE forecast_runs(id INTEGER); INSERT INTO forecast_runs VALUES(7); PRAGMA user_version=1;''')
            old.close()
            db = connect(path)
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], VERSION)
            self.assertEqual(db.execute('SELECT id FROM forecast_runs').fetchone()[0], 7)
            self.assertEqual(find_news(db), [])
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

    def test_new_and_upgraded_databases_have_the_same_news_tables(self):
        fresh = (SQL / 'schema.sql').read_text(encoding='utf-8')
        upgrade = (SQL / 'upgrade_2.sql').read_text(encoding='utf-8')
        self.assertIn(upgrade[upgrade.index('CREATE TABLE news('):upgrade.index('PRAGMA user_version')], fresh)

    def test_backup_is_a_readable_copy(self):
        with TemporaryDirectory() as folder:
            db = connect(':memory:')
            self.addCleanup(db.close)
            db.execute("INSERT INTO teams VALUES('1','one','One')")
            db.commit()
            copy = sqlite3.connect(str(backup(db, folder)))
            self.addCleanup(copy.close)
            self.assertEqual(copy.execute('SELECT name FROM teams').fetchone()[0], 'One')

    def test_only_english_text_is_stored(self):
        require_english('Arsenal, Kadıoğlu')
        with self.assertRaises(ValueError):
            require_english(chr(1040))
