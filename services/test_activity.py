"""Active and passive games, the chances page, set-piece takers, suspension risk and derbies."""
from dataclasses import replace
from datetime import timedelta
from unittest import TestCase, main

from services.match_data.clubs import CLUBS, find_club
from services.match_data.derbies import LONDON, RIVALRIES, derby_name
from services.match_data.matches import CURRENT_SEASON, league_matches
from services.match_data.squads import availability, near_ban, takers
from services.model.activity import Behaviour, activity_norms, behaviour
from services.model.events import Game, side_counts
from services.teams import chances, squad
from services.teams.structure import TEMPLATES, page_problems
from services.test_readers import AWAY, EVENTS, HOME, KICKOFF, SmallCache, fantasy, raw, sheet


def game(possession=50, home=0, away=0, score=(0, 0), **changes):
    sides = dict(possession=possession, big_chances=home), dict(possession=100 - possession, big_chances=away)
    return replace(Game('1', KICKOFF, CURRENT_SEASON, HOME.id, AWAY.id, *score, None, sides), **changes)


class Behaviours(TestCase):
    def test_kind_of_game_follows_the_ball_and_the_chances(self):
        for possession, home, away, expected in ((60, 3, 2, Behaviour('active', 'both')), (50, 2, 3, Behaviour('active', 'both')), (50, 2, 2, Behaviour('mixed')),
                                                 (50, 6, 1, Behaviour('mixed')), (58, 2, 0, Behaviour('passive', 'home')), (40, 1, 2, Behaviour('passive', 'away')),
                                                 (57, 1, 1, Behaviour('mixed')), (70, 3, 0, Behaviour('mixed'))):
            self.assertEqual(behaviour(game(possession, home, away)), expected, (possession, home, away))

    def test_score_does_not_decide_the_kind(self):
        self.assertEqual(behaviour(game(65, 1, 1, score=(3, 2))).activity, 'passive')

    def test_game_without_statistics_has_no_kind(self):
        self.assertIsNone(behaviour(game(sides=({}, {}))))
        norms = activity_norms([game(sides=({}, {})), game(65, 1, 1, (1, 0)), game(65, 1, 1, (2, 1)), game(50, 3, 3, (2, 2))])
        self.assertEqual((norms['passive'].matches, norms['passive'].goals, norms['passive'].over), (2, 2.0, 0.5))
        self.assertAlmostEqual(norms['passive'].share, 2 / 3)
        self.assertEqual((norms['mixed'].matches, norms['mixed'].goals), (0, None))

    def test_missing_chances_are_zero_only_when_the_match_is_covered(self):
        covered, silent = side_counts({'totalPass': 400, 'bigChanceMissed': 2}, {}), side_counts({'expectedGoals': 1}, {})
        self.assertEqual((covered['big_chances'], covered['saves'], covered['box_shots'], covered['xg_on_target']), (2, 0, 0, 0))
        self.assertEqual((silent['big_chances'], silent['saves'], silent['xg_on_target']), (None, None, None))
        self.assertIsNone(side_counts({'totalPass': 400, 'ontargetScoringAtt': 3}, {})['xg_on_target'])


class ChancesPage(SmallCache):
    def setUp(self):
        super().setUp()
        half = lambda club, score, first: {'id': club.id, 'name': club.name, 'score': score, 'halfTimeScore': first}
        self.save_schedules([raw('1', homeTeam=half(HOME, 2, 1), awayTeam=half(AWAY, 0, 0)),
                             raw('2', AWAY, HOME, kickoff=KICKOFF + timedelta(days=7), homeTeam=half(AWAY, 1, 1), awayTeam=half(HOME, 1, 0))])
        self.save_match('1', stats=[{'teamId': HOME.id, 'stats': {'totalPass': 600, 'possessionPercentage': 66, 'bigChanceScored': 1, 'attemptsIbox': 9, 'penAreaEntries': 31,
                                                                  'ontargetScoringAtt': 4, 'expectedGoals': 1.4, 'expectedGoalsOnTarget': 1.8, 'saves': 2}},
                                    {'teamId': AWAY.id, 'stats': {'totalPass': 300, 'possessionPercentage': 34, 'ontargetScoringAtt': 2, 'expectedGoals': 0.3,
                                                                  'expectedGoalsOnTarget': 0.2, 'saves': 2}}],
                        match_events={'homeTeam': {'goals': [{'time': '47', 'period': 'FirstHalf'}, {'time': '94', 'period': 'SecondHalf'}]}, 'awayTeam': {'goals': []}})
        self.save_match('2', match_events={'homeTeam': {'goals': []}, 'awayTeam': {'goals': [{'time': '46', 'period': 'SecondHalf'}]}})
        self.text = chances.render(HOME, KICKOFF + timedelta(days=30))

    def test_sections_and_columns_match_the_template(self):
        template = (TEMPLATES / 'chances.md').read_text(encoding='utf-8')
        for text in (self.text, chances.render(find_club('hull-city'), KICKOFF + timedelta(days=30))):
            self.assertEqual(page_problems('chances.md', template, text), [])

    def test_page_shows_who_had_the_ball_and_what_was_created(self):
        self.assertIn('| Home | 1 | 66 : 34 | 1.0 : 0.0 | 9.0 : 0.0 |', self.text)
        self.assertIn('| Season | 1 | 0 (0%) | 0 (0%) | 1 (100%) | 1 | 0 |', self.text)
        self.assertIn('| home | Chelsea | 2:0 | 1:0 | 66.0 : 34.0 | 1 : 0 | 9 : 0 | 31 : — | 2 : 2 | passive, Arsenal had the ball |'.replace('31 : —', '—'), self.text)
        self.assertIn('| away | Chelsea | 1:1 | 1:0 | — | — | — | — | — | — |', self.text)

    def test_stoppage_time_belongs_to_its_half_and_incomplete_minutes_are_left_out(self):
        self.assertIn('Matches with the minutes of all goals — 1 of 2', self.text)
        self.assertIn('| 31–45+ | 1 | 0 |', self.text)
        self.assertIn('| 46–60 | 0 | 0 |', self.text)
        self.assertIn('| 76–90+ | 1 | 0 |', self.text)

    def test_half_time_results_are_relative_to_the_team(self):
        self.assertIn('| ahead | 1 | 1-0-0 | 3.00 |', self.text)
        self.assertIn('| behind | 1 | 0-1-0 | 1.00 |', self.text)

    def test_saves_belong_to_the_goalkeeper_of_the_other_side(self):
        self.assertIn('| This team | 4.0 | 1.40 | 1.80 |', self.text)
        self.assertIn('| 2.0 | 50% |', self.text)
        self.assertIn('| Opponents | 2.0 | 0.30 | 0.20 |', self.text)


class Duties(SmallCache):
    def setUp(self):
        super().setUp()
        self.save_schedules([raw()])
        self.save_match('1', sheets={'home_team': sheet(), 'away_team': {}}, match_events=EVENTS)
        self.save_fantasy([
            fantasy('1', web_name='Second', penalties_order=2, team_join_date='2024-07-01'),
            fantasy('2', web_name='First', penalties_order=1, status='i', scout_risks=[{'property': 'suspension_risk', 'notes': 'a 1-match suspension'}]),
            fantasy('3', web_name='Gone', penalties_order=1, status='u', scout_risks=[{'property': 'suspension_risk', 'notes': 'x'}]),
            fantasy('4', web_name='Other', scout_risks=[{'property': 'loan_ineligible', 'notes': 'x'}])])

    def test_takers_and_ban_risk_come_from_the_source_without_those_who_left(self):
        statuses = availability(HOME.id)
        self.assertEqual([status.name for status in takers(statuses, 'Penalties')], ['First', 'Second'])
        self.assertEqual(takers(statuses, 'Direct free kicks'), [])
        self.assertEqual([status.name for status in near_ban(statuses)], ['First'])
        self.assertEqual(statuses['1'].joined, '2024-07-01')

    def test_squad_page_shows_takers_risk_and_the_day_of_joining(self):
        statuses = availability(HOME.id)
        self.assertIn('| Penalties | First (injured), Second |', squad.takers_table(statuses))
        self.assertIn('| Direct free kicks | — |', squad.takers_table(statuses))
        self.assertEqual((squad.joined(statuses['1']), squad.joined(statuses['4']), squad.joined(None)), ('01.07.2024', '—', '—'))
        self.assertEqual((squad.fantasy_cells(statuses['2'])[2], squad.fantasy_cells(statuses['1'])[2]), ('0 ⚠', 0))
        self.assertEqual(page_problems('squad.md', (TEMPLATES / 'squad.md').read_text(encoding='utf-8'), squad.render(HOME)), [])


class Derbies(TestCase):
    def test_order_of_the_clubs_does_not_matter(self):
        self.assertEqual(derby_name(find_club('tottenham-hotspur'), find_club('arsenal')), 'North London derby')
        self.assertEqual(derby_name(find_club('arsenal'), find_club('crystal-palace')), 'London derby')
        self.assertIsNone(derby_name(find_club('arsenal'), find_club('hull-city')))

    def test_list_names_only_present_clubs_in_a_fixed_order(self):
        slugs = {club.slug for club in CLUBS}
        self.assertLessEqual({slug for pair in RIVALRIES for slug in pair} | set(LONDON), slugs)
        self.assertEqual([pair for pair in RIVALRIES if pair != tuple(sorted(pair))], [])


class HalfTime(SmallCache):
    def test_half_time_score_is_known_only_for_finished_matches_with_both_values(self):
        side = lambda club, **changes: {'id': club.id, 'name': club.name, 'score': 1, **changes}
        self.save_schedules([raw('1', homeTeam=side(HOME, halfTimeScore=0), awayTeam=side(AWAY, halfTimeScore=1)), raw('2', homeTeam=side(HOME, halfTimeScore=0)),
                             raw('3', score=None, kickoff=KICKOFF + timedelta(days=9))])
        self.assertEqual({match.id: match.half_time for match in league_matches(CURRENT_SEASON)}, {'1': (0, 1), '2': None, '3': None})


if __name__ == '__main__':
    main()
