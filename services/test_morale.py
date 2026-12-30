from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unittest import TestCase, main, mock
import gzip

from services.context.texts import save_text
from services.match_data import robots
from services.match_data.clubs import find_club
from services.match_data.lines import DEFENCE, HOLDING, centre_backs, formation_rows, line_players, line_uses
from services.match_data.squads import Lineup
from services.model import coach, morale
from services.teams import europe, morale as page
from services.teams.__main__ import broken_references, check
from services.teams.structure import TEMPLATES, page_problems, sections
from services.test_match_data import REGULARS, lineup, raw_match
from services.test_readers import SmallCache

TODAY = date(2026, 12, 27)


def news(index, **changes):
    item = {'date': (TODAY - timedelta(days=index)).isoformat(), 'event': f'Event {index}', 'title': f'Event {index}', 'source': 'Outlet',
            'url': f'https://www.skysports.com/{index}', 'outlets': 3, 'about': ['p0'] if index < 3 else ['team'],
            'impact': 1, 'why': 'Reason'}
    return {**item, **changes}


def review(**changes):
    data = {'updated': TODAY.isoformat(), 'news': [news(index) for index in range(20)],
            'players': {'p0': {'news': 1, 'health': 0, 'why': 'Reason'}},
            'team': {key: {'mark': 1, 'why': 'Reason', 'url': f'https://www.skysports.com/{key}'} for key in ('dressing_room', 'pressure')},
            'conclusion': 'Conclusion'}
    return {**data, **changes}


def signal(**changes):
    values = {'player_id': 'p0', 'name': 'p0', 'minutes': 900, 'recent_share': 0.9, 'earlier_share': 0.9, 'role': 2,
              'level_change': None, 'level': 0, 'status': 'available'}
    return morale.Signal(**{**values, **changes})


class Lines(TestCase):
    def test_rows_follow_the_formation(self):
        rows = formation_rows(lineup(REGULARS))
        self.assertEqual([len(row) for row in rows], [1, 4, 2, 3, 1])
        self.assertEqual([player.name for player in line_players(lineup(REGULARS), HOLDING)], ['p5', 'p6'])
        self.assertEqual(formation_rows(Lineup('', '', lineup(REGULARS).starters)), [])

    def test_swapped_centre_backs_are_the_same_line(self):
        swapped = ['p0', 'p1', 'p3', 'p2'] + REGULARS[4:]
        matches = [raw_match(matchId=str(index), kickoff=f'2026-10-0{index + 1} 19:45:00') for index in range(3)]
        lineups = [lineup(REGULARS), lineup(swapped), lineup(['p0', 'other'] + REGULARS[2:])]
        uses = line_uses(matches, lineups, lambda one: line_players(one, DEFENCE))
        self.assertEqual([len(use.matches) for use in uses], [2, 1])
        self.assertEqual(uses[0].names, 'p1 – p3 – p2 – p4')
        self.assertEqual(sum(len(use.matches) for use in line_uses(matches, lineups, centre_backs)), 3)

    def test_three_at_the_back(self):
        three = lineup(REGULARS)
        three.formation = '3-4-2-1'
        self.assertEqual([player.name for player in line_players(three, DEFENCE)], ['p1', 'p2', 'p3'])
        self.assertEqual(centre_backs(three), line_players(three, DEFENCE))
        self.assertEqual([player.name for player in centre_backs(lineup(REGULARS))], ['p2', 'p3'])


class Marks(TestCase):
    def test_weights_sum_to_one_and_scale_is_symmetric(self):
        for weights in (morale.PLAYER_WEIGHTS, morale.TEAM_WEIGHTS):
            self.assertAlmostEqual(sum(weights.values()), 1)
            for mark, score in ((-2, 0), (0, 5), (2, 10)):
                self.assertAlmostEqual(morale.to_score(dict.fromkeys(weights, mark), weights), score)

    def test_role_counts_the_share_and_its_change(self):
        self.assertEqual(morale.role_mark(0.9, 0.9), 2)
        self.assertEqual(morale.role_mark(0.3, 0.76), -2)
        self.assertEqual(morale.role_mark(0.5, 0.1), 1)
        self.assertEqual(morale.role_mark(0.0, None), -2)
        self.assertEqual((morale.role_mark(0.7, 0.4), morale.role_mark(0.4, 0.7)), (2, -1))

    def test_labels_cover_the_scale(self):
        self.assertEqual([morale.label(score) for score in (9, 6.5, 5, 3.5, 1)],
                         ['buoyant', 'good', 'steady', 'subdued', 'low'])

    def test_label_follows_the_printed_score(self):
        self.assertEqual(morale.label(5.96), 'good')

    def test_club_without_league_seasons_has_nothing_to_compare(self):
        matches = [raw_match(homeTeam={'id': '88', 'name': 'Hull', 'score': 0})] * 10
        with mock.patch.object(morale, 'team_matches', return_value=matches), mock.patch.object(morale, 'standing', return_value=None):
            self.assertEqual(morale.results_signal(find_club('hull-city')), (0.0, None, 0))

    def test_recent_news_weighs_more(self):
        fresh_good = [news(0, impact=2), news(300, impact=-2)]
        self.assertGreater(morale.news_mark(fresh_good, TODAY), 1)
        self.assertLess(morale.news_mark([news(0, impact=-2), news(300, impact=2)], TODAY), -1)


class Review(TestCase):
    def test_stories_require_stable_event_names(self):
        data = review()
        del data['news'][0]['event']
        self.assertIn('missing fields event', '\n'.join(morale.problems(data, TODAY)))
        data['news'][0]['event'] = ' '
        self.assertIn('event must be text', '\n'.join(morale.problems(data, TODAY)))
        data['news'][0]['event'] = ' EVENT   1 '
        self.assertIn('duplicate event', '\n'.join(morale.problems(data, TODAY)))

    def test_same_page_with_a_fragment_is_the_same_event(self):
        data = review()
        data['news'][0]['url'] = 'https://skysports.com/1/#section'
        self.assertIn('duplicate event', '\n'.join(morale.problems(data, TODAY)))

    def test_health_assessment_needs_a_source_outside_the_stories(self):
        opinion = {'news': 0, 'health': -1, 'why': 'Reason'}
        data = review(players={'other': opinion})
        self.assertIn('other: requires a link', '\n'.join(morale.problems(data, TODAY)))
        data['news'][5]['about'] = ['other']
        self.assertEqual(morale.problems(data, TODAY), [])
        data['news'][5]['about'] = ['team']
        opinion['url'] = 'https://www.goal.com/en/news/1'
        self.assertEqual(morale.problems(data, TODAY), [])

    def test_new_morale_links_use_only_news_outlets(self):
        for url in ('https://www.arsenal.com/news/one', 'https://www.skysports.com/one',
                    'https://www.fourfourtwo.com/news/one', 'https://www.goal.com/en/news/one'):
            self.assertFalse(robots.morale_link_errors('story', url))
        for url in ('https://en.wikipedia.org/wiki/Club', 'https://www.coachesvoice.com/news',
                    'https://totalfootballanalysis.com/one', 'https://betkings.com.ua/one',
                    'https://github.com/vaastav/Fantasy-Premier-League', 'https://fantasy.premierleague.com/api',
                    'https://www.bbc.co.uk/sport/one'):
            data = review()
            data['news'][0]['url'] = url
            data['players']['p0']['url'] = url
            data['team']['pressure']['url'] = url
            errors = '\n'.join(morale.problems(data, TODAY))
            for label in ('story 1:', 'p0:', 'pressure:'):
                self.assertIn(label, errors)

    def test_draft_names_everyone_its_stories_are_about(self):
        club = find_club('hull-city')
        with TemporaryDirectory() as folder, mock.patch.object(morale, 'key_players', return_value=[signal()]) as players, \
                mock.patch.object(morale, 'now', return_value=datetime(2026, 12, 27, 12)):
            path = Path(folder) / 'draft.json'
            path.write_text(json.dumps({'updated': TODAY.isoformat(), 'news': review()['news']}), encoding='utf-8')
            self.assertEqual([one.name for one in morale.draft_signals(club, path)], ['p0'])
            players.assert_called_with(club, {'p0'})
            path.write_text(json.dumps({'updated': TODAY.isoformat(), 'news': review()['news'][:5]}), encoding='utf-8')
            with self.assertRaisesRegex(morale.MoraleError, 'stories 5, expected 20'):
                morale.draft_signals(club, path)

    def test_review_without_a_player_of_its_stories_is_refused(self):
        club = find_club('hull-city')
        with mock.patch.object(morale, 'key_players', return_value=[signal(), signal(name='new')]), \
                mock.patch.object(morale, 'now', return_value=datetime(2026, 12, 27, 12)):
            with self.assertRaisesRegex(morale.MoraleError, 'missing player assessments: new'):
                check(club, 'morale', review())
        with mock.patch.object(morale, 'key_players', return_value=[signal()]), \
                mock.patch.object(morale, 'now', return_value=datetime(2026, 12, 27, 12)):
            check(club, 'morale', review())

    def test_review_is_usable_for_a_week(self):
        self.assertFalse(morale.is_stale(review(), TODAY + timedelta(days=morale.USABLE_DAYS)))
        self.assertTrue(morale.is_stale(review(), TODAY + timedelta(days=morale.USABLE_DAYS + 1)))

    def test_news_score_counts_every_story(self):
        data = review()
        with mock.patch.object(morale, 'key_players', return_value=[signal()]), \
                mock.patch.object(morale, 'results_signal', return_value=(1.5, 1.5, 0)):
            _, marks, reasons, _ = morale.assess(find_club('hull-city'), data)
        self.assertEqual(marks['news'], morale.news_mark(data['news'], TODAY))
        self.assertIn('20 stories', reasons['news'])

    def test_correct_file_has_no_problems(self):
        self.assertEqual(morale.problems(review(), TODAY), [])

    def test_every_mistake_is_named(self):
        broken = [news(1, date='2025-01-01'), news(2, impact=3), news(3, url='https://www.bbc.co.uk/sport/1'),
                  news(4, why=''), news(5, outlets=0), news(6, url='http://site.test'), news(7, date='yesterday')]
        found = '\n'.join(morale.problems(review(news=broken, conclusion=''), TODAY))
        for expected in ('story 1: date outside the last 90 days', 'story 2: rating', 'story 3: site blocks',
                         'story 4: missing fields why', 'story 5: number of reporting outlets', 'story 6: requires a link https',
                         'story 7: date must be', 'missing conclusion'):
            self.assertIn(expected, found)

    def test_choice_of_news_is_checked_as_a_whole(self):
        team_only = [news(index, about=['team'], url='https://www.skysports.com/a/same') for index in range(9)]
        found = '\n'.join(morale.problems(review(news=team_only), TODAY))
        for expected in ('stories 9, expected 20', 'duplicate story URLs', 'stories about individual players'):
            self.assertIn(expected, found)

    def test_malformed_file_is_described_instead_of_crashing(self):
        for data in (None, [], {}, review(updated=None), review(news=None), dict(updated='2026-12-27', players={}, team={}), review(players=None), review(players={'p0': 'good'}),
                     review(news=[news(1, date=5)]), review(news=['story']), review(news=[news(1, about='p0')]), review(team=[]),
                     review(updated='2027-01-30')):
            self.assertTrue(morale.problems(data, TODAY), data)

    def test_judgement_outside_the_selection_needs_a_link(self):
        opinion = {'news': -1, 'health': 0, 'why': 'Reason'}
        self.assertIn('other: requires a link', '\n'.join(morale.problems(review(players={'other': opinion}), TODAY)))
        self.assertEqual(morale.problems(review(players={'other': {**opinion, 'url': 'https://www.skysports.com/a/1'}, 'quiet': {**opinion, 'news': 0}}), TODAY), [])

    def test_marks_of_players_and_the_team_are_checked(self):
        data = review(players={'p0': {'news': 1.5, 'health': 0, 'why': ''}}, team={})
        found = '\n'.join(morale.problems(data, TODAY))
        for expected in ('p0, news', 'p0: missing explanation', 'dressing_room: must be'):
            self.assertIn(expected, found)

    def test_wrong_file_stops_before_anything_is_written(self):
        with mock.patch.object(morale, 'team_text', side_effect=[review(news=[]), None]):
            with self.assertRaisesRegex(morale.MoraleError, 'stories 0'):
                morale.load(find_club('hull-city'))
            self.assertIsNone(morale.load(find_club('hull-city')))


class SiteThatStartedToRefuse(SmallCache):
    """Ipswich Town's site refuses robots, but texts stored before that cite it."""
    CLUB, URL = find_club('ipswich-town'), 'https://www.itfc.co.uk/news/2026/december/26/town-0-brentford-0/'

    def cited(self):
        data = review()
        data['news'][0]['url'] = self.URL
        return data

    def test_stored_texts_stay_valid_when_read(self):
        spell = {'club': 'Ipswich Town', 'team_id': self.CLUB.id, 'from': '2025-07-01', 'to': None, 'role': 'head coach', 'formation': '4-3-3', 'summary': 'x', 'url': self.URL}
        described = dict(updated=TODAY.isoformat(), coach='A Coach', coach_id='77', career=[spell], style=[{'text': 'x', 'url': self.URL}], conclusion='x')
        save_text(self.CLUB, 'morale', self.cited())
        save_text(self.CLUB, 'coach', described)
        self.assertEqual(morale.load(self.CLUB), self.cited())
        self.assertEqual(coach.load(self.CLUB), described)

    def test_draft_may_repeat_a_stored_link_but_not_add_one(self):
        profile = f'# Ipswich Town\n\n[Draw]({self.URL})'
        with self.assertRaisesRegex(morale.MoraleError, 'story 1: site blocks'):
            check(self.CLUB, 'morale', self.cited())
        self.assertEqual(broken_references(self.CLUB, 'profile', profile), [f'site refuses robots — {self.URL}'])
        save_text(self.CLUB, 'morale', self.cited())
        self.assertEqual(morale.checked(self.CLUB, self.cited()), self.cited())
        self.assertEqual(broken_references(self.CLUB, 'profile', profile), [])
        self.assertTrue(broken_references(find_club('hull-city'), 'profile', profile))


class Page(TestCase):
    def render(self, data):
        with mock.patch.object(page, 'load', return_value=data), \
                mock.patch.object(morale, 'key_players', return_value=[signal(), signal(name='new', player_id='new', role=-2)]), \
                mock.patch.object(morale, 'results_signal', return_value=(1.5, 1.5, 0)):
            return page.render(find_club('hull-city'))

    def test_sections_and_columns_match_the_template(self):
        template = (TEMPLATES / 'morale.md').read_text(encoding='utf-8')
        for data in (review(), None):
            self.assertEqual(page_problems('morale.md', template, self.render(data)), [])

    def test_page_shows_recent_stories_and_no_archive(self):
        text = self.render(review())
        self.assertIn('[Event 0](https://www.skysports.com/0)', text)
        self.assertNotIn('of the year', text)

    def test_player_without_past_seasons_is_marked_and_neutral(self):
        self.assertIn('0, no previous comparison', self.render(review()))
        self.assertEqual(morale.player_marks(signal(), review())['level'], 0)

    def test_player_without_news_is_marked(self):
        self.assertIn('Player news not yet reviewed', self.render(review()))

    def test_old_news_is_called_stale(self):
        self.assertIn('**stale**', self.render(review(updated='2026-01-31')))
        self.assertNotIn('stale', self.render(review(updated=morale.now().date().isoformat())))


class Robots(TestCase):
    def test_compressed_rules_are_read(self):
        def answer(body, encoding):
            return mock.Mock(headers={'Content-Encoding': encoding}, read=lambda: body)
        rules = 'User-agent: ClaudeBot\nDisallow: /'
        self.assertEqual(robots.rules_text(answer(gzip.compress(rules.encode()), 'gzip')), rules)
        self.assertEqual(robots.rules_text(answer(rules.encode(), None)), rules)
        with self.assertRaises(OSError):
            robots.rules_text(answer(b'?', 'br'))

    def test_any_refused_robot_closes_the_site(self):
        self.assertTrue(robots.allows('User-agent: *\nDisallow: /search', 'https://site.test/news'))
        self.assertFalse(robots.allows('User-agent: anthropic-ai\nDisallow: /', 'https://site.test/news'))
        self.assertFalse(robots.allows('User-agent: *\nDisallow: /*', 'https://site.test/news'))
        self.assertTrue(robots.allows('User-agent: *\nDisallow: /*?sort=\nDisallow: /a$', 'https://site.test/abc'))
        self.assertTrue(robots.allows('User-agent: *\nDisallow: /\n\nUser-agent: ClaudeBot\nUser-agent: Claude-User\nUser-agent: Claude-SearchBot\n'
                                      'User-agent: Claude-Web\nUser-agent: anthropic-ai\nAllow: /', 'https://site.test/news'))
        self.assertFalse(robots.allows('User-agent: *\nDisallow: /news\nAllow: /', 'https://site.test/news/1'))
        for closed in ('https://sports.yahoo.com/a', 'https://www.nytimes.com/athletic/1', 'https://www.transfermarkt.de/a',
                       'https://www.ccfc.co.uk/news/', 'https://www.avfc.co.uk/news/', 'https://www.safc.com/news',
                       'https://www.afcb.co.uk/news', 'https://www.evertonfc.com/news', 'https://www.fulhamfc.com/news',
                       'https://www.wearehullcity.co.uk/news', 'https://www.itfc.co.uk/news'):
            self.assertTrue(robots.is_listed_as_blocked(closed), closed)
        self.assertFalse(robots.is_listed_as_blocked('https://www.notespn.com/a'))


class Structure(TestCase):
    def test_missing_section_file_and_column_are_named(self):
        template = '## A\n\n| x | y |\n\n## B\n'
        self.assertEqual(sections(template), [('A', ['x', 'y']), ('B', None)])
        self.assertIn('missing sections: B', page_problems('f.md', template, '## A\n')[0])
        self.assertIn('columns', page_problems('f.md', template, '## A\n\n| x |\n\n## B\n')[0])
        self.assertIn('different section order', page_problems('f.md', template, '## B\n\n## A\n')[0])
        self.assertEqual(page_problems('f.md', template, '## A\n\nNo data.\n\n## B\n'), [])

    def test_club_without_europe_keeps_every_section(self):
        with mock.patch.object(europe, 'european_history', return_value={2025: [], 2026: []}), \
                mock.patch.object(europe, 'finished_european', return_value=[]), mock.patch.object(europe, 'team_matches', return_value=[]):
            text = europe.render(find_club('hull-city'))
        template = (TEMPLATES / 'europe.md').read_text(encoding='utf-8')
        self.assertEqual(page_problems('europe.md', template, text), [])
        self.assertIn('did not play', text)


if __name__ == '__main__':
    main()
