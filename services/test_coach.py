from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest import TestCase, main, mock
import json
import tempfile

from services.forecast import brief
from services.match_data import coaches
from services.match_data.clubs import find_club
from services.model import coach
from services.team_docs import __main__ as team_docs
from services.team_docs import coach as page
from services.team_docs.structure import TEMPLATES, file_problems
from services.test_match_data import raw_match

TODAY = date(2026, 12, 27)
NOW = coaches.Coach('77', 'Enzo Example', '2026-07-01', '1980-02-10')


def spell(**changes):
    item = {'club': 'Leicester', 'team_id': '13', 'from': '2023-07-01', 'to': '2024-06-01', 'role': 'head coach',
            'formation': '4-3-3', 'summary': 'Won the league', 'url': 'https://en.wikipedia.org/wiki/Example'}
    return {**item, **changes}


def description(**changes):
    data = {'updated': TODAY.isoformat(), 'coach': 'Enzo Example', 'coach_id': '77', 'career': [spell(), spell(club='City', team_id='43', **{'from': '2026-07-01', 'to': None})],
            'style': [{'text': 'Plays on the ground.', 'url': 'https://www.coachesvoice.com/a'}], 'conclusion': 'Conclusion.'}
    return {**data, **changes}


def played(match_id, home, away, goals, team, formation='4-2-3-1', rival_coach='5', day='2026-10-01'):
    match = raw_match(matchId=match_id, kickoff=f'{day} 20:00:00', homeTeam={'id': home, 'name': home, 'score': goals[0]},
                      awayTeam={'id': away, 'name': away, 'score': goals[1]})
    return coaches.CoachMatch(match, team, formation, '4-4-2', rival_coach, 'Rival')


def profile(data=None, stranger=''):
    earlier = [played('1', '13', '3', (0, 2), '13', '4-3-3', day='2023-10-01')]
    now = [played('2', '43', '3', (2, 1), '43'), played('3', '4', '43', (0, 3), '43', day='2026-11-01'), played('4', '43', '500', (1, 1), '43', '')]
    return coach.Profile(NOW, [
        coach.Spell('Leicester', '13', date(2023, 7, 1), date(2024, 6, 1), 'head coach', '4-3-3', 'Won the league', 'https://a.test', earlier),
        coach.Spell('Al-Ahli', '', date(2024, 7, 1), date(2026, 6, 1), 'head coach', '4-4-2', 'Cup', 'https://b.test', []),
        coach.Spell('City', '43', date(2026, 7, 1), None, 'head coach', '4-2-3-1', 'Second', 'https://c.test', now)], data, stranger)


class Data(TestCase):
    def test_only_matches_with_this_coach_are_kept(self):
        matches = [raw_match(matchId=str(index), homeTeam={'id': '8', 'name': 'Chelsea', 'score': 1}) for index in range(3)]
        sides = {'0': '77', '1': '99', '2': '77'}
        with mock.patch.object(coaches, 'fetch_matches', return_value=matches), mock.patch.object(coaches, 'home_grounds', return_value={}), \
                mock.patch.object(coaches, 'match_sides', side_effect=lambda match: {
                    'home': (sides[match.id], 'A', '4-3-3'), 'away': ('5', 'B', '')}):
            found = coaches.spell_matches('77', '8', date(2024, 7, 1), date(2025, 5, 1))
        self.assertEqual([(one.match.id, one.formation, one.rival_id) for one in found], [('0', '4-3-3', '5'), ('2', '4-3-3', '5')])

    def sheets(self, matches, named):
        """Replace the source: matches of any club in the season, and the coach each home sheet names."""
        patches = [mock.patch.object(coaches, 'fetch_matches', side_effect=lambda query, season: [
                       match for match in matches if coaches.season_of(match.kickoff.date()) == season and query == f'team={match.home_id}']),
                   mock.patch.object(coaches, 'home_grounds', return_value={}), mock.patch.object(coaches, 'league_history', return_value=matches),
                   mock.patch.object(coaches, 'match_sides', side_effect=lambda match: {
                       'home': (named[match.id], 'A', '4-3-3'), 'away': ('5', 'B', '')})]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def home_match(self, match_id, team_id, day):
        return raw_match(matchId=match_id, kickoff=f'{day} 20:00:00', homeTeam={'id': team_id, 'name': f'Club {team_id}', 'score': 1})

    def test_unnamed_coach_is_told_by_exact_dates_only(self):
        self.sheets([self.home_match('in', '8', '2024-10-01'), self.home_match('late', '8', '2025-01-10'), self.home_match('named', '8', '2024-11-01'),
                     self.home_match('other', '8', '2024-12-01')], {'in': '', 'late': '', 'named': '77', 'other': '99'})
        start, end = date(2024, 7, 1), date(2025, 1, 1)
        exact = coaches.spell_matches('77', '8', start, end, has_exact_dates=True)
        self.assertEqual({one.match.id: one.is_dated for one in exact}, {'in': True, 'named': False})
        self.assertEqual([one.match.id for one in coaches.spell_matches('77', '8', start, end)], ['named'])

    def test_two_jobs_at_one_club_do_not_share_matches(self):
        self.sheets([self.home_match('first', '8', '2024-10-01'), self.home_match('second', '8', '2025-03-01')], {'first': '77', 'second': '77'})
        jobs = [(date(2024, 9, 1), date(2024, 12, 1)), (date(2025, 2, 1), None)]
        self.assertEqual([[one.match.id for one in coaches.spell_matches('77', '8', *job, has_exact_dates=True)] for job in jobs], [['first'], ['second']])

    def test_undescribed_career_is_read_from_team_sheets(self):
        self.sheets([self.home_match('1', '13', '2024-10-01'), self.home_match('2', '13', '2025-02-01'), self.home_match('3', '13', '2025-03-01'),
                     self.home_match('4', '43', '2026-08-20')], {'1': '77', '2': '77', '3': '99', '4': '77'})
        found = [(one['club'], one['team_id'], one['from'], one['to']) for one in coach.known_career(find_club('manchester-city'), NOW)]
        self.assertEqual(found, [('Club 13', '13', '2024-10-01', '2025-02-01'), ('Manchester City', '43', '2026-07-01', None)])
        with mock.patch.object(coach, 'current_coach', return_value=NOW):
            career = coach.profile(find_club('manchester-city'))
        self.assertEqual([one.match.id for one in career.matches], ['1', '2', '4'])
        self.assertEqual([spell.has_exact_dates for spell in career.spells], [False, True])

    def test_clubs_are_found_by_any_of_their_names(self):
        raw = {'homeTeam': {'id': '39', 'name': 'Wolverhampton Wanderers', 'shortName': 'Wolves'}, 'awayTeam': {'id': '857', 'name': 'FC Salzburg'}}
        with mock.patch.object(coaches, 'fetch_raw_matches', return_value=[raw]):
            self.assertEqual([coaches.find_teams(text) for text in ('wolverhampton', 'Wolves', 'salzburg', 'Manchester City', 'manchester city')],
                             [{'39': 'Wolverhampton Wanderers'}] * 2 + [{'857': 'FC Salzburg'}] + [{'43': 'Manchester City'}] * 2)

    def test_friendlies_and_unfinished_matches_are_left_out(self):
        matches = [raw_match(competition='Friendly'), raw_match(period='PreMatch')]
        with mock.patch.object(coaches, 'fetch_matches', return_value=matches), mock.patch.object(coaches, 'home_grounds', return_value={}):
            self.assertEqual(coaches.spell_matches('77', '43', date(2026, 7, 1), None), [])

    def test_season_starts_in_july(self):
        self.assertEqual((coaches.season_of(date(2026, 6, 30)), coaches.season_of(date(2026, 7, 1))), (2025, 2026))

    def test_active_manager_is_chosen(self):
        def raw(coach_id, active, joined):
            return {'id': coach_id, 'activelyManaging': active, 'name': {'first': 'A', 'last': coach_id}, 'dates': {'joinedClub': joined}}
        rows = [raw('old', None, '2020-01-01'), raw('new', '43', '2026-07-01'), raw('other', '4', '2026-08-01')]
        with mock.patch.object(coaches, 'season_managers', return_value=rows):
            self.assertEqual(coaches.current_coach(find_club('manchester-city')).id, 'new')
            self.assertIsNone(coaches.current_coach(find_club('hull-city')))


class Description(TestCase):
    def test_correct_file_has_no_problems(self):
        self.assertEqual(coach.problems(description(), TODAY), [])
        self.assertEqual(coach.problems(description(career=[spell(team_id=None), spell(**{'from': '2026-07-01', 'to': None})]), TODAY), [])

    def test_every_mistake_is_named(self):
        career = [spell(url=''), spell(url='https://www.bbc.co.uk/a'), spell(**{'from': 'in summer'}), spell(to='2022-01-01'), spell(team_id=13), 'club']
        found = '\n'.join(coach.problems(description(career=career, style=[{'text': 'No link'}], conclusion='', updated='2027-05-01'), TODAY))
        for expected in ('spell 1: missing fields url', 'spell 2: site blocks', 'spell 3: dates must', 'spell 4: end before', 'spell 5: team_id',
                         'spell 6: must be', 'style 1: requires a link', 'missing conclusion', 'date in the future'):
            self.assertIn(expected, found)

    def test_order_and_the_open_end_are_checked(self):
        backwards = [spell(**{'from': '2026-07-01', 'to': '2026-08-01'}), spell(to=None)]
        self.assertIn('oldest to newest', '\n'.join(coach.problems(description(career=backwards), TODAY)))
        self.assertIn('only the last', '\n'.join(coach.problems(description(career=[spell(to=None), spell(**{'from': '2025-07-01', 'to': '2026-01-01'})]), TODAY)))

    def test_present_job_and_days_are_checked(self):
        now = spell(club='City', team_id='43', **{'from': '2026-07-01', 'to': None})
        for career, expected in (([spell(), {**now, 'team_id': None}], 'current club'), ([spell(), {**now, 'team_id': '4'}], 'current club'),
                                 ([spell(to='2026-08-01'), now], 'must not overlap'), ([spell(), {**now, 'from': '2027-02-01'}], 'in the future')):
            self.assertIn(expected, '\n'.join(coach.problems(description(career=career), TODAY, team_id='43')))
        self.assertEqual(coach.problems(description(), TODAY, team_id='43'), [])

    def test_outlets_outside_the_list_are_refused(self):
        found = coach.problems(description(style=[{'text': 'Plays on the ground.', 'url': 'https://unknown.test/a'}]), TODAY)
        self.assertEqual(found, ['style 1: publisher unknown.test not in docs/sources.md, verify it and add it there'])

    def test_malformed_file_is_described_instead_of_crashing(self):
        for data in (None, [], {}, description(coach=7), description(coach=' '), description(coach_id=77), description(career=None), description(career=[]), description(style='text'), description(updated=None)):
            self.assertTrue(coach.problems(data, TODAY), data)

    def test_wrong_file_is_refused_and_a_missing_one_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(coach.load(find_club('hull-city'), folder))
            (Path(folder) / 'coach.json').write_text(json.dumps(description(career=[])), encoding='utf-8')
            with self.assertRaisesRegex(coach.CoachError, 'career'):
                coach.load(find_club('hull-city'), folder)


class ProfileOfCoach(TestCase):
    def test_description_of_another_coach_is_not_used(self):
        with mock.patch.object(coach, 'current_coach', return_value=NOW), mock.patch.object(coach, 'known_career', return_value=[]), \
                mock.patch.object(coach, 'spell_matches', return_value=[]):
            found = coach.profile(find_club('manchester-city'), description(coach='Pep Example', coach_id='78'))
            same = coach.profile(find_club('manchester-city'), description(coach='Enzó Example'))
        self.assertEqual((found.stranger, found.data, found.spells), ('Pep Example', None, []))
        self.assertEqual((same.stranger, len(same.spells)), ('', 2))

    def test_results_follow_the_club_he_had_then(self):
        found = profile()
        total = coach.results(found.matches)
        self.assertEqual((total.won, total.drawn, total.lost, total.scored, total.conceded), (2, 1, 1, 6, 4))
        self.assertEqual([one.match.id for one in coach.against(found.matches, '3')], ['2', '1'])
        self.assertEqual(coach.results(coach.against(found.matches, '3')).points, 3)

    def test_formations_leave_out_unnamed_ones(self):
        groups = coach.formation_groups(profile().matches)
        self.assertEqual({formation: len(matches) for formation, matches in groups}, {'4-2-3-1': 2, '4-3-3': 1})

    def test_small_samples_show_no_surplus(self):
        self.assertEqual(coach.surplus_text([1.0, 2.0], 1.6), '—')
        self.assertEqual(coach.surplus_text([1.0, 1.0, 1.0, 1.0], 1.6), '+1.00 ± 0.80')
        self.assertEqual(coach.surplus_text([4.0, -4.0, 4.0, -4.0], 1.6), '0.00 ± 2.00')
        self.assertTrue(coach.surplus_text([-0.004] * 4, 1.6).startswith('0.00'))

    def test_age_of_the_description_is_counted_in_matches(self):
        self.assertEqual([profile(description(updated=day)).played_since for day in ('2026-10-01', '2026-10-02', '2026-12-27')], [3, 1, 0])


class Page(TestCase):
    def render(self, found, data=None):
        with mock.patch.object(page, 'load', return_value=data), mock.patch.object(page, 'profile', return_value=found), \
                mock.patch.object(page, 'surplus', return_value=[]), mock.patch.object(page, 'usual_spread', return_value=1.6):
            return page.render(find_club('manchester-city'))

    def test_sections_and_columns_match_the_template(self):
        template = (TEMPLATES / 'coach.md').read_text(encoding='utf-8')
        for found in (profile(description()), profile(), profile(stranger='Pep Other'), None):
            self.assertEqual(file_problems('coach.md', template, self.render(found)), [])

    def test_gaps_are_named(self):
        text = self.render(profile(description()))
        for expected in ('| Al-Ahli | 01.07.2024 – 01.06.2026 | head coach | no data |', 'League Cup | 4-3-3 | 4-3-3 | [Won the league]', 'Matches without a formation (1) are excluded from this table',
                         'has not faced: Aston Villa', 'Plays on the ground. [Source]'):
            self.assertIn(expected, text)
        self.assertIn('another coach, Pep Other', self.render(profile(stranger='Pep Other')))
        self.assertIn('No profile yet', self.render(profile()))
        self.assertIn('only Premier League clubs since 2021/22', self.render(profile(stranger='Pep Other')))
        self.assertIn('Matches played since then: 1', self.render(profile(description(updated='2026-10-15'))))

    def test_equal_formations_share_the_first_place(self):
        self.assertEqual(page.main_formations([('4-3-3', [1, 2]), ('3-4-3', [3, 4]), ('4-4-2', [5])]), '4-3-3, 3-4-3')
        self.assertEqual(page.main_formations([]), '—')

    def test_estimate_names_its_own_matches(self):
        with mock.patch.object(page, 'usual_spread', return_value=1.6), mock.patch.object(page, 'surplus', return_value=[1.0] * 4):
            self.assertEqual((page.extra([1] * 4), page.extra([1] * 9)), ('+1.00 ± 0.80', '+1.00 ± 0.80, matches 4'))

    def test_matches_told_by_dates_are_counted_aloud(self):
        found = profile(description())
        found.spells[-1].matches[0] = replace(found.spells[-1].matches[0], is_dated=True)
        self.assertIn('Matches attributed by employment dates because the coach was unnamed — 1', self.render(found))

    def test_wrong_file_leaves_the_team_folder_untouched(self):
        pages = [('form.md', 'form', mock.Mock(render=lambda club: 'new')), ('coach.md', 'coach', mock.Mock(render=mock.Mock(side_effect=coach.CoachError('broken'))))]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(team_docs, 'refresh'), mock.patch.object(team_docs, 'TEAMS', Path(folder)), mock.patch.object(team_docs, 'PAGES', pages):
            with self.assertRaisesRegex(SystemExit, 'No files changed. broken'):
                team_docs.main(['manchester-city'])
            self.assertEqual(list(Path(folder).iterdir()), [])


class Brief(TestCase):
    def test_coaches_are_compared_even_with_a_broken_file(self):
        teams = [mock.Mock(club=find_club('manchester-city')), mock.Mock(club=find_club('arsenal'))]
        with mock.patch.object(brief, 'load_coach', side_effect=coach.CoachError('broken')), \
                mock.patch.object(brief, 'profile', side_effect=[profile(), None]):
            text = brief.coaches_text(teams)
        self.assertIn('4-2-3-1 — 100%', text)
        self.assertIn('1-0-1, goals 2:3', text)
        self.assertIn('unavailable from source', text)
        self.assertIn('coach.json contains errors', text)
        self.assertIn('coach unknown', text)

    def test_reason_for_a_missing_description_is_named(self):
        team = mock.Mock(club=find_club('manchester-city'))
        with mock.patch.object(brief, 'load_coach', return_value=None):
            for found, expected in ((profile(stranger='Pep Other'), 'another coach, Pep Other'), (profile(), 'not yet documented'),
                                    (profile(description(updated='2026-10-15')), 'matches played since then: 1')):
                with mock.patch.object(brief, 'profile', return_value=found):
                    self.assertIn(expected, brief.coach_profile(team)[1])


if __name__ == '__main__':
    main()
