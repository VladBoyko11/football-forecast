"""Reading a saved BetKing price list."""
from unittest import TestCase

from services.match_data.betking import LineError, parse

SAVED = {
    'url': 'https://betkings.com.ua/sports-book/?page=event&eventId=1', 'captured_at': '2026-12-27T22:24:24.869Z',
    'kickoff_clock': '21:30', 'markets': {
        'Перемога': [['Тоттенгем', 2.8], ['Нічия', 3.33], ['Брайтон', 2.54]],
        'Тотал': [['Більше 2.5', 1.74], ['Менше 2.5', 2.05]],
        'Подвійний шанс': [['Тоттенгем або нічия', 1.48], ['Нічия або Брайтон', 1.41]],
        'Обидві команди забʼють': [['Так', 1.62], ['Ні', 2.25]],
        'Брайтон - Тотал кутових': [['Більше 4.5', 1.75]],
        'Тоттенгем Тотал карток': [['Менше 2.5', 1.55]],
        'Картки 1х2': [['Нічия', 3.66]],
        'Точний рахунок': [['1:0', 9]],
    }}


class PriceList(TestCase):
    def quotes(self, **markets):
        return parse({**SAVED, 'markets': {**SAVED['markets'], **markets}})

    def test_every_known_market_and_side_is_named(self):
        found = {(q['market'], q['selection'], q['line']): q['odds'] for q in parse(SAVED)['quotes']}
        self.assertEqual(found['1x2', 'away', None], 2.54)
        self.assertEqual(found['total_goals', 'under', 2.5], 2.05)
        self.assertEqual(found['double_chance', 'home_draw', None], 1.48)
        self.assertEqual(found['double_chance', 'draw_away', None], 1.41)
        self.assertEqual(found['btts', 'no', None], 2.25)
        self.assertEqual(found['away_corners', 'over', 4.5], 1.75)
        self.assertEqual(found['home_cards', 'under', 2.5], 1.55)
        self.assertEqual(found['cards_1x2', 'draw', None], 3.66)

    def test_unknown_markets_and_broken_prices_are_reported(self):
        result = self.quotes(**{'Тотал': [['Більше 2', 1.7], ['Більше 2.5', None], ['Більше 3.5', 1]]})
        self.assertEqual(len(result['skipped']), 4)
        self.assertNotIn('total_goals', {q['market'] for q in result['quotes']})

    def test_other_sites_and_incomplete_files_are_rejected(self):
        for change in ({'url': 'https://betkings.com.ua.example.org/x'}, {'url': 'http://betkings.com.ua/x'},
                       {'captured_at': 'yesterday'}, {'captured_at': '2026-12-27T22:24:24'}, {'markets': {}}):
            with self.assertRaises(LineError):
                parse({**SAVED, **change})
