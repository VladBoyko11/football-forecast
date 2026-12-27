from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from unittest import TestCase, main, mock
import tempfile
import urllib.error

from services.match_data import source
from services.match_data.analysis import compare_lineup, expected_lineup, player_seasons, record
from services.match_data.lineup_text import expected_text
from services.match_data.europe import campaigns
from services.match_data.matches import is_neutral, parse_match
from services.match_data.positions import (
    CENTRE_BACK, GOALKEEPER, LEFT_BACK, MIDFIELDER, formation_roles, role_fit, role_sides, shared_places)
from services.match_data.squads import Appearance, Availability, Lineup, parse_lineup

POSITIONS = ['GK'] + ['DF'] * 4 + ['MF'] * 5 + ['FW']


def raw_match(**changes):
    raw = {
        'matchId': '1', 'kickoff': '2026-10-28 19:45:00', 'kickoffTimezoneString': 'Europe/London', 'season': '2026',
        'competition': 'English League Cup', 'competitionId': '2', 'period': 'FullTime', 'resultType': 'NormalResult',
        'homeTeam': {'id': '43', 'name': 'Manchester City', 'score': 2},
        'awayTeam': {'id': '900', 'name': 'Visitors', 'score': 2},
    }
    return parse_match({**raw, **changes})


def lineup(ids, substitutes=()):
    starters = [Appearance(player, player, position, True, 90) for player, position in zip(ids, POSITIONS)]
    return Lineup('4-2-3-1', 'Coach', starters, [Appearance(player, player, position, False, 20)
                                                 for player, position in substitutes])


def status(player, code='a', chance=None):
    return Availability(player, player, 'DF', code, '', '', chance, 0.0, 0, 0, 0, 0.0, 0.0, 0)


REGULARS = [f'p{index}' for index in range(11)]
SPARE = (('spare', 'DF'),)


class Matches(TestCase):
    def test_shootout_is_a_draw_with_its_own_score(self):
        match = raw_match(homePenaltyScore=4, awayPenaltyScore=3)
        self.assertEqual((match.points('43'), match.points('900')), (1, 1))
        self.assertEqual((match.shootout('43'), match.shootout('900')), ('4:3', '3:4'))

    def test_kickoff_is_converted_from_london_time(self):
        self.assertEqual(raw_match(kickoff='2026-08-21 20:00:00').kickoff.hour, 19)
        self.assertEqual(raw_match(kickoff='2026-12-26 20:00:00').kickoff.hour, 20)

    def test_goals_follow_the_team(self):
        match = raw_match(awayTeam={'id': '900', 'name': 'Visitors', 'score': 5})
        self.assertEqual((match.goals('43'), match.goals('900')), ((2, 5), (5, 2)))

    def test_unfinished_match_has_no_score(self):
        match = raw_match(period='SecondHalf')
        self.assertFalse(match.finished)
        self.assertIsNone(match.home_goals)

    def test_warm_up_matches_are_marked(self):
        for name in ('Other Club Friendlies', 'Friendly', 'Premier League Summer Series'):
            self.assertTrue(raw_match(competition=name).is_friendly)
        self.assertFalse(raw_match().is_friendly)


    def test_final_on_another_ground_is_neutral(self):
        grounds = {'43': {'Etihad Stadium, Manchester'}}
        self.assertFalse(is_neutral(raw_match(ground='Etihad Stadium, Manchester'), grounds))
        self.assertTrue(is_neutral(raw_match(ground='Wembley Stadium, London'), grounds))
        self.assertFalse(is_neutral(raw_match(ground='Anywhere'), {}))

    def test_wembley_semi_final_when_designated_host_is_outside_premier_league(self):
        semi = raw_match(competition='English FA Cup', round='Semi-Finals', ground='Wembley Stadium, London')
        self.assertTrue(is_neutral(semi, {}))
        self.assertFalse(is_neutral(raw_match(round='Semi-Finals', ground='Coventry Building Society Arena'), {}))


def european(day, home, away, goals, stage='Round', season='2023', **changes):
    names = {'43': 'City', '900': 'Rival'}
    return raw_match(kickoff=f'{day} 20:00:00', competition='UEFA Champions League', competitionId='5', season=season,
                     round=stage, homeTeam={'id': home, 'name': names[home], 'score': goals[0]},
                     awayTeam={'id': away, 'name': names[away], 'score': goals[1]}, **changes)


class Europe(TestCase):
    def test_final_with_non_league_host_is_neutral_but_semi_final_is_not(self):
        grounds = {'43': {'Etihad Stadium, Manchester'}}
        final = european('2026-05-30', '900', '43', (1, 1), 'Final', ground='Puskás Aréna, Budapest')
        away_leg = european('2026-05-06', '900', '43', (1, 1), 'Semi-Finals', ground='Paris')
        self.assertTrue(is_neutral(final, grounds))
        self.assertFalse(is_neutral(away_leg, grounds))

    def test_two_legs_make_one_tie_decided_by_the_sum(self):
        legs = [european('2024-02-13', '900', '43', (2, 1), 'Round of 16'), european('2024-03-06', '43', '900', (3, 0), 'Round of 16')]
        run, = campaigns(legs, '43')
        self.assertEqual((len(run.ties), run.ties[0].goals('43'), run.ties[0].is_won('43')), (1, (4, 2), True))
        self.assertEqual((run.result('43'), run.ties[0].is_won('900')), ('round of 16, advanced', False))

    def test_equal_sum_is_decided_by_the_shootout(self):
        legs = [european('2024-04-09', '900', '43', (3, 3), 'Quarter-Finals'),
                european('2024-04-17', '43', '900', (1, 1), 'Quarter-Finals', homePenaltyScore=3, awayPenaltyScore=4)]
        self.assertEqual(campaigns(legs, '43')[0].result('43'), 'quarter-final')
        self.assertTrue(campaigns(legs, '43')[0].ties[0].is_won('900'))

    def test_final_names_the_winner_and_the_loser(self):
        final = [european('2024-06-01', '43', '900', (1, 0), 'Final')]
        self.assertEqual((campaigns(final, '43')[0].result('43'), campaigns(final, '43')[0].result('900')), ('winner', 'runner-up'))

    def test_first_stage_follows_the_format_of_the_season(self):
        self.assertEqual(campaigns([european('2023-09-19', '43', '900', (1, 0))], '43')[0].result('43'), 'group stage')
        self.assertEqual(campaigns([european('2024-09-19', '43', '900', (1, 0), None, '2024')], '43')[0].result('43'), 'league phase')

    def test_unfinished_tie_is_not_decided(self):
        legs = [european('2027-02-16', '900', '43', (0, 1), 'Play-Offs', '2026'),
                european('2027-02-24', '43', '900', (None, None), 'Play-Offs', '2026', period='PreMatch')]
        self.assertEqual(campaigns(legs, '43')[0].result('43'), 'play-offs, in progress')

    def test_domestic_matches_are_left_out(self):
        self.assertEqual(campaigns([raw_match()], '43'), [])


class Records(TestCase):
    def test_expected_goals_skip_matches_without_them(self):
        first, second = raw_match(matchId='1'), raw_match(matchId='2')
        stats = {'1': {'home': {'expectedGoals': 1.5}, 'away': {'expectedGoals': 0.5}}, '2': {'home': {}, 'away': {}}}
        total = record([first, second], '900', stats)
        self.assertEqual((total.played, total.expected_for, total.expected_against), (2, [0.5], [1.5]))

    def test_empty_record_has_no_points(self):
        self.assertEqual(record([], '43').points_per_match, 0.0)


class Lineups(TestCase):
    def test_minutes_goals_and_own_goals(self):
        team = {
            'players': [{'id': 'a', 'firstName': 'A', 'position': 'Forward'}, {'id': 'b', 'firstName': 'B', 'position': 'Defender'},
                        {'id': 'c', 'firstName': 'C', 'position': 'Substitute', 'subPosition': 'Midfielder'},
                        {'id': 'd', 'firstName': 'D', 'position': 'Substitute', 'subPosition': 'Defender'}],
            'formation': {'formation': '4-4-2', 'lineup': [['a', 'b']]},
        }
        events = {
            'subs': [{'playerOnId': 'c', 'playerOffId': 'a', 'time': '60'}],
            'cards': [{'type': 'Yellow', 'playerId': 'a', 'time': '10'}, {'type': 'Red', 'playerId': 'b', 'time': '70'}],
            'goals': [{'goalType': 'Goal', 'playerId': 'c', 'assistPlayerId': 'b'}, {'goalType': 'Own', 'playerId': 'b'}],
        }
        parsed = parse_lineup(team, events)
        players = {player.player_id: player for player in parsed.starters + parsed.substitutes}
        self.assertEqual({key: player.minutes for key, player in players.items()}, {'a': 60, 'b': 70, 'c': 30})
        self.assertEqual((players['c'].goals, players['b'].goals, players['b'].assists), (1, 0, 1))
        self.assertFalse(parsed.is_published)

    def test_starters_are_read_before_the_formation_is_announced(self):
        team = {'players': [{'id': str(index), 'position': 'Starter' if index < 11 else 'Substitute'} for index in range(20)],
                'formation': {}}
        parsed = parse_lineup(team, {})
        self.assertEqual((parsed.is_published, parsed.formation, parsed.substitutes), (True, '', []))
        self.assertFalse(parse_lineup({'players': [], 'formation': {}}, {}).is_published)

    def test_starters_without_a_formation_are_those_not_named_substitutes(self):
        positions = ['Goalkeeper'] + ['Defender'] * 4 + ['Midfielder'] * 5 + ['Forward'] + ['Substitute'] * 9
        team = {'players': [{'id': str(index), 'position': position} for index, position in enumerate(positions)], 'formation': {}}
        parsed = parse_lineup(team, {'subs': [{'playerOnId': '11', 'playerOffId': '10', 'time': '60'}]})
        self.assertEqual([player.position for player in parsed.starters], ['GK'] + ['DF'] * 4 + ['MF'] * 5 + ['FW'])
        self.assertEqual([(player.player_id, player.minutes) for player in parsed.substitutes], [('11', 30)])
        self.assertFalse(parse_lineup({'players': team['players'][:10], 'formation': {}}, {}).is_published)

    def test_position_comes_from_the_formation_when_missing(self):
        lines = [['0'], ['1', '2', '3', '4'], ['5', '6'], ['7', '8', '9'], ['10']]
        team = {'players': [{'id': str(index), 'position': 'Starter'} for index in range(11)],
                'formation': {'formation': '4-2-3-1', 'lineup': lines}}
        self.assertEqual([player.position for player in parse_lineup(team, {}).starters], POSITIONS)

    def test_expected_lineup_replaces_injured_and_departed(self):
        past = [lineup(REGULARS, SPARE)] * 6
        statuses = {player: status(player) for player in REGULARS + ['spare']}
        statuses['p1'] = status('p1', 'i')
        expected = expected_lineup(past, statuses, set())
        self.assertTrue(expected.is_complete)
        self.assertIn('spare', [player.player_id for player in expected.starters])
        self.assertEqual([player.player_id for player in expected.missing], ['p1'])
        departed = expected_lineup(past, {}, {'p1'})
        self.assertNotIn('p1', [player.player_id for player in departed.starters])

    def test_absent_player_is_replaced_by_one_who_plays_there(self):
        """p2 is a centre-back. The spare full-back started more recently, the spare centre-back plays in the centre."""
        full_back, centre_back = ['p0', 'side', 'p2', 'p3', 'p4'] + REGULARS[5:], ['p0', 'p1', 'centre', 'p3', 'p4'] + REGULARS[5:]
        past = [lineup(centre_back)] * 3 + [lineup(REGULARS)] * 3 + [lineup(full_back), lineup(REGULARS)]
        expected = expected_lineup(past, {'p2': status('p2', 'i')}, set())
        self.assertEqual([player.player_id for player in expected.starters], ['p0', 'p1', 'centre', 'p3', 'p4'] + REGULARS[5:])
        by_lines = expected_lineup(past, {'p2': status('p2', 'i')}, set(), by_place=False)
        self.assertIn('side', [player.player_id for player in by_lines.starters])

    def test_expected_lineup_is_shown_in_the_order_of_the_formation(self):
        expected = expected_lineup([lineup(REGULARS)] * 6, {}, set())
        self.assertIn('p0; p1, p2, p3, p4; p5, p6; p7, p8, p9; p10', expected_text(expected, {}))

    def test_unknown_formation_falls_back_to_lines(self):
        strange = lineup(REGULARS)
        strange.formation = '4-6'
        expected = expected_lineup([strange] * 6, {}, set())
        self.assertEqual((len(expected.starters), expected.is_complete), (11, True))

    def test_goalkeeper_never_takes_a_field_place(self):
        starts = Counter({GOALKEEPER: 5})
        self.assertIsNone(role_fit(CENTRE_BACK, starts, 'GK'))
        self.assertEqual(role_fit(GOALKEEPER, starts, 'GK'), 1.0)
        self.assertEqual(role_fit(LEFT_BACK, Counter({CENTRE_BACK: 5}), 'DF'), 0.3)

    def test_unrelated_role_is_refused_and_a_newcomer_is_judged_by_his_line(self):
        self.assertIsNone(role_fit(LEFT_BACK, Counter({MIDFIELDER: 5}), 'MF'))
        self.assertEqual((role_fit(LEFT_BACK, None, 'DF'), role_fit(LEFT_BACK, None, 'MF')), (0.3, None))

    def test_empty_place_is_named(self):
        """Nobody but p10 has played in attack, so his place stays empty and the rows stay whole."""
        expected = expected_lineup([lineup(REGULARS)] * 6, {'p10': status('p10', 'i')}, {'p7', 'p8', 'p9'})
        self.assertFalse(expected.is_complete)
        self.assertIn('p0; p1, p2, p3, p4; p5, p6; ', expected_text(expected, {}))
        self.assertIn('unfilled position “forward”', expected_text(expected, {}))

    def test_places_with_one_role_follow_the_usual_side(self):
        """The spare plays on the right of the pair, so the regular moves to the left when he returns."""
        spare_right = ['p0', 'p1', 'spare', 'p3', 'p4'] + REGULARS[5:]
        past = [lineup(spare_right)] * 4 + [lineup(REGULARS)]
        expected = expected_lineup(past, {'p2': status('p2', 'i')}, set())
        self.assertEqual([player.player_id for player in expected.starters], spare_right)
        self.assertEqual(role_sides(past)['p3', CENTRE_BACK], 1.0)

    def test_same_role_in_two_rows_is_not_mixed(self):
        roles = formation_roles('4-1-4-1')
        self.assertEqual([[roles[place] for place in places] for places in shared_places('4-1-4-1', roles)], [[CENTRE_BACK] * 2, [MIDFIELDER] * 2])

    def test_available_regular_without_a_place_is_named(self):
        benched = ['new'] + REGULARS[1:]
        expected = expected_lineup([lineup(REGULARS)] * 4 + [lineup(benched)] * 2, {}, set())
        self.assertEqual(([player.player_id for player in expected.left_out], expected.starters[0].player_id), (['p0'], 'new'))
        self.assertIn('missing here: p0', expected_text(expected, {}))

    def test_cup_backup_replaces_the_only_league_goalkeeper(self):
        league, cup = [lineup(REGULARS)] * 6, [lineup(['backup'] + REGULARS[1:])]
        expected = expected_lineup(league, {'p0': status('p0', 'i')}, set(), league + cup)
        self.assertEqual((expected.starters[0].player_id, expected.is_complete), ('backup', True))

    def test_expected_lineup_reports_a_gap(self):
        expected = expected_lineup([lineup(REGULARS)] * 6, {'p0': status('p0', 's')}, set())
        self.assertFalse(expected.is_complete)
        self.assertIn('10 of 11', expected_text(expected, {}))

    def test_doubtful_player_stays_from_half_chance(self):
        self.assertFalse(status('x', 'd', 50).is_out)
        self.assertTrue(status('x', 'd', 25).is_out)
        shown = expected_text(expected_lineup([lineup(REGULARS)] * 6, {}, set()), {'p3': status('p3', 'd', 50)})
        self.assertIn('p3 (50%)', shown)

    def test_published_lineup_is_compared_with_regulars(self):
        past = [lineup(REGULARS)] * 6
        absent, new = compare_lineup(lineup(['new'] + REGULARS[1:]), past)
        self.assertEqual(([player.name for player in absent], [player.name for player in new]), (['p0'], ['new']))

    def test_recent_starts_cover_the_newest_matches(self):
        past = [lineup(REGULARS)] * 5 + [lineup(['new'] + REGULARS[1:])] * 2
        players = player_seasons(past)
        self.assertEqual((players['p0'].starts, players['p0'].recent_starts, players['new'].recent_starts), (5, 3, 2))


class Source(TestCase):
    def test_failure_names_the_source_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(source, 'CACHE', Path(folder)), \
                mock.patch.object(source.time, 'sleep'), \
                mock.patch.object(source.urllib.request, 'urlopen', side_effect=urllib.error.URLError('down')):
            with self.assertRaisesRegex(source.SourceError, 'https://example.test'):
                source.fetch('https://example.test')
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_copy_saved_before_the_data_settled_is_downloaded_again(self):
        now = datetime.now(timezone.utc)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(source, 'CACHE', Path(folder)), \
                mock.patch.object(source, 'download', return_value='new'):
            file = source.cache_file('https://example.test')
            for saved, expected in ((now - timedelta(days=5), 'new'), (now - timedelta(days=2), 'old')):
                file.write_text(json.dumps('old'), encoding='utf-8')
                os.utime(file, (saved.timestamp(),) * 2)
                self.assertEqual(source.fetch('https://example.test', settled=now - timedelta(days=3)), expected)


if __name__ == '__main__':
    main()
