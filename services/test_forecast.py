from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase, main, mock
import contextlib
import importlib.util
import io
import tempfile

from services.forecast import brief, prediction
from services.match_data.analysis import expected_lineup
from services.match_data.clubs import find_club
from services.match_data.positions import lineup_roles
from services.match_data.source import ROOT, SourceError
from services.model import backtest
from services.model.backtest import ranked_error
from services.model.formations import Effect
from services.model.morale import MoraleError
from services.model.verdict import choose
from services.team_docs import __main__ as team_docs
from services.test_match_data import REGULARS, lineup, status


class ExpectedLineups(TestCase):
    def test_places_players_and_replacements_are_counted(self):
        past = [lineup(REGULARS)] * 6
        started = lineup_roles(lineup(['new'] + REGULARS[1:]))
        row = backtest.judge_expected(expected_lineup(past, {}, set()), started, set(REGULARS))
        self.assertEqual(row, (10, 10, 0, 0, 0))
        short = backtest.judge_expected(expected_lineup(past, {}, {'p0'}), started, set(REGULARS))
        self.assertEqual(short, (10, 10, 0, 0, 1))

    def test_club_outside_the_league_is_told_instead_of_crashing(self):
        with mock.patch.object(backtest, 'league_history', return_value=[]), mock.patch('builtins.print') as shown:
            backtest.check_lineups(['hull-city'])
        self.assertIn('did not play in the Premier League', shown.call_args[0][0])

    def test_starting_defence_follows_the_row(self):
        expected = expected_lineup([lineup(REGULARS)] * 6, {}, set())
        self.assertEqual([player.player_id for player in brief.starting_defence(expected)], ['p1', 'p2', 'p3', 'p4'])
        by_lines = expected_lineup([lineup(REGULARS)] * 6, {}, set(), by_place=False)
        self.assertEqual({player.position for player in brief.starting_defence(by_lines)}, {'DF'})


class Brief(TestCase):
    def test_started_match_gets_no_forecast(self):
        home, away = find_club('newcastle-united'), find_club('manchester-city')
        started = mock.Mock(finished=False, home_id=home.id, away_id=away.id, kickoff=datetime.now(timezone.utc) - timedelta(hours=1))
        later = mock.Mock(finished=False, home_id=home.id, away_id=away.id, kickoff=datetime.now(timezone.utc) + timedelta(days=9))
        with mock.patch.object(prediction, 'team_matches', return_value=[started]):
            with self.assertRaisesRegex(SystemExit, 'already started at'):
                prediction.find_fixture(home, away)
        with mock.patch.object(prediction, 'team_matches', return_value=[started, later]):
            self.assertIs(prediction.find_fixture(home, away), later)

    def test_agent_rules_out_one_known_player(self):
        statuses = [{'1': status('Haaland')}, {'2': status('Burn'), '3': status('Doku')}]
        prediction.rule_out(statuses, ['haaland'])
        self.assertTrue(statuses[0]['1'].is_out)
        self.assertFalse(statuses[1]['2'].is_out)
        with self.assertRaisesRegex(SystemExit, 'Burn, Doku, Haaland'):
            prediction.rule_out(statuses, ['Halland'])

    def test_skipped_lineup_step_is_not_called_usual(self):
        team = mock.Mock(club=find_club('newcastle-united'))
        self.assertIn('not compared', prediction.lineup_reason(team, None))
        self.assertIn('as usual', prediction.lineup_reason(team, 0.0))

    def test_verdict_has_no_percentages(self):
        home, away = find_club('newcastle-united'), find_club('manchester-city')
        text = brief.verdict_text(choose(1.3, 1.9), home, away)
        self.assertNotIn('%', text)
        for expected in ('winner Manchester City', 'Score: 1:2', '3 goals, over 2.5'):
            self.assertIn(expected, text)
        self.assertIn('draw', brief.verdict_text(choose(0.6, 0.6), home, away))

    def test_formation_reason_explains_missing_effect(self):
        self.assertIn('same formations', prediction.formation_reason(('4-4-2', '4-4-2'), None, 0.0))
        self.assertIn('no such', prediction.formation_reason(('4-4-2', '9-0-1'), None, 0.0))
        for pair in (('', ''), ('4-4-2', '')):
            self.assertIn('provides no formation', prediction.formation_reason(pair, None, 0.0))
        self.assertIn('+0.21', prediction.formation_reason(('4-2-3-1', '4-3-3'), Effect(132, []), 0.21))

    def test_lineup_is_expected_until_it_is_published(self):
        past = [lineup(REGULARS)] * 6
        expected = prediction.choose_lineup(lineup([]), past, past, {}, set())
        official = prediction.choose_lineup(lineup(['new'] + REGULARS[1:]), past, past, {}, set())
        self.assertEqual((expected.is_official, official.is_official), (False, True))
        team = mock.Mock(league_lineups=past, statuses={}, lineup=expected)
        self.assertIn('Expected', brief.lineup_text(team))
        team.lineup = official
        self.assertIn('missing today: p0', brief.lineup_text(team))

    def test_missing_formation_is_taken_from_the_last_league_match(self):
        past = [lineup(REGULARS)] * 6
        announced = lineup(REGULARS)
        announced.formation = ''
        for player in announced.starters:
            player.position = '—'
        chosen = prediction.choose_lineup(announced, past, past, {}, set())
        self.assertEqual((chosen.formation, chosen.is_formation_known, chosen.is_official), ('4-2-3-1', False, True))
        self.assertEqual([player.position for player in chosen.starters], [player.position for player in past[0].starters])

    def test_broken_morale_file_does_not_stop_the_forecast(self):
        with mock.patch.object(brief, 'load', side_effect=MoraleError('broken')):
            self.assertIn('contains errors', brief.morale_text(mock.Mock(club=find_club('hull-city'))))

    def test_teams_that_never_met(self):
        team = mock.Mock(club=find_club('newcastle-united'))
        with mock.patch.object(brief, 'finished_matches', return_value=[]):
            self.assertIn('did not meet', brief.head_to_head_text(team, mock.Mock(club=find_club('hull-city'))))

    def test_ranked_error_prefers_near_misses(self):
        self.assertEqual(ranked_error([1, 0, 0], 0), 0)
        self.assertLess(ranked_error([0, 1, 0], 0), ranked_error([0, 0, 1], 0))


class Links(TestCase):
    def test_page_without_a_path_from_the_start_is_reported(self):
        spec = importlib.util.spec_from_file_location('check_links', ROOT / 'docs' / 'check_links.py')
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'docs').mkdir()
            (root / 'AGENTS.md').write_text('[a](docs/a.md)', encoding='utf-8')
            (root / 'docs' / 'a.md').write_text('# A', encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(checker.main(root), 0)
                (root / 'docs' / 'lost.md').write_text('# Lost', encoding='utf-8')
                self.assertEqual(checker.main(root), 1)
        self.assertIn('docs/lost.md: unreachable', output.getvalue())


class TeamDocs(TestCase):
    def test_failed_source_leaves_files_untouched(self):
        with tempfile.TemporaryDirectory() as folder:
            club = find_club('newcastle-united')
            target = Path(folder) / club.slug
            target.mkdir()
            (target / 'form.md').write_text('old', encoding='utf-8')
            (target / 'README.md').write_text('analysis', encoding='utf-8')
            with mock.patch.object(team_docs, 'refresh'), mock.patch.object(team_docs, 'TEAMS', Path(folder)), mock.patch.object(team_docs, 'ROOT', Path(folder)), \
                    mock.patch.object(team_docs.seasons, 'render', return_value='new'), \
                    mock.patch.object(team_docs.ratings, 'render', return_value='new'), \
                    mock.patch.object(team_docs.tactics, 'render', return_value='new'), \
                    mock.patch.object(team_docs.head_to_head, 'render', return_value='new'), \
                    mock.patch.object(team_docs.europe, 'render', return_value='new'), \
                    mock.patch.object(team_docs.events, 'render', return_value='new'), \
                    mock.patch.object(team_docs.lineups, 'render', return_value='new'), \
                    mock.patch.object(team_docs.morale, 'render', return_value='new'), \
                    mock.patch.object(team_docs.coach, 'render', return_value='new'), \
                    mock.patch.object(team_docs.form, 'render', return_value='new'):
                with mock.patch.object(team_docs.squad, 'render', side_effect=['new', SourceError('down')]):
                    with self.assertRaisesRegex(SystemExit, 'no files changed'):
                        team_docs.main([club.slug, 'manchester-city'])
                self.assertEqual((target / 'form.md').read_text(encoding='utf-8'), 'old')
                with mock.patch.object(team_docs.squad, 'render', return_value='new'):
                    team_docs.main([club.slug, 'manchester-city'])
            self.assertIn('new', (target / 'form.md').read_text(encoding='utf-8'))
            self.assertEqual((target / 'README.md').read_text(encoding='utf-8'), 'analysis')
            draft = (Path(folder) / 'manchester-city' / 'README.md').read_text(encoding='utf-8')
            self.assertTrue(draft.startswith('# Manchester City\n'))


if __name__ == '__main__':
    main()
