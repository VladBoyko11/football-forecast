"""Regression tests for two-year restart attribution and missing data."""
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
import sqlite3
from unittest import TestCase, mock

from services.match_data.matches import Match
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
        with mock.patch.object(r, 'feed', side_effect=[page, None]):
            self.assertEqual(r.commentary(GAME, False), [])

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
        with mock.patch.object(r, 'feed', side_effect=[[], {'homeTeam': {'cards': []}}, None]):
            rows = r.extract(replace(GAME, home_goals=0, away_goals=0))
        self.assertTrue(all(value is None for row in rows for value in row[2:-1]))


class TwoYearHistory(TestCase):
    def test_leap_day(self):
        start, _ = r.window(datetime(2024, 2, 29))
        self.assertEqual(start.isoformat(), '2022-02-28T00:00:00+00:00')

    def test_idempotent_transaction_venue_coverage_and_cutoff(self):
        with closing(sqlite3.connect(':memory:')) as db, db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('CREATE TABLE teams (id TEXT PRIMARY KEY)')
            db.executemany('INSERT INTO teams VALUES (?)', [('3',), ('14',)])
            db.execute('CREATE TABLE matches (id TEXT PRIMARY KEY,kickoff,competition,is_league,'
                       'is_neutral,home_id,finished)')
            games = [GAME, replace(GAME, id='old', kickoff=NOW.replace(year=2024))]
            for game in games:
                db.execute('INSERT INTO matches VALUES (?,?,?,?,?,?,?)',
                           (game.id, game.kickoff.isoformat(), game.competition, 1, 0, game.home_id, 1))
            stats = [{'teamId': '3', 'stats': {'wonCorners': 5}},
                     {'teamId': '14', 'stats': {'wonCorners': 4}}]
            page = {'data': [GOAL, CORNER, PENALTY], 'pagination': {}}
            with mock.patch.object(r, 'feed', side_effect=[stats, {}, page] * 4):
                r.populate(db, games)
                r.populate(db, games)
            self.assertTrue(db.in_transaction)
            self.assertEqual(db.execute('SELECT count(*) FROM restarts').fetchone()[0], 4)
            self.assertEqual(r.summary(db, '3', NOW)[0], 1)
            end = NOW.replace(day=2)
            total, metrics = r.summary(db, '3', end)
            self.assertEqual(total, 1)
            self.assertEqual(metrics['Yellow cards'], (None, 0))
            self.assertEqual(metrics['Corner goals for'], (1, 1))
            self.assertEqual(metrics['Penalty goals against'], (1, 1))
            self.assertEqual(metrics['Both teams, corners won'], (9, 1))
            self.assertIn('1/1', r.markdown(db, '3', end))
            self.assertEqual(db.execute("SELECT venue FROM restart_sides WHERE team_id='14'").fetchone()[0],
                             'away')
