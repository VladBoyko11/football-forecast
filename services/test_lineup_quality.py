from collections import Counter
from unittest import TestCase, main, mock

from services.forecast import brief
from services.match_data import positions as places
from services.match_data.clubs import find_club
from services.match_data.squads import Lineup, parse_lineup
from services.model import lineup_quality as quality
from services.test_match_data import REGULARS, lineup, raw_match, status

SUBS = [f's{index}' for index in range(11)]


def rating(player, estimate=6.5, creation=0.1):
    return mock.Mock(player_id=player, estimate=estimate, creation=creation, minutes=900, team_id='4')


def season(lineups, statuses=None, gone=()):
    return quality.Season(find_club('newcastle-united'), [raw_match()] * len(lineups), lineups, set(gone), statuses or {})


def judged(published, lineups, history=None, **changes):
    known = {player: Counter({role: 5}) for past in lineups for player, role in places.lineup_roles(past).items()}
    return quality.judge(published, season(lineups, **changes), [rating(player) for player in REGULARS + SUBS],
                         {**known, **(history or {})})


class Positions(TestCase):
    def test_every_common_formation_has_eleven_roles(self):
        for formation in ('4-2-3-1', '4-3-3', '4-1-4-1', '4-4-2', '3-4-2-1', '3-5-2', '3-4-3', '5-3-2', '5-4-1', '4-3-2-1',
                          '4-1-3-2', '4-2-2-2', '3-2-4-1', '4-1-2-1-2', '4-5-1', '4-4-1-1', '3-4-1-2', '3-1-4-2'):
            roles = places.formation_roles(formation)
            self.assertEqual(len(roles), 11, formation)
            self.assertTrue(set(roles) <= set(places.ROLES), formation)

    def test_roles_go_from_the_right_to_the_left(self):
        roles = places.formation_roles('4-2-3-1')
        self.assertEqual((roles[1], roles[4], roles[7], roles[9]), (places.RIGHT_BACK, places.LEFT_BACK, places.RIGHT_WING, places.LEFT_WING))
        for formation, wing_back, winger in (('3-4-2-1', 4, None), ('3-1-4-2', 5, None), ('3-2-4-1', None, 6)):
            found = places.formation_roles(formation)
            self.assertEqual(found[wing_back or winger], places.RIGHT_BACK if wing_back else places.RIGHT_WING, formation)
        self.assertEqual(places.formation_roles('4-1-2-1-2')[5:9], [places.MIDFIELDER] * 3 + [places.ATTACKING])

    def test_unknown_shape_has_no_roles(self):
        for formation in ('', '4-4', '2-3-5', '4-2-3-2', 'a-b-c'):
            self.assertEqual(places.formation_roles(formation), [], formation)

    def test_position_is_own_familiar_near_strange_or_unknown(self):
        winger = Counter({places.RIGHT_WING: 20, places.ATTACKING: 4})
        self.assertEqual(places.position_status(places.RIGHT_WING, winger), places.OWN)
        self.assertEqual(places.position_status(places.ATTACKING, winger), places.FAMILIAR)
        self.assertEqual(places.position_status(places.LEFT_WING, winger), places.NEAR)
        self.assertEqual(places.position_status(places.CENTRE_BACK, winger), places.STRANGE)
        self.assertEqual(places.position_status(places.CENTRE_BACK, Counter({places.FORWARD: 2})), places.UNKNOWN)


class MainLineup(TestCase):
    def test_each_place_goes_to_the_most_frequent_starter(self):
        slots = quality.main_lineup([lineup(REGULARS)] * 6 + [lineup(['new'] + REGULARS[1:])] * 2)
        self.assertEqual({slot.player_id for slot in slots}, set(REGULARS))
        self.assertEqual([slot.role for slot in slots], places.formation_roles('4-2-3-1'))
        self.assertEqual((slots[0].role_starts, slots[0].starts, slots[0].backup), (6, 6, 'new, 2'))

    def test_player_takes_one_place_and_departed_none(self):
        moved = ['p0', 'p4', 'p2', 'p3', 'spare'] + REGULARS[5:]
        slots = quality.main_lineup([lineup(REGULARS)] * 5 + [lineup(moved)] * 4, gone={'p10'})
        names = [slot.player_id for slot in slots]
        self.assertEqual(len(names), len(set(names)))
        self.assertNotIn('p10', names)

    def test_regular_with_two_roles_is_not_lost(self):
        wide, central = REGULARS[:5] + ['mix', 'p6', 'p7', 'p8'] + REGULARS[9:], REGULARS[:8] + ['mix'] + REGULARS[9:]
        slots = quality.main_lineup([lineup(wide)] * 5 + [lineup(central)] * 4)
        mix = next(slot for slot in slots if slot.player_id == 'mix')
        self.assertEqual((mix.starts, len(slots)), (9, 11))

    def test_unknown_formations_give_no_main_line_up(self):
        shapeless = lineup(REGULARS)
        shapeless.formation = ''
        self.assertEqual(quality.main_lineup([shapeless] * 6), [])
        self.assertIsNone(judged(lineup(REGULARS), [shapeless] * 6))

    def test_key_player_needs_two_reasons(self):
        lineups = [lineup(REGULARS)] * 8 + [lineup(['new'] + REGULARS[1:])]
        ratings = [rating(player) for player in REGULARS] + [rating('new', estimate=9.0)]
        keys = {key.player_id: key.reasons for key in quality.key_players(lineups, ratings)}
        self.assertNotIn('new', keys)
        self.assertTrue(all(len(reasons) >= quality.KEY_REASONS for reasons in keys.values()) and keys)


    def test_player_who_hardly_played_is_not_key(self):
        lineups = [lineup(REGULARS)] * 9 + [lineup(['new'] + REGULARS[1:])]
        ratings = [rating('new', estimate=9.0, creation=9.0)] + [rating(player) for player in REGULARS]
        keys = {key.player_id: key.reasons for key in quality.key_players(lineups, ratings)}
        self.assertNotIn('new', keys)
        self.assertEqual(sum('rating' in reason for reasons in keys.values() for reason in reasons), quality.TOP_RATED)
        self.assertEqual(sum('creates' in reason for reasons in keys.values() for reason in reasons), quality.TOP_CREATORS)
        often = [lineup(REGULARS)] * 6 + [lineup(['new'] + REGULARS[1:])] * 4
        self.assertIn('new', {key.player_id for key in quality.key_players(often, ratings)})


class Judgement(TestCase):
    def test_usual_line_up_gets_the_top_score(self):
        result = judged(lineup(REGULARS), [lineup(REGULARS)] * 8)
        self.assertEqual((round(result.score, 6), result.label, result.absent), (10.0, 'first choice', []))
        self.assertEqual({starter.starts for starter in result.starters}, {8})

    def test_reserves_score_low_and_absent_regulars_are_listed(self):
        published = lineup(SUBS)
        published.bench = {'p1'}
        result = judged(published, [lineup(REGULARS)] * 8, statuses={'p2': status('p2', 'i')})
        self.assertEqual(result.label, 'reserve')
        reasons = {one.name: one.reason for one in result.absent}
        self.assertEqual(len(reasons), 11)
        self.assertEqual((reasons['p1'], reasons['p2'], reasons['p3']), ('on the bench', 'out of the squad, injured', 'out of the squad'))

    def test_reserves_in_their_own_positions_still_score_low(self):
        rotated = [lineup(REGULARS)] * 7 + [lineup(SUBS)]
        known = {player: Counter({role: 9}) for player, role in places.lineup_roles(lineup(SUBS)).items()}
        result = judged(lineup(SUBS), rotated, known)
        self.assertEqual((result.parts['positions'], result.label), (1.0, 'reserve'))

    def test_doubt_is_named_even_for_a_player_on_the_bench(self):
        published = lineup(['new'] + REGULARS[1:])
        published.bench = {'p0'}
        result = judged(published, [lineup(REGULARS)] * 8, statuses={'p0': status('p0', 'd', 50)})
        self.assertEqual(result.absent[0].reason, 'on the bench, doubtful, 50%')
        self.assertEqual([(slot.name, taker.name) for slot, taker in result.replaced], [('p0', 'new')])

    def test_strange_position_costs_more_than_a_near_one(self):
        past = [lineup(REGULARS)] * 8
        near = judged(lineup(REGULARS), past, {'p7': Counter({places.LEFT_WING: 9})})
        strange = judged(lineup(REGULARS), past, {'p7': Counter({places.CENTRE_BACK: 9})})
        self.assertGreater(10, near.score)
        self.assertGreater(near.score, strange.score)
        self.assertEqual(next(one.position for one in strange.starters if one.name == 'p7'), places.STRANGE)

    def test_little_known_player_does_not_lower_the_score(self):
        result = judged(lineup(REGULARS), [lineup(REGULARS)] * 8, {'p7': Counter({places.CENTRE_BACK: 1})})
        self.assertEqual(result.parts['positions'], 1.0)
        self.assertIn('insufficient data for p7', quality.quality_text(season([lineup(REGULARS)] * 8), result))

    def test_positions_are_skipped_without_a_formation(self):
        for formation in ('', '2-3-5'):
            published = lineup(REGULARS)
            published.formation = formation
            result = judged(published, [lineup(REGULARS)] * 8)
            self.assertNotIn('positions', result.parts)
            self.assertAlmostEqual(result.score, 10.0)
            text = quality.quality_text(season([lineup(REGULARS)] * 8), result)
            self.assertIn('unrecognized' if formation else 'formation pending', text)
            self.assertNotIn('all in position', text)

    def test_label_follows_the_printed_score(self):
        self.assertEqual([quality.label(score) for score in (7.96, 6.5, 5.0, 4.9)], ['first choice', 'near first choice', 'mixed', 'reserve'])

    def test_start_of_the_season_is_not_judged(self):
        early = season([lineup(REGULARS)] * 2)
        self.assertIsNone(quality.judge_team(lineup(REGULARS), early, []))
        self.assertIn('no basis for comparison', quality.quality_text(early, None))


class LastMatch(TestCase):
    def test_pair_and_single_team_are_accepted(self):
        clubs = [find_club('newcastle-united'), find_club('manchester-city')]
        other = raw_match(matchId='2', homeTeam={'id': '4', 'name': 'Newcastle', 'score': 1})
        pair = raw_match(matchId='1', awayTeam={'id': '4', 'name': 'Newcastle', 'score': 2})
        with mock.patch.object(quality, 'team_matches', return_value=[pair, other]):
            self.assertEqual((quality.last_match(clubs).id, quality.last_match(clubs[:1]).id), ('1', '2'))
            with self.assertRaisesRegex(SystemExit, 'No match played'):
                quality.last_match([clubs[0], find_club('hull-city')])


class Publication(TestCase):
    def test_unpublished_line_up_is_not_judged(self):
        fixture = mock.Mock(home_id='4', away_id='43', kickoff=raw_match().kickoff)
        with mock.patch.object(quality, 'team_matches', return_value=[fixture]), mock.patch.object(quality, 'upcoming', return_value=[fixture]), \
                mock.patch.object(quality, 'match_lineup', return_value=Lineup('', '')):
            text = quality.fixture_text(find_club('newcastle-united'), find_club('manchester-city'))
        self.assertEqual(text.count('not yet published'), 2)
        self.assertNotIn('of 10', text)

    def test_brief_judges_only_the_published_line_up(self):
        team = mock.Mock(club=find_club('newcastle-united'), published=Lineup('', ''))
        self.assertIn('not yet published', brief.line_up_quality_text(team, []))

    def test_bench_keeps_everyone_named_without_starting(self):
        team = {'players': [{'id': str(index), 'position': 'Starter' if index < 11 else 'Substitute'} for index in range(15)], 'formation': {}}
        self.assertEqual(parse_lineup(team, {}).bench, {'11', '12', '13', '14'})


if __name__ == '__main__':
    main()
