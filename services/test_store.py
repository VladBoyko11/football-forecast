"""Reading, refreshing and saving team data in a small database file."""
from contextlib import closing, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import io
import json

from services.database import connect, migrate
from services.database.texts import save_tactic, save_text
from services.match_data import source, store
from services.match_data.clubs import find_club
from services.match_data.coaches import current_coach, match_sides
from services.match_data.matches import CURRENT_SEASON, all_match_stats, league_matches, standing, team_matches
from services.match_data.source import SourceError
from services.match_data.squads import all_match_rows, match_lineup, team_lineups
from services.tactics import __main__ as tactics
from services.teams import __main__ as teams
from services.test_database import TACTIC
from services.test_match_data import raw_match

HOME, AWAY = find_club('arsenal'), find_club('chelsea')
KICKOFF = datetime(CURRENT_SEASON, 9, 5, 14, tzinfo=timezone.utc)
PLAYERS = [f'p{index}' for index in range(11)]
SHAPE = [PLAYERS[:1], PLAYERS[1:5], PLAYERS[5:8], PLAYERS[8:]]


def sheet(coach='77'):
    """A raw team sheet: eleven starters in a 4-3-3 and two substitutes."""
    names = [*PLAYERS, 's1', 's2']
    return {'formation': {'formation': '4-3-3', 'lineup': SHAPE}, 'managers': [{'id': coach, 'type': 'Manager', 'firstName': 'A', 'lastName': 'Coach'}],
            'players': [{'id': name, 'firstName': 'Player', 'lastName': name, 'position': 'Substitute' if name[0] == 's' else 'Midfielder',
                         'subPosition': 'Forward'} for name in names]}


EVENTS = {'goals': [{'playerId': 's1', 'assistPlayerId': 'p5', 'goalType': 'Goal'}], 'cards': [],
          'subs': [{'playerOnId': 's1', 'playerOffId': 'p9', 'time': '60'}]}


class SmallDatabase(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'football.db'
        with closing(connect(self.path)) as db, db:
            self.match = raw_match(matchId='1', kickoff=f'{KICKOFF:%Y-%m-%d %H:%M:%S}', season=str(CURRENT_SEASON),
                                   homeTeam={'id': HOME.id, 'name': HOME.name, 'score': 2}, awayTeam={'id': AWAY.id, 'name': AWAY.name, 'score': 0})
            migrate.fixtures(db, [self.match])
            migrate.lineup_data(db, self.match, HOME.id, sheet(), EVENTS)
            db.execute('INSERT INTO match_stats VALUES(?,?,?)', ('1', HOME.id, '{"expectedGoals": 1.5}'))
            db.execute("INSERT INTO standings VALUES(?,?,'overall',1,1,1,0,0,2,0,3)", (CURRENT_SEASON, HOME.id))
            db.execute('INSERT INTO coaches VALUES(?,?,?,?,?)', (HOME.id, '77', 'A Coach', '2025-07-01', '1980-01-01'))
            save_text(db, HOME, 'profile', '# Arsenal\n\n## Form\n\nGood.\n\n### Details\n\nMore.\n\n## Absences\n\nNone.', KICKOFF.date())
            save_tactic(db, TACTIC)
        previous = store.use(self.path)
        self.addCleanup(store.use, previous)
        for patch in (mock.patch.object(source, 'download', side_effect=SourceError('network used')),
                      mock.patch.object(source, 'CACHE', Path(folder.name) / 'cache')):
            patch.start()
            self.addCleanup(patch.stop)

    def printed(self, module, *arguments):
        with redirect_stdout(io.StringIO()) as output:
            module.main(list(arguments))
        return output.getvalue().strip()


class Readers(SmallDatabase):
    def test_post_match_refresh_rechecks_all_schedules_before_import(self):
        with mock.patch.object(teams, 'connect', return_value=connect(':memory:')), \
                mock.patch('services.match_data.matches.fetch', return_value={'data': [], 'pagination': {}}) as fetch, \
                mock.patch.object(teams, 'sync') as sync:
            self.printed(teams, '--refresh', HOME.slug, AWAY.slug, '--fresh-schedule')
        self.assertEqual(fetch.call_count, 3)
        for call, query in zip(fetch.call_args_list, ('competition=8', f'team={HOME.id}', f'team={AWAY.id}')):
            self.assertIn(query, call.args[0])
            self.assertEqual(call.kwargs['max_age'], 0)
        self.assertEqual(sync.call_args.kwargs['clubs'], [HOME, AWAY])

    def test_match_table_and_coach_come_from_the_database(self):
        match, = team_matches(HOME.id, CURRENT_SEASON)
        self.assertEqual((match.kickoff, match.home, match.home_goals, match.is_league), (self.match.kickoff, 'Arsenal', 2, self.match.is_league))
        self.assertEqual(standing(HOME.id, CURRENT_SEASON)['overall']['goals_for'], 2)
        self.assertIsNone(standing(AWAY.id, CURRENT_SEASON))
        self.assertEqual(current_coach(HOME).id, '77')
        self.assertIsNone(current_coach(AWAY))

    def test_side_without_statistics_is_absent_not_zero(self):
        self.assertEqual(all_match_stats([self.match])['1'], {'home': {'expectedGoals': 1.5}})

    def test_lineup_keeps_order_minutes_goals_and_bench(self):
        lineup = match_lineup(self.match, HOME.id)
        self.assertEqual([player.player_id for player in lineup.starters], PLAYERS)
        self.assertEqual({player.player_id: player.minutes for player in lineup.starters}['p9'], 60)
        substitute, = lineup.substitutes
        self.assertEqual((substitute.player_id, substitute.minutes, substitute.goals), ('s1', 30, 1))
        self.assertEqual(lineup.bench, {'s1', 's2'})
        self.assertFalse(team_lineups([self.match], AWAY.id)[0].is_published)
        self.assertEqual(all_match_rows([self.match]), [[('4-3-3', SHAPE), ('', [])]])
        self.assertEqual(match_sides([self.match]), [{'home': ('77', 'A Coach', '4-3-3'), 'away': ('', '', '')}])

    def test_seasons_known_only_from_careers_stay_out_of_the_league(self):
        with closing(connect(self.path)) as db, db:
            db.execute('UPDATE matches SET season=2013,is_league=1')
        store.forget()
        self.assertEqual(league_matches(2013), [])
        self.assertEqual(len(team_matches(HOME.id, 2013)), 1)

    def test_other_version_is_explained(self):
        with closing(connect(self.path)) as db:
            db.execute('PRAGMA user_version=2')
        store.use(self.path)
        with self.assertRaisesRegex(SourceError, 'another version'):
            team_matches(HOME.id, CURRENT_SEASON)

    def test_missing_database_is_explained(self):
        store.use(self.path.with_name('absent.db'))
        with self.assertRaisesRegex(SourceError, 'services.database --live'):
            team_matches(HOME.id, CURRENT_SEASON)


class Commands(SmallDatabase):
    def test_page_section_and_link_are_read_offline(self):
        self.assertTrue(self.printed(teams, 'arsenal').startswith('# Arsenal'))
        for arguments in (('arsenal', 'profile#form'), ('team:arsenal/profile#form',)):
            self.assertEqual(self.printed(teams, *arguments), '## Form\n\nGood.\n\n### Details\n\nMore.')
        self.assertIn('Defends deep.', self.printed(tactics, 'tactics:low-block'))
        self.assertEqual(self.printed(tactics, 'low-block#strengths'), '## Strengths\n\n- No space')

    def test_unknown_names_list_the_valid_ones(self):
        for module, arguments, expected in ((teams, ('arsenal', 'shape'), 'Pages: profile, form'), (teams, ('arsenal', 'profile#goals'), 'Sections: arsenal, form'),
                                            (tactics, ('park-the-bus',), 'Styles: low-block')):
            with self.assertRaisesRegex(SystemExit, expected):
                self.printed(module, *arguments)

    def save(self, kind, content):
        path = self.path.with_name('draft')
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding='utf-8')
        with mock.patch.object(teams, 'connect', lambda: connect(self.path)), \
                mock.patch.object(teams, 'export', lambda db: None), mock.patch.object(teams, 'refresh'):
            self.printed(teams, '--save', 'arsenal', kind, str(path))

    def test_text_with_errors_is_not_stored(self):
        for kind, content, error in (('profile', '# Arsenal\n\n## Form\n', 'missing sections'), ('morale', {'news': []}, 'correct the morale'),
                                     ('coach', {'career': []}, 'career'), ('coach', '{', 'not valid JSON'), ('diary', 'x', 'Unknown text')):
            with self.assertRaisesRegex((SystemExit, ValueError), error):
                self.save(kind, content)
        self.assertEqual(len(store.rows('SELECT * FROM team_texts')), 1)

    def test_broken_reference_is_not_stored(self):
        for reference in ('team:arsenal/profile#nowhere', 'team:arsenal/shape', 'tactics:park-the-bus'):
            with mock.patch.object(teams, 'profile_problems', return_value=[]), self.assertRaisesRegex(SystemExit, reference):
                self.save('profile', f'# Arsenal\n\n[Text]({reference})')
        with mock.patch.object(teams, 'profile_problems', return_value=[]):
            self.save('profile', '# Arsenal\n\n[Text](team:arsenal/profile#new)\n\n## New\n\n[Block](tactics:low-block)')

    def test_saved_coach_is_reported_even_when_the_refresh_fails(self):
        path = self.path.with_name('coach.json')
        path.write_text(json.dumps(dict(updated='2026-12-20', coach='A Coach', coach_id='77', conclusion='x', style=[], career=[])), encoding='utf-8')
        with mock.patch.object(teams, 'connect', lambda: connect(self.path)), mock.patch.object(teams, 'export'), mock.patch.object(teams, 'check'), \
                mock.patch.object(teams, 'refresh', side_effect=SourceError('down')):
            printed = self.printed(teams, '--save', 'arsenal', 'coach', str(path))
        self.assertIn('coach saved', printed)
        self.assertIn('later: down', printed)
        self.assertEqual(store.team_text(HOME.id, 'coach')['coach_id'], '77')

    def test_new_text_becomes_current_and_the_old_one_is_kept(self):
        with mock.patch.object(teams, 'check'):
            self.save('profile', '# Arsenal\n\nRewritten.')
        self.assertIn('Rewritten', self.printed(teams, 'arsenal'))
        self.assertEqual(len(store.rows("SELECT * FROM team_texts WHERE kind='profile'")), 2)

    def test_failed_refresh_leaves_the_data_untouched(self):
        with closing(connect(self.path)) as db:
            with mock.patch.object(migrate.snapshots, 'calendar', return_value=[self.match]), \
                    mock.patch.object(migrate.snapshots, 'saved_managers', return_value=[]), \
                    mock.patch.object(migrate, 'archive', side_effect=lambda db, *rest: db.execute('DELETE FROM standings')), \
                    mock.patch.object(migrate.restarts, 'populate', side_effect=SourceError('down')):
                with self.assertRaises(SourceError):
                    migrate.synchronize(db, False, ())
            with mock.patch.object(migrate, 'import_saved') as importing:
                with self.assertRaisesRegex(SourceError, 'network used'):
                    migrate.synchronize(db, True, ())
            importing.assert_not_called()
        self.assertIsNotNone(standing(HOME.id, CURRENT_SEASON))

    def test_availability_is_recorded_only_when_it_changes(self):
        raw = dict(code=9, id=1, team_code=3, web_name='N', first_name='A', second_name='N', element_type=4, status='a', news='', news_added=None,
                   chance_of_playing_next_round=None, form='1.0', minutes=90, goals_scored=0, assists=0, expected_goals='0.1',
                   expected_assists='0.0', yellow_cards=0, bps=10)
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT INTO players VALUES('9','A N')")
            for hour, status in enumerate(('a', 'a', 'i')):
                migrate.fantasy_list(db, [{**raw, 'status': status}], (KICKOFF + timedelta(hours=hour)).isoformat())
            self.assertEqual([row['status'] for row in db.execute('SELECT status FROM availability ORDER BY observed_at')], ['a', 'i'])
            self.assertEqual(db.execute('SELECT count(*) FROM fantasy_players').fetchone()[0], 1)
