"""Expected counts, match character and the choice of a bet."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase

from services.model.character import CONFIDENCE, TEMPOS, called, foresee, leading, real_tempo, tempo_chances
from services.model.events import EventModel, Expectation, Game, chance_more, chance_over, count_chances, expectations
from services.model.goals import outcome
from services.model.markets import (
    MAX_AGE, TITLES, TRUST, Priced, Pricer, analyst_of, book_problem, bookmaker_chances, is_won, leanings, pick_of, price, title)

UTC = timezone.utc
NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
TEAMS = [str(number) for number in range(1, 11)]
WILD, CALM = 'Strict Referee', 'Calm Referee'


def side(cards, corners, shots):
    return dict(card_points=cards, corners_taken=corners, shots=shots, shots_on_target=shots // 3, set_piece_goals=0, penalties=0,
                box_touches=shots * 2, pressing=4, possession=50, entries=50)


def season(before=NOW):
    """Every pair meets twice. Team 1 shoots a lot, team 2 collects cards, one referee shows twice as many."""
    games, moment = [], before - timedelta(days=200)
    for home in TEAMS:
        for away in TEAMS:
            if home != away:
                moment += timedelta(days=2)
                strict = len(games) % 2 == 0
                sides = tuple(side((4 if team == '2' else 2) * (2 if strict else 1), 8 if team == '1' else 4, 20 if team == '1' else 10)
                              for team in (home, away))
                games.append(Game(str(len(games)), moment, 2026, home, away, 1, 1, WILD if strict else CALM, sides))
    return games


def quote(market, selection, odds, line=None):
    return dict(market=market, selection=selection, line=line, odds=odds)


class Counts(TestCase):
    def setUp(self):
        self.games = season()

    def test_team_rates_and_referee_move_the_expectation(self):
        cards = EventModel(self.games, NOW, 'card_points')
        self.assertGreater(cards.expect('2', '3').home, cards.expect('4', '3').home)
        self.assertGreater(cards.expect('4', '3', WILD).total, cards.expect('4', '3', CALM).total)
        self.assertEqual(cards.expect('4', '3', 'New Referee').referee_factor, 1)
        shots = EventModel(self.games, NOW, 'shots').expect('1', '5')
        self.assertGreater(shots.home, shots.league_home)

    def test_later_matches_are_never_used(self):
        moment = self.games[85].kickoff
        model = EventModel(self.games, moment, 'shots')
        self.assertTrue(model.is_ready)
        self.assertEqual(len(model.games), 85)
        self.assertFalse(EventModel(self.games, self.games[20].kickoff, 'shots').is_ready)

    def test_unknown_count_is_not_zero(self):
        broken = Game('x', NOW - timedelta(days=1), 2026, '1', '2', 0, 0, None, (side(1, 1, 1), dict(side(1, 1, 1), shots=None)))
        self.assertIsNone(broken.total('shots'))
        self.assertEqual(len(EventModel([*self.games, broken], NOW, 'shots').games), len(self.games))
        self.assertEqual(len(EventModel([*self.games, broken], NOW, 'corners_taken').games), len(self.games) + 1)

    def test_recent_league_level_is_followed(self):
        lively = [Game(game.id, game.kickoff, game.season, game.home_id, game.away_id, 1, 1, None,
                       tuple(dict(counts, shots=counts['shots'] * (2 if index > 45 else 1)) for counts in game.sides))
                  for index, game in enumerate(self.games)]
        self.assertGreater(EventModel(lively, NOW, 'shots').level, 1)
        self.assertGreater(EventModel(lively, NOW, 'shots').expect('4', '5').total, EventModel(self.games, NOW, 'shots').expect('4', '5').total)

    def test_chances_add_up_for_both_distributions(self):
        for spread in (1, 1.5):
            self.assertAlmostEqual(sum(count_chances(5, spread, 80)), 1, places=6)
        self.assertGreater(chance_over(5, 1.5, 9.5), chance_over(5, 1, 9.5))
        more = chance_more(Expectation('corners_taken', 6, 4, 10, 5, 5, 1.1, 1.5, 1, 100))
        self.assertAlmostEqual(sum(more.values()), 1)
        self.assertGreater(more['home'], more['away'])


class MatchCharacter(TestCase):
    def setUp(self):
        self.games = season()

    def test_average_match_is_split_into_equal_thirds(self):
        self.assertTrue(all(abs(chance - 1 / 3) < 0.02 for chance in tempo_chances(0).values()))
        self.assertGreater(tempo_chances(2)['open'], tempo_chances(-2)['open'])

    def test_tempo_is_named_only_when_it_clearly_leads(self):
        self.assertEqual(leading({'cautious': 0.35, 'balanced': 0.34, 'open': 0.31}), 'balanced')
        self.assertEqual(leading({'cautious': 0.25, 'balanced': 0.33, 'open': 0.42}), 'open')

    def test_no_call_leaves_the_tested_model_untouched(self):
        character = foresee(self.games, NOW, '4', '5')
        self.assertEqual(character.factors('goals'), (1, 1))
        self.assertEqual(character.factors('corners_taken'), (1, 1))

    def test_call_moves_goals_in_its_direction_and_by_its_confidence(self):
        factor = lambda tempo, confidence: foresee(self.games, NOW, '4', '5', dict(tempo=tempo, confidence=confidence, deep_side=None)).factors('goals')[0]
        self.assertLess(factor('cautious', 'high'), factor('cautious', 'low'))
        self.assertLess(factor('cautious', 'low'), 1)
        self.assertGreater(factor('open', 'high'), 1)
        self.assertGreater(factor('cautious', 'high'), 0.86)

    def test_deep_side_moves_corners_but_not_goals(self):
        call = dict(tempo='balanced', confidence='high', deep_side='away')
        character = foresee(self.games, NOW, '4', '5', call)
        home, away = character.factors('corners_taken')
        self.assertGreater(home, 1)
        self.assertLess(away, 1)
        self.assertEqual(*character.factors('goals'))

    def test_called_chances_stay_a_distribution(self):
        for tempo in TEMPOS:
            for confidence in CONFIDENCE:
                self.assertAlmostEqual(sum(called(tempo_chances(1), tempo, confidence).values()), 1)


class BestBet(TestCase):
    def setUp(self):
        self.pricer = Pricer((1.5, 1.0), (1.5, 1.3), expectations(season(), NOW, '1', '2', WILD))

    def test_goal_chances_match_the_goal_model(self):
        chances = outcome(1.5, 1.0)
        self.assertAlmostEqual(self.pricer.chances('1x2', 'home', None)[0], chances.home)
        self.assertAlmostEqual(self.pricer.chances('total_goals', 'over', 2.5)[0], chances.over)
        self.assertAlmostEqual(self.pricer.chances('btts', 'yes', None)[0], chances.both_score)
        self.assertAlmostEqual(self.pricer.chances('double_chance', 'home_draw', None)[0], chances.home + chances.draw)

    def test_margin_is_removed(self):
        fair = bookmaker_chances([quote('total_goals', 'over', 1.8, 2.5), quote('total_goals', 'under', 1.8, 2.5),
                                  quote('home_goals', 'over', 2.0, 1.5)])
        self.assertAlmostEqual(fair['total_goals', 'over', 2.5], 0.5)
        self.assertLess(fair['home_goals', 'over', 1.5], 0.5)

    def test_most_likely_selection_comes_first_and_blend_stays_between_both_opinions(self):
        ranked = price([quote('total_goals', 'over', 1.9, 2.5), quote('total_goals', 'under', 1.9, 2.5),
                        quote('home_corners', 'over', 2.6, 4.5), quote('home_corners', 'under', 1.6, 4.5),
                        quote('double_chance', 'home_draw', 1.2)], self.pricer)
        self.assertEqual([item.chance for item in ranked], sorted((item.chance for item in ranked), reverse=True))
        generous = max(ranked, key=lambda item: item.edge)
        self.assertEqual((generous.market, generous.selection, generous.grade), ('home_corners', 'over', 'value'))
        self.assertEqual(ranked[0].market, 'double_chance')
        self.assertTrue(generous.bookmaker < generous.chance < generous.model)
        self.assertAlmostEqual(generous.edge, generous.chance * generous.odds - 1)

    def test_usual_margin_leaves_no_value(self):
        chance = self.pricer.chances('total_goals', 'over', 2.5)[0]
        ranked = price([quote('total_goals', 'over', 0.94 / chance, 2.5), quote('total_goals', 'under', 0.94 / (1 - chance), 2.5)], self.pricer)
        self.assertEqual({item.grade for item in ranked}, {'overpriced'})

    def test_long_shots_and_tiny_prices_are_not_picked(self):
        for item in price([quote('1x2', 'away', 9), quote('double_chance', 'home_draw', 1.05)], self.pricer):
            self.assertFalse(item.is_eligible)

    def test_most_likely_pick_does_not_contradict_the_forecast(self):
        def item(market, selection, line, odds, chance):
            return Priced(market, selection, line, odds, chance, chance, chance, chance, chance * odds - 1)
        tiny = item('home_goals', 'under', 3.5, 1.05, 0.93)
        under, corners = item('away_goals', 'under', 1.5, 1.4, 0.68), item('home_corners', 'over', 4.5, 1.5, 0.63)
        value = item('home_cards', 'over', 2.5, 3.0, 0.4)
        ranked = [tiny, under, corners, value]
        self.assertEqual(pick_of(ranked, (1, 1)), under)
        self.assertEqual(pick_of(ranked, (1, 2)), corners)
        self.assertEqual(pick_of([under], (1, 2)), under)
        self.assertIsNone(pick_of([tiny], (1, 2)))
        self.assertIsNone(pick_of([], (1, 2)))

    def test_rejected_selection_is_passed_over_without_changing_it(self):
        def item(line, chance):
            return Priced('total_cards', 'over', line, 1.6, chance, chance, chance, chance, chance * 1.6 - 1)
        ranked = [item(3.5, 0.7), item(4.5, 0.6), Priced('btts', 'yes', None, 1.8, 0.5, 0.5, 0.5, 0.5, -0.1)]
        rejected = lambda line, selection='over': [dict(market='total_cards', selection=selection, line=line, why='The referee changed.')]
        self.assertEqual(pick_of(ranked, (1, 1), rejected(3.5)), ranked[1])
        self.assertEqual(pick_of(ranked, (1, 1), rejected(None)), ranked[2])
        self.assertEqual(pick_of(ranked, (1, 1), rejected(None, 'under')), ranked[0])
        self.assertIsNone(pick_of(ranked[:2], (1, 1), rejected(None)))

    def test_only_cards_and_corners_have_an_analyst(self):
        self.assertEqual({market: analyst_of(market) for market in TITLES if analyst_of(market)}, {
            'total_corners': 'corners', 'home_corners': 'corners', 'away_corners': 'corners', 'corners_1x2': 'corners',
            'total_cards': 'cards', 'home_cards': 'cards', 'away_cards': 'cards', 'cards_1x2': 'cards'})
        self.assertIsNone(analyst_of('throw-ins'))

    def test_leanings_start_with_the_biggest_difference(self):
        rows = leanings(self.pricer)
        differences = [here - league for *_, here, league in rows]
        self.assertEqual(differences, sorted(differences, reverse=True))
        self.assertGreaterEqual(min(differences), 0)

    def test_every_market_has_a_title_and_a_trust_share(self):
        self.assertEqual(set(TITLES), set(TRUST))
        self.assertEqual(title('away_corners', 'under', 4.5, 'A', 'B'), 'B corners: under 4.5')
        self.assertEqual(title('double_chance', 'home_draw', None, 'A', 'B'), 'Double chance: A or draw')

    def test_settlement(self):
        counts = {'corners_taken': (7, 2), 'card_points': (2, 2), 'penalties': (0, 1), 'shots': None}
        cases = ((('total_goals', 'under', 2.5), True), (('1x2', 'home', None), True), (('btts', 'yes', None), False),
                 (('away_corners', 'under', 4.5), True), (('corners_1x2', 'away', None), False), (('cards_1x2', 'draw', None), True),
                 (('penalty', 'yes', None), True), (('total_cards', 'over', 4.5), False), (('total_shots', 'over', 20.5), None))
        for selection, expected in cases:
            self.assertIs(is_won(*selection, (2, 0), counts), expected, selection)

    def test_unsuitable_price_lists_are_refused(self):
        fixture = SimpleNamespace(is_league=True, is_neutral=False, kickoff=datetime(2026, 12, 28, 19, 30, tzinfo=UTC))
        book = dict(captured_at=(NOW - timedelta(minutes=5)).isoformat(), kickoff_clock='21:30', quotes=[quote('1x2', 'home', 2)])
        self.assertIsNone(book_problem(book, fixture, NOW))
        for change in (dict(captured_at=(NOW - MAX_AGE - timedelta(minutes=1)).isoformat()), dict(kickoff_clock='19:30'),
                       dict(captured_at=(NOW + timedelta(minutes=1)).isoformat()), dict(quotes=[])):
            self.assertIsNotNone(book_problem({**book, **change}, fixture, NOW))
        self.assertIsNotNone(book_problem(book, fixture, fixture.kickoff))
        self.assertIsNotNone(book_problem(book, SimpleNamespace(is_league=False, is_neutral=False, kickoff=fixture.kickoff), NOW))


class RealTempo(TestCase):
    def test_lively_match_is_open_and_missing_counts_give_nothing(self):
        games = season()
        lively, calm, unknown = (Game('n', NOW, 2026, '4', '5', 0, 0, None, (counts, counts)) for counts in
                                 (side(2, 4, 30), side(2, 4, 3), dict(side(2, 4, 10), shots=None)))
        self.assertEqual(real_tempo(lively, games)[1], 'open')
        self.assertEqual(real_tempo(calm, games)[1], 'cautious')
        self.assertIsNone(real_tempo(unknown, games))
        self.assertIsNone(real_tempo(lively, games[:10]))

    def test_empty_deep_side_moves_nothing(self):
        call = dict(tempo='balanced', confidence='low', deep_side=None)
        character = foresee(season(), NOW, '4', '5', call)
        self.assertEqual(*character.factors('corners_taken'))
