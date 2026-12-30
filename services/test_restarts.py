"""Regression tests for restart attribution and missing data."""
from dataclasses import replace
from datetime import datetime, timezone
from unittest import TestCase, mock

from services.match_data.matches import Match
from services.match_data.memory import forget
from services.match_data import restarts as r


NOW = datetime(2026, 9, 1, tzinfo=timezone.utc)
GAME = Match('m', NOW, 2026, 'Premier League', True, False, True, '3', '14',
             'Arsenal', 'Liverpool', 2, 1, None)
GOAL = {'type': 'goal', 'team1': '3', 'comment': 'Goal! Headed into the top right corner.',
        'timestamp': '2026-09-01 12:20:50'}
CORNER = dict(GOAL, comment='Goal! A header following a corner.')
PENALTY = dict(GOAL, team1='14', type='penalty goal')


class Classifications(TestCase):
    def test_target_corner_is_not_a_restart_and_shootout_does_not_count(self):
        counts = r.goal_counts(GAME, [GOAL, CORNER, PENALTY,
                                     dict(PENALTY, type='penalty shootout scored'),
                                     dict(GOAL, comment='¡Gooooool!'),
                                     dict(CORNER, type='VAR cancelled goal')])
        self.assertEqual(counts['3'], {'corner': 1, 'other': 1})
        self.assertEqual(counts['14'], {'penalty': 1})

    def test_own_goal_belongs_to_opposite_side(self):
        own = dict(GOAL, team2='14', type='own goal', comment='Own Goal by the home defender.')
        self.assertEqual(r.goal_counts(GAME, [GOAL, CORNER, own])['14'], {'own': 1})

    def test_direct_indirect_and_unknown_restart(self):
        fk = dict(GOAL, comment='Goal! A shot from a free kick.')
        generic = dict(GOAL, comment='Goal! A header following a set piece situation.')
        won = dict(GOAL, type='free kick won', timestamp='2026-09-01 12:20:01')
        rows = [fk, won, dict(generic, comment='¡Gooooool!'), generic, PENALTY]
        self.assertEqual(r.goal_counts(GAME, rows)['3'], {'direct': 1, 'indirect': 1})
        for preceding in [dict(won, team1='14'), dict(won, timestamp='2026-09-01 12:12:00'),
                          dict(won, type='penalty saved')]:
            self.assertEqual(r.goal_counts(GAME, [fk, preceding, generic, PENALTY])['3']['unknown'], 1)

    def test_partial_commentary_cannot_create_zero(self):
        self.assertFalse(r.goal_counts(GAME, [GOAL, CORNER]))
        page = {'pagination': {'_next': 'p2'}, 'data': [GOAL, CORNER, PENALTY]}
        self.assertEqual(r.commentary(GAME, mock.Mock(side_effect=[page, None])), [])

    def test_use_team_totals_not_empty_detailed_metrics(self):
        stats = {'yellowCard': 0, 'redCard': 0, 'totalYelCard': 2, 'totalRedCard': 1,
                 'wonCorners': 6, 'cornerTaken': 5, 'attCorner': 10, 'attFreekickGoal': 1}
        record = dict(zip(r.FIELDS, r.side_record(GAME, '3', 2, stats, {}, None)))
        self.assertEqual((record['yellow'], record['red'], record['corners'], record['corners_taken']),
                         (2, 1, 6, 5))
        self.assertIsNone(record['corner_goals'])
        self.assertIsNone(record['free_kick_goals'])
        self.assertEqual(record['direct_fk_goals'], 1)

    def test_missing_corner_count_is_zero_only_when_the_opponent_has_one(self):
        covered, silent = {'3': {'totalPass': 400}, '14': {'cornerTaken': 8, 'wonCorners': 8}}, {'3': {'totalPass': 400}, '14': {}}
        r.with_zeros(covered, ('3', '14'))
        r.with_zeros(silent, ('3', '14'))
        self.assertEqual((covered['3']['cornerTaken'], covered['3']['wonCorners']), (0, 0))
        self.assertNotIn('cornerTaken', silent['3'])

    def test_card_points_follow_bookmaker_rules(self):
        def points(*types):
            events = {'cards': [{'type': name} for name in types], 'subs': [{}]}
            return dict(zip(r.FIELDS, r.side_record(GAME, '3', 2, {}, events, None)))['card_points']
        self.assertEqual(points('Yellow', 'Yellow'), 2)
        self.assertEqual(points('Yellow', 'SecondYellow'), 3)
        self.assertEqual(points('StraightRed'), 2)
        self.assertEqual(points(), 0)

    def test_empty_events_and_empty_stats_do_not_indicate_coverage(self):
        rows = r.extract(replace(GAME, home_goals=0, away_goals=0), mock.Mock(side_effect=[[], {'homeTeam': {'cards': []}}, None]))
        self.assertTrue(all(value is None for row in rows for value in row[2:-1]))


class MatchCounts(TestCase):
    def setUp(self):
        self.addCleanup(forget)
        forget()

    def test_leap_day(self):
        start, _ = r.window(datetime(2024, 2, 29))
        self.assertEqual(start.isoformat(), '2022-02-28T00:00:00+00:00')

    def test_counts_of_both_sides_from_one_match(self):
        stats = [{'teamId': '3', 'stats': {'wonCorners': 5}}, {'teamId': '14', 'stats': {'wonCorners': 4}}]
        page = {'data': [GOAL, CORNER, PENALTY], 'pagination': {}}
        read = mock.Mock(side_effect=[stats, {}, page])
        with mock.patch.object(r, 'extract', side_effect=lambda match, _, real=r.extract: real(match, read)):
            counts = r.match_counts(GAME)
            self.assertEqual(r.match_counts(GAME), counts)
        self.assertEqual(read.call_count, 3)
        self.assertEqual((counts['3']['corners'], counts['14']['corners']), (5, 4))
        self.assertEqual((counts['3']['corner_goals'], counts['14']['penalty_goals']), (1, 1))
        self.assertIsNone(counts['3']['yellow_events'])

    def test_unfinished_match_and_two_clubs_outside_the_league_give_nothing(self):
        with mock.patch.object(r, 'extract', side_effect=AssertionError('read')):
            self.assertEqual(r.match_counts(replace(GAME, id='later', finished=False)), {})
            self.assertEqual(r.match_counts(replace(GAME, home_id='900', away_id='901')), {})
