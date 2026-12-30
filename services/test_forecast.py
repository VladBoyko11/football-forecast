from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase, main, mock
import contextlib
import io
import tempfile

from services.checks import links
from services.forecast import brief, local, prediction, review, tempo
from services.match_data.analysis import expected_lineup
from services.match_data.clubs import find_club
from services.match_data.positions import lineup_roles
from services.match_data.matches import CURRENT_SEASON
from services.model.events import Game
from services.model import backtest
from services.model.backtest import ranked_error
from services.model.formations import Effect
from services.model.morale import MoraleError
from services.model.verdict import choose
from services.test_match_data import REGULARS, lineup, raw_match, status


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
        team = mock.Mock(club=find_club('arsenal'), lineup=chosen, league_lineups=past, statuses={})
        self.assertIn('formation pending', brief.lineup_text(team))
        with mock.patch.object(local, 'stored_text', return_value=None):
            summary = local.team_summary(team, datetime.now(timezone.utc))
            rated = local.team_summary(team, datetime.now(timezone.utc), [mock.Mock(player_id='p1', estimate=7.0, reliability='high'),
                                                                          mock.Mock(player_id='p2', estimate=6.4, reliability='low')])
        self.assertIn('formation pending (forecast uses 4-2-3-1)', local.team_text(summary))
        self.assertNotIn('Average rating', local.team_text(summary))
        self.assertIn('there is no review for this match', local.team_text(summary))
        self.assertEqual(rated['ratings'][:2], [dict(name='p0', rating=None, reliability=None), dict(name='p1', rating=7.0, reliability='high')])
        self.assertIn('Average rating of the starters today 6.7, known for 2 of 11', local.team_text(rated))

    def test_review_saved_after_midnight_in_kyiv_is_shown(self):
        past = [lineup(REGULARS)] * 6
        team = mock.Mock(club=find_club('arsenal'), statuses={}, lineup=prediction.choose_lineup(lineup([]), past, past, {}, set()))
        cutoff = datetime(2026, 12, 29, 22, 30, tzinfo=timezone.utc)
        for updated, is_shown in (('2026-12-30', True), ('2026-12-31', False)):
            with mock.patch.object(local, 'stored_text', return_value=dict(updated=updated, conclusion='Good', news=[])):
                self.assertEqual('morale' in local.team_summary(team, cutoff), is_shown, updated)

    def test_run_freezes_the_whole_review_and_an_old_one_is_not_used(self):
        past = [lineup(REGULARS)] * 6
        team = mock.Mock(club=find_club('arsenal'), statuses={}, lineup=prediction.choose_lineup(lineup([]), past, past, {}, set()))
        stories = [dict(date=f'2026-12-2{day}', title=f'Story {day}', url=f'https://www.skysports.com/{day}', impact=1) for day in range(1, 6)]
        review = dict(updated='2026-12-26', conclusion='Good mood', news=stories)
        for day, is_used in ((29, True), (31, True), (34, False)):
            with mock.patch.object(local, 'stored_text', side_effect=lambda club, kind: review if kind == 'morale' else None):
                summary = local.team_summary(team, datetime(2026, 12, 1, 12, tzinfo=timezone.utc) + timedelta(days=day - 1))
            self.assertEqual(summary.get('review'), review if is_used else None)
            self.assertEqual([item['title'] for item in summary['news']], ['Story 5', 'Story 4', 'Story 3'] if is_used else [])
            self.assertIn('Good mood' if is_used else 'older than 7 days', local.team_text(summary))

    def test_broken_morale_file_does_not_stop_the_forecast(self):
        with mock.patch.object(brief, 'load', side_effect=MoraleError('broken')):
            self.assertIn('contains errors', brief.morale_text(mock.Mock(club=find_club('hull-city'))))

    def test_teams_that_never_met(self):
        with mock.patch.object(brief, 'finished_matches', return_value=[]), mock.patch.object(brief, 'lacks_league_season', return_value=True):
            self.assertRegex(brief.head_to_head_text(find_club('coventry-city'), find_club('hull-city')), 'has no meetings .* since 2021/22. League meetings of 2023/24 are missing')
        with mock.patch.object(brief, 'finished_matches', return_value=[]), mock.patch.object(brief, 'lacks_league_season', return_value=False):
            self.assertIn('has no meetings', brief.head_to_head_text(find_club('newcastle-united'), find_club('hull-city')))

    def test_ranked_error_prefers_near_misses(self):
        self.assertEqual(ranked_error([1, 0, 0], 0), 0)
        self.assertLess(ranked_error([0, 1, 0], 0), ranked_error([0, 0, 1], 0))


class TacticalFit(TestCase):
    def setUp(self):
        self.home, self.away = find_club('manchester-city'), find_club('arsenal')
        self.match = replace(raw_match(), is_league=True, season=CURRENT_SEASON, away_id=self.away.id,
                             away=self.away.name, home_goals=3, away_goals=1)
        self.reverse = replace(self.match, id='2', home_id=self.away.id, away_id=self.home.id,
                               home=self.away.name, away=self.home.name, home_goals=0, away_goals=0)
        self.fixture = replace(self.match, id='3', finished=False, kickoff=self.match.kickoff + timedelta(days=5))
        self.game = Game(self.match.id, self.match.kickoff, CURRENT_SEASON, self.home.id, self.away.id,
                         3, 1, None, ({'possession': 60, 'big_chances': 2, 'box_shots': 9, 'box_entries': 30}, {'possession': 40, 'big_chances': 1, 'box_shots': 4, 'box_entries': 12}))

    def team(self, club, starters=None):
        past = [lineup(REGULARS), lineup(['new'] + REGULARS[1:])]
        selection = prediction.choose_lineup(starters or lineup([]), past, past, {}, set())
        return prediction.TeamView(club, [self.match, self.reverse], {}, past, {}, set(), selection, lineup([]))

    def test_results_are_team_relative_and_lineups_join_by_match_id(self):
        home, away = self.team(self.home), self.team(self.away, lineup(REGULARS))
        with mock.patch.object(tempo, 'standing', return_value=None), mock.patch.object(tempo, 'real_tempo', return_value=(1.2, 'open')):
            text = tempo.report(self.fixture, [home, away], [self.game])
        self.assertIn('Expected lineup, 4-2-3-1, 11 starters', text)
        self.assertIn('Official lineup, 4-2-3-1, 11 starters', text)
        self.assertIn('home | W | 3:1 | 1.20 open | 60.0 : 40.0 | 2 : 1 | 9 : 4 | 30 : 12 | passive, Manchester City had the ball | 4-2-3-1 | 10 | 10', text)
        self.assertIn('away | L | 1:3 | 1.20 open | 40.0 : 60.0 | 1 : 2 | 4 : 9 | 12 : 30 | passive, Manchester City had the ball | 4-2-3-1 | 11 | 11', text)
        self.assertIn('home | D | 0:0 | — | — | — | — | — | — | 4-2-3-1 | 10 | 10', text)
        self.assertIn('All | All | 1 | 1-0-0 | 3:1 | 3.00 | small sample | 2 | 1-1-0 | 3:1 | 2.00', text)
        self.assertIn('open | 4-2-3-1 | 1 | 0-0-1 | 1:3', text)
        self.assertIn('no data', text)
        self.assertIn('| Season | 1 | 60 : 40 | 2.0 : 1.0 | 9.0 : 4.0 | 30.0 : 12.0 |', text)
        self.assertIn('| Season | 1 | 0 (0%) | 0 (0%) | 1 (100%) | 1 | 0 |', text)
        self.assertIn('| Season | 1 | 0 (0%) | 0 (0%) | 1 (100%) | 0 | 1 |', text)
        self.assertIn('| Season, opponents in places 1–10 | 0 | — | — | — | — |', text)
        self.assertIn('p0 | goalkeeper | goalkeeper | 1 | 1', text)

    def test_unpublished_shape_or_missing_prior_lineup_leaves_roles_unknown(self):
        published = lineup(REGULARS)
        published.formation = ''
        team = self.team(self.home, published)
        team.lineups[1] = lineup([])
        with mock.patch.object(tempo, 'standing', return_value=None):
            rows = tempo.evidence(team, [])
        self.assertEqual((rows[0].shared, rows[0].same_role), (11, None))
        self.assertEqual((rows[1].shared, rows[1].same_role), (None, None))
        self.assertIn('p0 | — | goalkeeper | — | 1', tempo.player_fit(team))

    def test_tempo_cli_passes_same_absences_and_fixture_to_forecast_selection(self):
        teams = [self.team(self.home), self.team(self.away)]
        with mock.patch.object(tempo, 'upcoming', return_value=self.fixture) as upcoming, \
                mock.patch.object(tempo, 'view_teams', return_value=teams) as select, mock.patch.object(tempo, 'load_games'), \
                mock.patch.object(tempo, 'report'), mock.patch('builtins.print'):
            tempo.main([self.home.slug, self.away.slug, '--fixture-id', '3', '--without', 'p0', '--without', 'p2'])
        self.assertEqual(upcoming.call_args.args[-1], '3')
        select.assert_called_once_with(self.fixture, self.home, self.away, ['p0', 'p2'], include_stats=False)

    def test_partial_historical_lineup_cannot_establish_starter_overlap(self):
        team = self.team(self.home)
        team.lineups[0].starters = team.lineups[0].starters[:6]
        with mock.patch.object(tempo, 'standing', return_value=None):
            row = tempo.evidence(team, [])[0]
        self.assertEqual((row.shared, row.same_role), (None, None))

    def test_changed_inputs_cancel_final_call_before_saving(self):
        teams = [self.team(self.home), self.team(self.away)]
        key = prediction.lineup_key(self.fixture, teams)
        for change in ('published', 'formation', 'starters', 'absence'):
            changed = [self.team(self.home), self.team(self.away)]
            if change == 'published':
                changed[0].lineup.is_official = True
            if change == 'formation':
                changed[0].lineup.formation = '4-4-2'
            if change == 'starters':
                changed[1].lineup.starters.pop()
            if change == 'absence':
                changed[1].statuses['p1'] = status('p1', 'i')
            with mock.patch.object(local, 'refresh'), mock.patch.object(local, 'upcoming', return_value=self.fixture), \
                    mock.patch.object(local, 'refresh_lineups'), mock.patch.object(local, 'view_teams', return_value=changed), \
                    mock.patch.object(local, 'record') as record, self.assertRaisesRegex(ValueError, 'changed'):
                local.run([self.home, self.away], expected_key=key)
            record.assert_not_called()

    def test_updater_selects_only_finished_meetings_in_the_requested_direction(self):
        older = replace(self.match, id='0', kickoff=self.match.kickoff - timedelta(days=30))
        with mock.patch.object(review, 'team_matches', return_value=[older, self.match, self.reverse, self.fixture]):
            self.assertEqual(review.finished_fixture(self.home, self.away), self.match)
            self.assertEqual(review.finished_fixture(self.home, self.away, '0'), older)
            self.assertEqual(review.finished_fixture(self.home, self.away, date='2026-10-28'), self.match)
            for invalid in ('2', '3', '4'):
                with self.assertRaisesRegex(ValueError, 'No matching finished fixture'):
                    review.finished_fixture(self.home, self.away, invalid)


class Links(TestCase):
    def test_page_without_a_path_from_the_start_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'docs').mkdir()
            (root / 'AGENTS.md').write_text('[a](docs/a.md)', encoding='utf-8')
            (root / 'docs' / 'a.md').write_text('# A', encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(links.main(root), 0)
                (root / 'docs' / 'lost.md').write_text('# Lost', encoding='utf-8')
                self.assertEqual(links.main(root), 1)
        self.assertIn('docs/lost.md: unreachable', output.getvalue())


if __name__ == '__main__':
    main()
