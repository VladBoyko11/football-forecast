"""Team texts and frozen forecast runs as files."""
from pathlib import Path
from unittest import TestCase, main, mock
import tempfile

from services.checks import links
from services.context import files, runs
from services.context.files import require_english
from services.context.runs import last_runs, load_run, run_ids, save_run
from services.context.texts import save_text, team_text, text_file
from services.match_data.clubs import CLUBS
from services.match_data.source import ROOT
from services.test_readers import SmallCache

ONE, TWO = CLUBS[:2]


class Links(TestCase):
    def test_a_past_forecast_may_refer_to_a_section_that_is_gone(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(links, 'printed_anchors', return_value=frozenset({'summary'})):
            root = Path(folder).resolve()
            (root / 'forecasts').mkdir()
            for day, count in (('2020-01-01', 1), ('2099-01-01', 2)):
                file = root / 'forecasts' / f'{day}-arsenal-chelsea.md'
                file.write_text('[old](team:arsenal/profile#absences) [form](team:arsenal/form#summary) [gone](gone.md)', encoding='utf-8')
                self.assertEqual(len(links.problems(file, root)), count, day)


class TeamTexts(SmallCache):
    def test_morale_review_is_a_local_file_outside_the_docs(self):
        save_text(ONE, 'morale', dict(updated='2026-12-20', news=[], conclusion='Good'))
        save_text(ONE, 'morale', dict(updated='2026-12-27', news=[], conclusion='Better'))
        self.assertEqual(team_text(ONE, 'morale')['conclusion'], 'Better')
        self.assertIsNone(team_text(TWO, 'morale'))
        self.assertEqual([file.name for file in files.REVIEWS.iterdir()], [f'{ONE.slug}.json'])
        self.assertFalse(files.TEAMS.exists())

    def test_review_older_than_the_stored_one_is_refused(self):
        for kind in ('coach', 'morale'):
            save_text(ONE, kind, dict(updated='2026-12-27', conclusion='New'))
            with self.assertRaisesRegex(ValueError, '2026-12-27 is newer'):
                save_text(ONE, kind, dict(updated='2026-12-10', conclusion='Old'))
            self.assertEqual(team_text(ONE, kind)['conclusion'], 'New')

    def test_only_english_text_is_stored(self):
        require_english('Arsenal, Kadıoğlu')
        with self.assertRaises(ValueError):
            save_text(ONE, 'profile', chr(1040))
        self.assertFalse(text_file(ONE, 'profile').exists())

    def test_refused_review_leaves_the_file_untouched(self):
        save_text(ONE, 'morale', dict(updated='2026-12-20', conclusion='Good'))
        with self.assertRaisesRegex(ValueError, 'English'):
            save_text(ONE, 'morale', dict(updated='2026-12-27', conclusion=chr(1040)))
        self.assertEqual(team_text(ONE, 'morale')['conclusion'], 'Good')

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
    """The stored texts, runs and tactics must stay complete, and nothing that changes before a match may join them."""

    def test_every_club_has_only_its_two_lasting_texts(self):
        for club in CLUBS:
            self.assertEqual(sorted(file.name for file in (files.TEAMS / club.slug).iterdir()), ['coach.json', 'profile.md'], club.name)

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
