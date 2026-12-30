"""Team texts, news history with search, and frozen forecast runs as files."""
from datetime import date, datetime, timedelta, timezone
from unittest import TestCase, main, mock

from services.checks import links
from services.context import files, news, runs
from services.context.files import require_english
from services.context.news import find_news, line, save_news, saved_news, stored_news
from services.context.runs import last_runs, load_run, run_ids, save_run
from services.context.texts import save_text, team_text, text_file
from services.match_data.clubs import CLUBS
from services.match_data.source import ROOT
from services.test_readers import SmallCache

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)
ONE, TWO = CLUBS[:2]


def story(number, title='Striker injured in training', **changes):
    return {'date': f'2026-12-{number:02d}', 'title': title, 'why': 'The attack loses its main scorer.', 'source': 'Sky Sports',
            'url': f'https://www.skysports.com/{number}', 'outlets': 3, 'impact': -1, 'about': ['team'], **changes}


class NewsHistory(SmallCache):
    def test_story_that_left_the_review_is_kept(self):
        save_news(ONE, [story(1), story(2)], NOW)
        save_news(ONE, [story(2), story(3)], NOW + timedelta(days=7))
        rows = {item['date']: item for item in stored_news(ONE)}
        self.assertEqual({day: item['is_current'] for day, item in rows.items()}, {'2026-12-01': False, '2026-12-02': True, '2026-12-03': True})
        self.assertEqual(rows['2026-12-02']['first_saved'], NOW.isoformat(timespec='seconds'))
        self.assertGreater(rows['2026-12-02']['last_saved'], rows['2026-12-02']['first_saved'])
        current, _, archived = find_news(ONE)
        self.assertIn('current review', line(current))
        self.assertIn('archive', line(archived))

    def test_teams_do_not_touch_each_other(self):
        save_news(ONE, [story(1)], NOW)
        save_news(TWO, [story(1)], NOW)
        self.assertEqual([(item['team'], item['is_current']) for item in find_news()], [(ONE.name, True), (TWO.name, True)])

    def test_event_name_stays_with_the_story_for_the_archive(self):
        save_news(ONE, [story(1, event='Injury'), story(2)], NOW)
        save_news(ONE, [story(1), story(20, event='Later')], NOW)
        found = saved_news(ONE, date(2026, 12, 1), date(2026, 12, 19))
        self.assertEqual([item.get('event') for item in found], [None, 'Injury'])
        self.assertNotIn('is_current', found[0])

    def test_search_knows_word_forms_synonyms_accents_and_dates(self):
        save_news(ONE, [story(1), story(2, 'Coach sacked after three defeats', why='The third coach this season.'),
                        story(3, 'Kadıoğlu signs a new contract', why='Stability on the left.', about=['Ferdi Kadıoğlu'])], NOW)
        found = lambda **options: [item['date'] for item in find_news(ONE, **options)]
        self.assertEqual(found(words='injury'), [])
        self.assertEqual(found(words='injuries OR injured'), ['2026-12-01'])
        self.assertEqual(found(words='coaches'), ['2026-12-02'])
        self.assertEqual(found(words='signing'), ['2026-12-03'])
        for words in ('kadioglu', 'Kadıoğlu', '"new contract"', 'new AND contract', 'contract ferdi'):
            self.assertEqual(found(words=words), ['2026-12-03'], words)
        for words in ('"contract new"', "striker's (drop", 'contract NOT new', 'coach contract'):
            self.assertEqual(found(words=words), [], words)
        self.assertEqual(found(since='2026-12-02', until='2026-12-02'), ['2026-12-02'])
        with self.assertRaisesRegex(ValueError, 'Cannot read'):
            find_news(ONE, words='OR')

    def test_best_match_comes_first_and_equal_ones_by_date(self):
        save_news(ONE, [story(1, 'Coach backs his coach', why='The coach stays.'), story(2, 'Coach speaks'), story(3, 'New coach')], NOW)
        self.assertEqual([item['date'] for item in find_news(ONE, words='coach')], ['2026-12-01', '2026-12-03', '2026-12-02'])

    def test_changed_title_replaces_the_searchable_text(self):
        save_news(ONE, [story(1)], NOW)
        save_news(ONE, [story(1, 'Goalkeeper returns')], NOW)
        self.assertEqual(find_news(words='striker'), [])
        self.assertEqual(len(find_news(words='goalkeeper')), 1)

    def test_word_forms_share_a_stem(self):
        for words in (('injury', 'injuries'), ('sign', 'signs', 'signed', 'signing'), ('plan', 'planned'), ('agree', 'agreed'), ('loss', 'losses'),
                      ('replace', 'replacement', 'replaced'), ('appoint', 'appointment'), ('score', 'scored', 'scores')):
            self.assertEqual(len({news.stem(word) for word in words}), 1, words)
        self.assertNotEqual(news.stem('former'), news.stem('form'))


class TeamTexts(SmallCache):
    def test_morale_review_also_saves_its_stories(self):
        save_text(ONE, 'morale', dict(updated='2026-12-20', news=[story(1)], conclusion='Good'))
        save_text(ONE, 'morale', dict(updated='2026-12-27', news=[story(2)], conclusion='Better'))
        self.assertEqual(team_text(ONE, 'morale')['conclusion'], 'Better')
        self.assertEqual([item['is_current'] for item in stored_news(ONE)], [True, False])
        self.assertIsNone(team_text(TWO, 'morale'))

    def test_review_older_than_the_stored_one_is_refused(self):
        save_text(ONE, 'morale', dict(updated='2026-12-27', news=[story(2)]))
        with self.assertRaisesRegex(ValueError, '2026-12-27 is newer'):
            save_text(ONE, 'morale', dict(updated='2026-12-10', news=[story(1)]))
        self.assertEqual(len(stored_news(ONE)), 1)

    def test_only_english_text_is_stored(self):
        require_english('Arsenal, Kadıoğlu')
        with self.assertRaises(ValueError):
            save_text(ONE, 'profile', chr(1040))
        self.assertFalse(text_file(ONE, 'profile').exists())

    def test_refused_review_leaves_the_news_untouched(self):
        save_text(ONE, 'morale', dict(updated='2026-12-20', news=[story(1)], conclusion='Good'))
        before = {file.name: file.read_bytes() for file in text_file(ONE, 'morale').parent.iterdir()}
        for change in (dict(conclusion=chr(1040)), dict(news=[story(2)], players={'p0': {'why': chr(1040)}})):
            with self.assertRaisesRegex(ValueError, 'English'):
                save_text(ONE, 'morale', {**dict(updated='2026-12-27', news=[story(2)], conclusion='Better'), **change})
        self.assertEqual({file.name: file.read_bytes() for file in text_file(ONE, 'morale').parent.iterdir()}, before)

    def test_interrupted_write_keeps_the_old_file(self):
        save_text(ONE, 'profile', '# Old')
        with mock.patch('pathlib.Path.replace', side_effect=OSError('disk')), self.assertRaises(OSError):
            save_text(ONE, 'profile', '# New')
        self.assertEqual(team_text(ONE, 'profile'), '# Old\n')


class FrozenRuns(SmallCache):
    def save(self, match_id='91', kickoff='2026-12-29', **changes):
        return save_run(match_id, '2026-12-28', kickoff, {'pick': None, **changes}, 'Report')

    def test_runs_are_numbered_and_read_back(self):
        self.assertEqual([self.save(), self.save(odds=2.1)], [1, 2])
        self.assertEqual((load_run(2)['evidence'], load_run(2)['report']), ({'pick': None, 'odds': 2.1}, 'Report'))
        with self.assertRaisesRegex(ValueError, 'No saved forecast run 3'):
            load_run(3)

    def test_existing_run_is_never_overwritten(self):
        self.save()
        before = runs.run_file(1).read_bytes()
        with mock.patch.object(runs, 'run_ids', return_value=[]):
            self.assertEqual(self.save(odds=9), 2)
        self.assertEqual(runs.run_file(1).read_bytes(), before)
        with self.assertRaises(FileExistsError):
            files.create(runs.run_file(1), '{}')
        self.assertEqual(sorted(file.name for file in runs.RUNS.iterdir()), ['1.json', '2.json'])

    def test_only_the_last_run_of_a_match_counts(self):
        for match_id, kickoff in (('91', '2026-12-29'), ('92', '2026-12-28'), ('91', '2026-12-29')):
            self.save(match_id, kickoff)
        self.assertEqual([run['id'] for run in last_runs()], [2, 3])


class StoredProject(TestCase):
    """The stored texts, news, runs and tactics must stay complete."""

    def test_every_club_has_its_texts_and_news(self):
        self.assertEqual([club.name for club in CLUBS if not all(text_file(club, kind).is_file() for kind in ('profile', 'coach', 'morale'))], [])
        self.assertGreaterEqual(sum(len(stored_news(club)) for club in CLUBS), 376)

    def test_runs_are_complete(self):
        self.assertEqual(run_ids()[:9], list(range(1, 10)))
        for run_id in run_ids():
            self.assertLess(load_run(run_id)['observed_at'], load_run(run_id)['kickoff'])

    def test_every_formation_and_style_is_described(self):
        folder = ROOT / 'docs' / 'tactics'
        described = {file.stem for file in folder.glob('*.md')} - {'README', 'formations', 'styles'}
        self.assertEqual(described, {'3-4-2-1', '3-4-3', '3-5-2', '4-1-4-1', '4-2-3-1', '4-3-3', '4-4-2', '5-3-2', '5-4-1', 'counter-attack',
                                     'direct-play', 'high-press', 'low-block', 'possession', 'set-pieces'})

    def test_links_page_names_only_allowed_outlets(self):
        self.assertEqual(links.outlet_problems(), [])


if __name__ == '__main__':
    main()
