from datetime import datetime, timedelta, timezone
from unittest import TestCase, main, mock

from services.match_data.clubs import CLUBS, find_club
from services.match_data.history import SeasonLine
from services.model import backtest, ratings
from services.model.backtest import evaluate
from services.model.formations import Effect, FormationMatch, pair_effects, shift
from services.model.goals import fit, outcome
from services.model.styles import LEADERS, METRICS, TRAITS, season_styles
from services.model.verdict import choose, result_of
from services.teams import head_to_head, tactics
from services.test_match_data import REGULARS, lineup

START = datetime(2026, 8, 1, tzinfo=timezone.utc)
END = START + timedelta(days=200)


def played(day, home, away, home_goals, away_goals, finished=True):
    return mock.Mock(id=f'{day}{home}', kickoff=START + timedelta(days=day), home_id=home, away_id=away,
                     home_goals=home_goals, away_goals=away_goals, finished=finished,
                     points=lambda team: 3 if (home_goals > away_goals) == (team == home) else 0)


def season():
    """The strong side beats everyone, the others draw with each other."""
    matches = []
    for day in range(0, 160, 8):
        matches += [played(day, 'strong', 'a', 3, 0), played(day + 1, 'b', 'strong', 0, 2),
                    played(day + 2, 'a', 'b', 1, 1), played(day + 3, 'b', 'a', 1, 1)]
    return matches


def line(points, minutes=3000, creation=None, position='FW'):
    return SeasonLine(position, minutes, points, creation)


def league(value=600):
    """Regulars whose points per season spread evenly around the value."""
    return {f'r{index}': line(value + index * 40 - 80) for index in range(5)}


def fantasy(code, position=4):
    return {'code': code, 'id': 1, 'web_name': code, 'team_code': 4, 'element_type': position}


class Goals(TestCase):
    def test_probabilities_sum_to_one(self):
        result = outcome(1.4, 1.1)
        self.assertAlmostEqual(result.home + result.draw + result.away, 1)
        self.assertGreater(result.home, result.away)

    def test_strong_team_is_favourite_on_any_ground(self):
        model = fit(season(), END, {})
        self.assertGreater(outcome(*model.expected_goals('strong', 'a')).home, 0.6)
        away = outcome(*model.expected_goals('a', 'strong'))
        self.assertGreater(away.away, away.home)

    def test_future_and_unfinished_matches_are_ignored(self):
        extra = [played(300, 'a', 'strong', 9, 0), played(10, 'a', 'strong', 9, 0, finished=False)]
        self.assertEqual(fit(season(), END, {}).expected_goals('a', 'strong'),
                         fit(season() + extra, END, {}).expected_goals('a', 'strong'))

    def test_newcomer_stays_close_to_the_average(self):
        usual = fit(season() + [played(150, 'newcomer', 'a', 2, 0)], END, {}).strength('newcomer').attack
        self.assertTrue(0.8 < usual < 1.25, usual)
        self.assertEqual(fit(season(), END, {}).strength('unknown').attack, 1.0)


    def test_expected_goals_correct_a_lucky_finish(self):
        matches = season()
        wasted = {match.id: (0.5, 0.5) for match in matches if 'strong' in (match.home_id, match.away_id)}
        lucky, fair = fit(matches, END, {}), fit(matches, END, wasted)
        self.assertLess(fair.strength('strong').attack, lucky.strength('strong').attack)


    def test_backtest_beats_the_base_rates_on_a_clear_season(self):
        matches = [mock.Mock(**{**vars(match), 'season': 2026 if match.kickoff > START + timedelta(days=80) else 2025})
                   for match in season()]
        with mock.patch.object(backtest, 'WARM_UP', 10):
            count, scores = evaluate(matches, (2026,), {})
            first, _ = evaluate(matches, (2025,), {})
        self.assertGreater(count, 20)
        self.assertLess(scores[0], scores[3])
        self.assertEqual(first, len(matches) - count - 10)


class Verdicts(TestCase):
    def test_result_score_and_total_agree(self):
        for home in range(2, 36, 3):
            for away in range(2, 36, 3):
                verdict, chances = choose(home / 10, away / 10), outcome(home / 10, away / 10)
                self.assertEqual(verdict.result, result_of(verdict.home_goals, verdict.away_goals))
                self.assertEqual(verdict.is_over, chances.over >= 0.5)
                self.assertEqual(verdict.total, verdict.home_goals + verdict.away_goals)

    def test_favourite_wins(self):
        verdict = choose(1.3, 1.9)
        self.assertEqual((verdict.result, verdict.home_goals, verdict.away_goals), ('away', 1, 2))
        self.assertEqual(choose(3.2, 0.5).confidence, 'high')

    def test_draw_is_possible_when_few_goals_are_expected(self):
        self.assertEqual(choose(0.6, 0.6).result, 'draw')


class Ratings(TestCase):
    def rate(self, code, career):
        bases = {year: ratings.baselines(lines) for year, lines in career.items()}
        return ratings.rate_player(fantasy(code), career, bases)

    def test_average_regular_gets_the_middle_of_the_scale(self):
        player = self.rate('r2', {2025: league(), 2026: league()})
        self.assertAlmostEqual(player.estimate, ratings.AVERAGE)
        self.assertEqual(player.verdict, 'at usual level')

    def test_seasons_with_other_rules_are_compared_with_their_own_average(self):
        career = {2025: league(300), 2026: league(900)}
        self.assertAlmostEqual(self.rate('r4', career).seasons[2025], self.rate('r4', career).current)

    def test_drop_against_past_seasons_is_named(self):
        career = {2025: {**league(), 'x': line(1000)}, 2026: {**league(), 'x': line(300)}}
        self.assertEqual(self.rate('x', career).verdict, 'worse than before')

    def test_strong_player_on_the_same_level_is_not_called_better(self):
        career = {2025: {**league(), 'x': line(900)}, 2026: {**league(), 'x': line(900)}}
        player = self.rate('x', career)
        self.assertGreater(player.current, 7.0)
        self.assertEqual((player.before, player.verdict), (player.current, 'at usual level'))

    def test_newcomer_has_no_past_and_low_reliability(self):
        player = self.rate('new', {2025: league(), 2026: {**league(), 'new': line(300, minutes=1000)}})
        self.assertEqual((player.seasons, player.before, player.reliability), ({}, None, 'low'))
        self.assertIsNotNone(player.current)

    def test_player_without_minutes_is_not_rated(self):
        self.assertIsNone(self.rate('bench', {2025: league(), 2026: {**league(), 'bench': line(0, minutes=0)}}))
        self.assertIsNone(self.rate('stranger', {2025: league(), 2026: league()}))

    def test_few_minutes_stay_close_to_the_average(self):
        career = {2025: league(), 2026: {**league(), 'x': line(60, minutes=90), 'y': line(2000, minutes=3000)}}
        brief_spell, full_season = self.rate('x', career).estimate, self.rate('y', career).estimate
        self.assertLess(abs(brief_spell - ratings.AVERAGE), 0.3)
        self.assertGreater(full_season, brief_spell + 0.5)

    def test_missing_creator_lowers_expected_goals(self):
        career = {2026: {player: line(500, creation=3.0) for player in REGULARS}}
        career[2026]['p10'] = line(900, creation=30.0)
        career[2026]['spare'] = line(300, creation=3.0)
        past = [lineup(REGULARS)] * 10
        same, change = ratings.lineup_factor(past[0].starters, past, career)
        self.assertAlmostEqual(same, 1.0)
        weaker, change = ratings.lineup_factor(lineup(REGULARS[:10] + ['spare']).starters, past, career)
        self.assertTrue(0.7 < weaker < 0.95 and change < 0, (weaker, change))
        self.assertEqual(ratings.lineup_factor(past[0].starters[:10], past, career), (1.0, None))
        self.assertEqual(ratings.lineup_factor(past[0].starters, past[:4], career), (1.0, None))


class Formations(TestCase):
    def test_no_premier_league_matches_in_season(self):
        cup = mock.Mock(finished=True, is_league=False)
        with mock.patch.object(tactics, 'team_matches', return_value=[cup]):
            self.assertIn('| 2025/26 | no data |', tactics.season_formations('9', [2025]))

    def test_same_formations_have_no_effect(self):
        rows = [FormationMatch(2026, '4-3-3', '4-3-3', 3, 2, 0, 1.5)] * 9
        self.assertEqual(dict(pair_effects(rows)), {})

    def test_rare_pair_is_close_to_zero(self):
        self.assertLess(Effect(2, [3.0, 3.0]).shrunk, 0.06)
        self.assertGreater(Effect(400, [1.0] * 400).shrunk, 0.7)

    def test_shift_moves_the_difference_and_keeps_goals_positive(self):
        home, away = shift((1.4, 1.2), 0.2)
        self.assertAlmostEqual(home - away, 0.4)
        self.assertGreater(min(shift((0.3, 1.2), -2.0)), 0)


class Styles(TestCase):
    def test_teams_are_ranked_and_traits_follow_the_rank(self):
        teams = [str(index) for index in range(8)]
        matches = [played(index, team, other, 1, 0) for index, team in enumerate(teams) for other in teams if other != team]
        stats = {match.id: {side: {'possessionPercentage': 40 + int(team), 'possWonAtt3rd': 8 - int(team), 'totalPass': 100}
                            for side, team in (('home', match.home_id), ('away', match.away_id))} for match in matches}
        styles = season_styles(2026, matches, stats, {match.id: (1.0, 1.0) for match in matches})
        self.assertEqual((styles['7'].ranks['possession'], styles['0'].ranks['pressing']), (1, 1))
        possession = next(trait for trait in TRAITS if trait.metric == 'possession')
        self.assertEqual(sum(style.has(possession) for style in styles.values()), LEADERS)
        self.assertEqual(set(styles['0'].values), set(METRICS))


class HeadToHead(TestCase):
    def test_rival_without_meetings_is_named(self):
        with mock.patch.object(head_to_head, 'finished_matches', return_value=[]):
            text = head_to_head.render(find_club('newcastle-united'))
        self.assertIn('No recorded meetings', text)
        self.assertEqual(text.count('### '), 0)
        self.assertTrue(all(club.name in text for club in CLUBS if club.slug != 'newcastle-united'))


if __name__ == '__main__':
    main()
