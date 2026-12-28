"""Pre-match isolation, the analyst's note, frozen runs and their review."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase, mock
import json

from services.database import connect
from services.forecast import local, review
from services.match_data import restarts
from services.match_data.clubs import find_club
from services.match_data.matches import CURRENT_SEASON, Match
from services.match_data.source import SourceError
from services.model.events import load_games
from services.test_events import season

UTC = timezone.utc
NOW = datetime(CURRENT_SEASON, 11, 2, 12, tzinfo=UTC)
CLUBS = find_club('arsenal'), find_club('chelsea')
FIXTURE = Match('91', NOW + timedelta(hours=2), CURRENT_SEASON, 'Premier League', True, False, False,
                '3', '8', 'Arsenal', 'Chelsea', None, None, None)
NOTE = dict(fixture_id=FIXTURE.id, observed_at=NOW.isoformat(), tempo='cautious', confidence='high', deep_side='away',
            summary='Chelsea wait in a low block.', alternate='An early goal opens the game.',
            sources=['https://www.premierleague.com/en/news'])


class AnalystNote(TestCase):
    def test_complete_note_is_accepted(self):
        self.assertEqual(local.check_note(NOTE, FIXTURE, NOW), NOTE)
        self.assertIsNone(local.check_note(None, FIXTURE, NOW))
        self.assertIsNotNone(local.check_note(dict(NOTE, deep_side=None), FIXTURE, NOW))

    def test_wrong_match_time_language_or_source_is_refused(self):
        for change in (dict(summary=chr(1040)), dict(sources=[]), dict(sources=['https://example.org/x']), dict(fixture_id='100'),
                       dict(observed_at=FIXTURE.kickoff.isoformat()), dict(tempo='wild'), dict(confidence='sure'),
                       dict(deep_side='Chelsea'), dict(means=[100, 0]), dict(summary='x' * 701)):
            with self.assertRaises(ValueError):
                local.check_note({**NOTE, **change}, FIXTURE, NOW)


class MatchAnalysis(TestCase):
    def test_cautious_call_lowers_goals_and_is_explained(self):
        games = season(NOW)
        fixture = SimpleNamespace(home_id='4', away_id='5')
        calm, plain = (local.analyse(games, fixture, NOW, (1.9, 1.5), note) for note in (NOTE, None))
        self.assertEqual(plain.means, (1.9, 1.5))
        self.assertLess(sum(calm.means), sum(plain.means))
        self.assertGreater(calm.events['corners_taken'].home / calm.events['corners_taken'].away,
                           plain.events['corners_taken'].home / plain.events['corners_taken'].away)
        self.assertIn('No clear tempo yet', local.character_text(plain, None, CLUBS))
        text = local.character_text(calm, NOTE, CLUBS)
        self.assertIn('Chelsea should sit deep', text)
        self.assertIn('1.90 : 1.50', text)

    def test_value_that_rests_on_the_call_is_marked(self):
        games, fixture = season(NOW), SimpleNamespace(home_id='4', away_id='5')
        calm, plain = (local.analyse(games, fixture, NOW, (1.9, 1.5), note).pricer for note in (NOTE, None))
        chances = [pricer.chances('total_goals', 'under', 2.5)[0] for pricer in (calm, plain)]
        fair = sum(chances) / 2
        book = dict(source='https://betkings.com.ua/x', captured_at=NOW.isoformat(), kickoff_clock=None, quotes=[
            dict(market='total_goals', selection='under', line=2.5, odds=1.03 / fair),
            dict(market='total_goals', selection='over', line=2.5, odds=1.03 / (1 - fair))])
        self.assertIn('rests on the analyst', local.choose_bet(book, FIXTURE, CLUBS, calm, NOW, (1, 1), plain)[1])
        self.assertNotIn('rests on the analyst', local.choose_bet(book, FIXTURE, CLUBS, calm, NOW, (1, 1))[1])

    def test_report_without_prices_still_shows_leanings(self):
        analysis = local.analyse(season(NOW), SimpleNamespace(home_id='1', away_id='2'), NOW, (1.9, 1.5))
        ranked, text, problem = local.choose_bet(None, FIXTURE, CLUBS, analysis.pricer, NOW, (2, 1))
        self.assertEqual(ranked, [])
        self.assertIn('No bet named', text)
        self.assertIn('Arsenal corners: over', local.leaning_text(analysis, CLUBS))


class SqlForecast(TestCase):
    def setUp(self):
        self.db = connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute(restarts.SCHEMA)
        self.db.executemany('INSERT INTO teams VALUES(?,?,?)', [(c.id, c.slug, c.name) for c in CLUBS])
        self.db.execute('INSERT INTO matches VALUES(' + ','.join('?' for _ in vars(FIXTURE)) + ')',
                        tuple(dict(vars(FIXTURE), kickoff=FIXTURE.kickoff.isoformat()).values()))
        self.db.commit()

    def finish(self, home_goals=2, away_goals=0):
        self.db.execute('UPDATE matches SET finished=1,home_goals=?,away_goals=?', (home_goals, away_goals))

    def test_unknown_counts_differ_from_zero(self):
        self.finish()
        self.db.execute('INSERT INTO restarts(match_id,team_id,card_points,commentary_checked) VALUES(?,?,0,0)', ('91', '3'))
        self.db.execute('INSERT INTO match_stats VALUES(?,?,?)', ('91', '3', json.dumps({'totalPass': 400, 'totalScoringAtt': 9})))
        game, = load_games(self.db, FIXTURE.kickoff + timedelta(days=1))
        self.assertEqual(game.sides[0]['card_points'], 0)
        self.assertEqual(game.sides[0]['shots_on_target'], 0)
        self.assertIsNone(game.sides[1]['card_points'])
        self.assertIsNone(game.total('card_points'))
        self.assertEqual(load_games(self.db, FIXTURE.kickoff), [])

    def test_live_failure_stops_before_output(self):
        with mock.patch.object(local, 'sync', side_effect=SourceError('offline')):
            with self.assertRaises(SourceError):
                local.run(self.db, CLUBS)
        with self.assertRaises(ValueError):
            local.replay(self.db, 1)

    def test_kickoff_lock_and_exact_replay(self):
        with self.assertRaises(ValueError):
            local.upcoming(self.db, CLUBS, FIXTURE.kickoff)
        with mock.patch.object(local, 'utcnow', return_value=NOW):
            run_id = local.record(self.db, FIXTURE, {'observed_at': NOW.isoformat()}, 'Saved original')
        with mock.patch.object(local, 'utcnow', return_value=FIXTURE.kickoff):
            with self.assertRaises(ValueError):
                local.record(self.db, FIXTURE, {'observed_at': NOW.isoformat()}, 'Changed')
            self.assertEqual(local.replay(self.db, run_id), 'Saved original')

    def test_review_settles_the_last_run_only(self):
        def evidence(odds):
            return {'observed_at': NOW.isoformat(), 'verdict': dict(result='home', home_goals=2, away_goals=1),
                    'character': dict(tempo='cautious'),
                    'pick': dict(market='total_goals', selection='under', line=2.5, odds=odds)}
        with mock.patch.object(local, 'utcnow', return_value=NOW):
            for odds in (1.5, 2.1):
                local.record(self.db, FIXTURE, evidence(odds), 'Report')
        self.finish()
        run, = review.last_runs(self.db)
        game, = load_games(self.db, FIXTURE.kickoff + timedelta(days=1))
        found = review.review(run, game, [game])
        self.assertTrue(found['result'])
        self.assertFalse(found['total'])
        self.assertTrue(found['won'])
        self.assertAlmostEqual(found['profit'], 1.1)
        self.assertIsNone(found['real_tempo'])
