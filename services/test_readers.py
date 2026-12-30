"""Reading, refreshing and saving team data over a small folder of saved responses."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock
import io
import json
import os

from services.context import files, runs
from services.context.texts import save_text, team_text, text_file
from services.match_data import download, snapshots, source, stored
from services.match_data.clubs import CLUBS, find_club
from services.match_data.coaches import current_coach, match_sides
from services.match_data.history import league_chances, recent_matches, season_lines
from services.match_data.matches import CURRENT_SEASON, PAST_SEASONS, SEASONS, all_match_stats, league_matches, standing, team_matches
from services.match_data.memory import forget
from services.match_data.source import SourceError
from services.match_data.squads import all_match_rows, availability, match_lineup
from services.model import formations
from services.teams import __main__ as teams, events

HOME, AWAY = find_club('arsenal'), find_club('chelsea')
KICKOFF = datetime(CURRENT_SEASON, 9, 5, 14, tzinfo=timezone.utc)
PLAYERS = [f'p{index}' for index in range(11)]
SHAPE = [PLAYERS[:1], PLAYERS[1:5], PLAYERS[5:8], PLAYERS[8:]]
GROUND = 'Emirates Stadium, London'
PART = dict(position=1, played=1, won=1, drawn=0, lost=0, goalsFor=2, goalsAgainst=0, points=3)
PROFILE = '# Arsenal\n\n## Form\n\nGood.\n\n### Details\n\nMore.\n\n## Absences\n\nNone.\n'
EVENTS = {'homeTeam': {'goals': [{'playerId': 's1', 'assistPlayerId': 'p5', 'goalType': 'Goal'}], 'cards': [],
                       'subs': [{'playerOnId': 's1', 'playerOffId': 'p9', 'time': '60'}]}, 'awayTeam': {}}


def raw(match_id='1', home=HOME, away=AWAY, kickoff=KICKOFF, score=(2, 0), season=CURRENT_SEASON, **changes):
    """A match the way the source lists it, a Premier League one by default."""
    sides = [{'id': club.id, 'name': club.name, **({} if score is None else {'score': goals})} for club, goals in zip((home, away), score or (0, 0))]
    return {'matchId': match_id, 'kickoff': f'{kickoff:%Y-%m-%d %H:%M:%S}', 'kickoffTimezoneString': 'UTC', 'season': str(season),
            'competition': 'Premier League', 'competitionId': '8', 'period': 'PreMatch' if score is None else 'FullTime',
            'homeTeam': sides[0], 'awayTeam': sides[1], 'ground': GROUND, **changes}


def sheet(coach='77'):
    """A raw team sheet: eleven starters in a 4-3-3 and two substitutes."""
    names = [*PLAYERS, 's1', 's2']
    return {'formation': {'formation': '4-3-3', 'lineup': SHAPE}, 'managers': [{'id': coach, 'type': 'Manager', 'firstName': 'A', 'lastName': 'Coach'}],
            'players': [{'id': name, 'firstName': 'Player', 'lastName': name, 'position': 'Substitute' if name[0] == 's' else 'Midfielder',
                         'subPosition': 'Forward'} for name in names]}


def fantasy(code=9, team=HOME, position=4, **changes):
    return {**dict(code=code, id=int(code) + 100, team_code=int(team.id), web_name='N', first_name='A', second_name='N', element_type=position, status='a',
                news='', news_added=None, chance_of_playing_next_round=None, form='1.0', minutes=90, goals_scored=0, assists=0,
                expected_goals='0.1', expected_assists='0.2', yellow_cards=0, bps=10), **changes}


class SmallCache(TestCase):
    """A project with a temporary .cache and docs folder. Any request to a source fails the test."""

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        for patch in (mock.patch.object(source, 'CACHE', self.root / 'cache'), mock.patch.object(formations, 'CACHE', self.root / 'cache'),
                      mock.patch.object(files, 'TEAMS', self.root / 'teams'), mock.patch.object(files, 'REVIEWS', self.root / 'morale'),
                      mock.patch.object(stored, 'FOLDER', self.root / 'seasons'), mock.patch.object(runs, 'RUNS', self.root / 'runs'),
                      mock.patch.object(source, 'download', side_effect=SourceError('network used'))):
            patch.start()
            self.addCleanup(patch.stop)
        source.CACHE.mkdir()
        self.addCleanup(forget)
        forget()

    def respond(self, url, data):
        source.cache_file(url).write_text(json.dumps(data), encoding='utf-8')

    def respond_list(self, url, items):
        self.respond(url, {'data': items, 'pagination': {}})

    def save_schedules(self, matches, league=None):
        """Save the schedule of every club and of the league. The league can be newer than the clubs' own lists."""
        for season in SEASONS:
            played = [match for match in matches if match['season'] == str(season)]
            self.respond_list(snapshots.schedule_url('competition=8', season), [match for match in league or played if match['competitionId'] == '8'
                                                                               and match['season'] == str(season)])
            for club in CLUBS:
                self.respond_list(snapshots.schedule_url(f'team={club.id}', season),
                                  [match for match in played if club.id in (match['homeTeam']['id'], match['awayTeam']['id'])])
        forget()

    def save_match(self, match_id='1', stats=None, sheets=None, match_events=None, officials=None):
        for url, data in zip(snapshots.match_resources(match_id), (stats, sheets, match_events, officials)):
            if data is not None:
                self.respond(url, data)
        forget()

    def save_fantasy(self, players):
        self.respond(snapshots.fantasy_url(), {'elements': players})
        forget()

    def printed(self, module, *arguments):
        with redirect_stdout(io.StringIO()) as output:
            module.main(list(arguments))
        return output.getvalue().strip()


class SmallSeason(SmallCache):
    """One finished league match, its line-up, the table and the coach of the home club."""

    def setUp(self):
        super().setUp()
        self.save_schedules([raw()])
        self.save_match(stats=[{'teamId': HOME.id, 'stats': {'expectedGoals': 1.5}}], sheets={'home_team': sheet(), 'away_team': {}}, match_events=EVENTS)
        self.respond(snapshots.standings_url(CURRENT_SEASON), {'tables': [{'entries': [{'team': {'id': HOME.id}, 'overall': PART, 'home': PART, 'away': PART}]}]})
        self.respond_list(snapshots.managers_url(CURRENT_SEASON), [
            {'id': '77', 'activelyManaging': HOME.id, 'name': {'first': 'A', 'last': 'Coach'}, 'dates': {'joinedClub': '2025-07-01', 'birth': '1980-01-01'}}])
        forget()
        self.match, = league_matches(CURRENT_SEASON)


class Readers(SmallSeason):
    def test_match_table_and_coach_come_from_saved_responses(self):
        match, = team_matches(HOME.id, CURRENT_SEASON)
        self.assertEqual((match.kickoff, match.home, match.home_goals, match.is_league), (KICKOFF, 'Arsenal', 2, True))
        self.assertEqual(standing(HOME.id, CURRENT_SEASON)['overall']['goals_for'], 2)
        self.assertIsNone(standing(AWAY.id, CURRENT_SEASON))
        self.assertEqual(current_coach(HOME).id, '77')
        self.assertIsNone(current_coach(AWAY))

    def test_league_schedule_wins_over_an_older_club_schedule(self):
        self.save_schedules([raw(score=None)], league=[raw(score=(3, 1))])
        match, = team_matches(HOME.id, CURRENT_SEASON)
        self.assertEqual((match.finished, match.home_goals), (True, 3))

    def test_cup_match_away_from_the_league_ground_is_neutral_and_friendlies_are_left_out(self):
        cup = dict(competition='English League Cup', competitionId='2')
        self.save_schedules([raw(), raw('2', ground='Wembley Stadium, London', **cup), raw('3', **cup), raw('4', competition='Friendly', competitionId='34')])
        self.assertEqual({match.id: match.is_neutral for match in team_matches(HOME.id, CURRENT_SEASON)}, {'1': False, '2': True, '3': False})

    def test_side_without_statistics_is_absent_not_zero(self):
        self.assertEqual(all_match_stats([self.match])['1'], {'home': {'expectedGoals': 1.5}})

    def test_lineup_keeps_order_minutes_goals_and_bench(self):
        lineup = match_lineup(self.match, HOME.id)
        self.assertEqual([player.player_id for player in lineup.starters], PLAYERS)
        self.assertEqual({player.player_id: player.minutes for player in lineup.starters}['p9'], 60)
        substitute, = lineup.substitutes
        self.assertEqual((substitute.player_id, substitute.minutes, substitute.goals), ('s1', 30, 1))
        self.assertEqual(lineup.bench, {'s1', 's2'})
        self.assertFalse(match_lineup(self.match, AWAY.id).is_published)
        self.assertEqual(all_match_rows([self.match]), [[('4-3-3', SHAPE), ('', [])]])
        self.assertEqual(match_sides([self.match]), [{'home': ('77', 'A Coach', '4-3-3'), 'away': ('', '', '')}])

    def test_without_saved_events_a_starter_plays_the_whole_match(self):
        self.save_schedules([raw('2')])
        self.save_match('2', sheets={'home_team': sheet()})
        lineup = match_lineup(league_matches(CURRENT_SEASON)[0], HOME.id)
        self.assertEqual({player.minutes for player in lineup.starters}, {90})
        self.assertEqual(lineup.substitutes, [])

    def test_seasons_known_only_from_careers_stay_out_of_the_league(self):
        self.respond_list(snapshots.schedule_url(f'team={HOME.id}', 2013), [raw('9', season=2013)])
        self.assertEqual(league_matches(2013), [])
        self.assertEqual([match.id for match in team_matches(HOME.id, 2013)], ['9'])
        self.assertEqual(team_matches('900', 2013), [])

    def test_results_are_remembered_until_the_responses_change(self):
        self.respond_list(snapshots.schedule_url('competition=8', CURRENT_SEASON), [raw(score=(5, 5))])
        self.assertEqual(team_matches(HOME.id, CURRENT_SEASON)[0].home_goals, 2)
        forget()
        self.assertEqual(team_matches(HOME.id, CURRENT_SEASON)[0].home_goals, 5)


class Players(SmallCache):
    def test_expected_goals_come_from_the_archive_and_then_from_statistics(self):
        old = KICKOFF.replace(year=2024)
        self.save_schedules([raw('old', kickoff=old, season=2024), raw('new'), raw('half', AWAY, HOME)])
        for season in PAST_SEASONS:
            self.respond(snapshots.archive_url(season, 'players_raw'), [])
            self.respond(snapshots.archive_url(season, 'gws/merged_gw'), [])
        self.respond(snapshots.archive_url(2024, 'players_raw'), [
            {'id': index, 'code': index, 'team': index, 'team_code': club.id} for index, club in (('1', HOME), ('2', AWAY))])
        self.respond(snapshots.archive_url(2024, 'gws/merged_gw'), [
            {'element': own, 'fixture': '5', 'minutes': '90', 'was_home': place, 'opponent_team': rival, 'expected_goals': goals, 'kickoff_time': f'{old:%Y-%m-%d}T14:00:00Z'}
            for own, rival, place, goals in (('1', '2', 'True', '1.25'), ('2', '1', 'False', '0.5'))])
        self.save_match('new', stats=[{'teamId': HOME.id, 'stats': {'expectedGoals': 2.0}}, {'teamId': AWAY.id, 'stats': {'expectedGoals': 0.7}}])
        self.save_match('half', stats=[{'teamId': HOME.id, 'stats': {'expectedGoals': 2.0}}, {'teamId': AWAY.id, 'stats': {}}])
        self.assertEqual(league_chances(), {'old': (1.25, 0.5), 'new': (2.0, 0.7)})

    def test_player_without_a_position_is_left_out(self):
        self.respond(snapshots.fantasy_url(), {'elements': [fantasy(9), fantasy(10, position=5)]})
        self.assertEqual(list(season_lines(CURRENT_SEASON)), ['9'])
        self.assertAlmostEqual(season_lines(CURRENT_SEASON)['9'].creation, 0.3)
        self.assertEqual(set(availability(HOME.id)), {'9', '10'})

    def test_recent_matches_are_ordered_and_only_those_played(self):
        self.respond(snapshots.fantasy_url(), {'elements': [fantasy(9)]})
        rows = [dict(kickoff_time=day, minutes=minutes, bps=1, team_h_score=score) for day, minutes, score in (('3', 90, 1), ('1', 60, 0), ('2', 0, 0), ('4', 0, None))]
        self.respond(snapshots.player_url(109), {'history': rows})
        self.assertEqual([row['minutes'] for row in recent_matches('9')], [60, 90])
        self.assertEqual(recent_matches('404'), [])


class EmptyProject(SmallCache):
    def test_reading_without_data_names_the_command(self):
        for read in (lambda: team_matches(HOME.id, CURRENT_SEASON), lambda: teams.page(HOME, 'form'), lambda: current_coach(HOME)):
            with self.assertRaisesRegex(SourceError, r'services\.teams --refresh'):
                read()
        self.assertIn('download it with --refresh', teams.index())


class Commands(SmallSeason):
    def setUp(self):
        super().setUp()
        save_text(HOME, 'profile', PROFILE)

    def test_page_section_and_link_are_read_offline(self):
        self.assertTrue(self.printed(teams, 'arsenal').startswith('# Arsenal'))
        for arguments in (('arsenal', 'profile#form'), ('team:arsenal/profile#form',)):
            self.assertEqual(self.printed(teams, *arguments), '## Form\n\nGood.\n\n### Details\n\nMore.')

    def test_page_names_the_date_of_its_data(self):
        moment = datetime(2026, 9, 6, 7, 30, tzinfo=timezone.utc).timestamp()
        os.utime(source.cache_file(snapshots.schedule_url(f'team={HOME.id}', CURRENT_SEASON)), (moment, moment))
        self.assertIn('Data from 2026-09-06 07:30 UTC.', self.printed(teams, 'arsenal', 'form'))

    def test_page_warns_while_the_last_refresh_is_not_finished(self):
        source.mark_unfinished(['arsenal', 'chelsea'])
        second = self.printed(teams, 'arsenal', 'form').splitlines()[2]
        self.assertRegex(second, r'^Data from .* UTC\. The last refresh did not finish.*--refresh arsenal chelsea`\.$')
        self.assertIn('did not finish', self.printed(teams))
        source.mark_unfinished([])
        self.assertNotIn('did not finish', self.printed(teams, 'arsenal', 'form'))

    def test_unknown_names_list_the_valid_ones(self):
        for arguments, expected in ((('arsenal', 'shape'), 'Pages: profile, form'), (('arsenal', 'profile#goals'), 'Sections: arsenal, form')):
            with self.assertRaisesRegex(SystemExit, expected):
                self.printed(teams, *arguments)

    def save(self, kind, content):
        path = self.root / 'draft'
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding='utf-8')
        with mock.patch.object(teams, 'refresh'):
            return self.printed(teams, '--save', 'arsenal', kind, str(path))

    def test_text_with_errors_leaves_the_stored_file_untouched(self):
        before = text_file(HOME, 'profile').read_bytes()
        for kind, content, error in (('profile', '# Arsenal\n\n## Form\n', 'missing sections'), ('morale', {'news': []}, 'correct the morale'),
                                     ('coach', {'career': []}, 'career'), ('coach', '{', 'not valid JSON'), ('diary', 'x', 'Unknown text')):
            with self.assertRaisesRegex((SystemExit, ValueError), error):
                self.save(kind, content)
        self.assertEqual(text_file(HOME, 'profile').read_bytes(), before)
        self.assertEqual([file.name for file in text_file(HOME, 'profile').parent.iterdir()], ['profile.md'])

    def test_broken_link_is_not_stored(self):
        for link in ('team:arsenal/profile#nowhere', 'team:arsenal/shape', 'docs/tactics/park-the-bus.md', 'docs/tactics/low-block.md#nowhere', 'tactics:low-block'):
            with mock.patch.object(teams, 'profile_problems', return_value=[]), self.assertRaisesRegex(SystemExit, link):
                self.save('profile', f'# Arsenal\n\n[Text]({link})')
        self.assertEqual(team_text(HOME, 'profile'), PROFILE)

    def test_profile_links_fit_its_folder_and_are_printed_from_the_root(self):
        with mock.patch.object(files, 'TEAMS', files.ROOT / 'docs' / 'teams'), mock.patch('services.context.texts.write') as written:
            save_text(HOME, 'profile', '[Block](docs/tactics/low-block.md#strengths) [Form](team:arsenal/form)')
            self.assertEqual(written.call_args.args[1], '[Block](../../tactics/low-block.md#strengths) [Form](team:arsenal/form)\n')
        self.assertEqual(files.links_from_root(files.ROOT / 'docs' / 'teams' / 'arsenal', written.call_args.args[1]),
                         '[Block](docs/tactics/low-block.md#strengths) [Form](team:arsenal/form)\n')

    def test_new_profile_replaces_the_old_one_and_may_point_to_its_own_sections(self):
        with mock.patch.object(teams, 'profile_problems', return_value=[]):
            self.save('profile', '# Arsenal\n\n[Text](team:arsenal/profile#new)\n\n## New\n\n[Block](docs/tactics/low-block.md)')
        self.assertIn('## New', self.printed(teams, 'arsenal'))
        self.assertNotIn('Good.', self.printed(teams, 'arsenal'))

    def test_saved_coach_is_reported_even_when_the_refresh_fails(self):
        path = self.root / 'coach.json'
        path.write_text(json.dumps(dict(updated='2026-12-20', coach='A Coach', coach_id='77', conclusion='x', style=[], career=[])), encoding='utf-8')
        with mock.patch.object(teams, 'check'), mock.patch.object(teams, 'refresh', side_effect=SourceError('down')):
            printed = self.printed(teams, '--save', 'arsenal', 'coach', str(path))
        self.assertIn('coach saved', printed)
        self.assertIn('later: down', printed)
        self.assertEqual(team_text(HOME, 'coach')['coach_id'], '77')


class EventsPage(SmallCache):
    def test_totals_use_only_matches_known_for_both_sides(self):
        now = KICKOFF + timedelta(days=30)
        self.save_schedules([raw('1', score=(0, 0)), raw('2', kickoff=KICKOFF + timedelta(days=7), score=(0, 0)), raw('3', kickoff=now + timedelta(days=1), score=(0, 0)),
                             raw('4', kickoff=KICKOFF.replace(year=2023), season=2023, score=(0, 0))])
        self.save_match('1', stats=[{'teamId': club.id, 'stats': {'cornerTaken': corners}} for club, corners in ((HOME, 7), (AWAY, 3))])
        self.save_match('2', stats=[{'teamId': HOME.id, 'stats': {'cornerTaken': 4}}])
        text = events.render(HOME, now)
        self.assertIn('| Corners taken | 7 | 3 | 7.00 | 3.00 | 10.00 | 1 | 1 of 2 |', text)
        self.assertIn('| Yellow cards | — | — | — | — | — | — | 0 of 2 |', text)
        self.assertIn('4 : —', text)


class Refresh(SmallCache):
    def setUp(self):
        super().setUp()
        patch = mock.patch.object(download.facts, 'store')
        self.store = patch.start()
        self.addCleanup(patch.stop)
        seasons = mock.patch.object(download, 'are_seasons_readable', return_value=True)
        self.seasons = seasons.start()
        self.addCleanup(seasons.stop)

    def test_first_refresh_downloads_every_season_and_leaves_a_marker(self):
        with mock.patch.object(download, 'download') as wanted:
            download.refresh([HOME])
            download.refresh([HOME])
        self.assertEqual([call.args[:2] for call in wanted.call_args_list], [(CLUBS, True), ([HOME], False)])

    def test_lost_season_file_needs_every_season_again(self):
        download.complete_file().touch()
        self.seasons.return_value = False
        with mock.patch.object(download, 'download') as wanted:
            download.refresh([HOME])
        self.assertEqual(wanted.call_args.args[:2], (CLUBS, True))

    def test_interrupted_first_download_is_repeated(self):
        for _ in range(2):
            with mock.patch.object(download, 'download', side_effect=SourceError('https://site.test — HTTP 500')) as wanted:
                with self.assertRaisesRegex(SourceError, 'site.test'):
                    download.refresh([HOME])
            self.assertEqual(wanted.call_args.args[:2], (CLUBS, True))
        self.assertFalse(download.is_complete())

    def test_marker_stays_until_the_refresh_of_the_same_teams_succeeds(self):
        download.complete_file().touch()
        with mock.patch.object(download, 'download', side_effect=SourceError('down')), self.assertRaises(SourceError):
            download.refresh([HOME])
        self.assertEqual(source.unfinished_refresh(), ['arsenal'])
        with mock.patch.object(download, 'download', side_effect=lambda *_: self.assertEqual(source.unfinished_refresh(), ['arsenal', 'chelsea'])):
            download.refresh([AWAY])
        self.assertEqual(source.unfinished_refresh(), ['arsenal'])
        with mock.patch.object(download, 'download'):
            download.refresh([HOME])
        self.assertIsNone(source.unfinished_refresh())

    def test_expected_goals_are_not_stored_while_a_refresh_is_unfinished(self):
        self.save_schedules([raw('1', season=2025, kickoff=KICKOFF.replace(year=2025)), raw('2')])
        history = [*league_matches(2025), *league_matches(CURRENT_SEASON)]
        for patch in (mock.patch.object(formations, 'WARM_UP', 1), mock.patch.object(formations, 'SEASONS', (2025, CURRENT_SEASON))):
            patch.start()
            self.addCleanup(patch.stop)
        source.mark_unfinished(['arsenal'])
        unfinished = formations.expected_history(history, (CURRENT_SEASON,), {})
        self.assertEqual(list(unfinished), ['2'])
        self.assertFalse(formations.expected_file().exists())
        source.mark_unfinished([])
        self.assertEqual(formations.expected_history(history, (CURRENT_SEASON,), {}), unfinished)
        self.assertTrue(formations.expected_file().exists())

    def test_command_downloads_everything_again_even_after_a_complete_download(self):
        download.complete_file().touch()
        with mock.patch.object(download, 'download') as wanted, mock.patch('builtins.print'):
            download.main()
        self.assertEqual(wanted.call_args.args[:2], (CLUBS, True))
        self.assertTrue(download.is_complete())

    def test_post_match_refresh_asks_for_all_schedules_again(self):
        self.save_schedules([])
        download.complete_file().touch()
        asked = []
        with mock.patch('services.match_data.matches.fetch', side_effect=lambda url, **age: asked.append((url, age['max_age'])) or {'data': [], 'pagination': {}}), \
                mock.patch.object(download, 'download_details', side_effect=SourceError('enough')), self.assertRaises(SourceError):
            self.printed(teams, '--refresh', HOME.slug, AWAY.slug, '--fresh-schedule')
        self.assertEqual([age for _, age in asked], [0, 0, 0])
        for (url, _), query in zip(asked, ('competition=8', f'team={HOME.id}', f'team={AWAY.id}')):
            self.assertIn(query, url)

    def test_failed_source_keeps_the_saved_response(self):
        self.save_schedules([raw()])
        download.complete_file().touch()
        url = snapshots.schedule_url('competition=8', CURRENT_SEASON)
        os.utime(source.cache_file(url), (0, 0))
        with self.assertRaisesRegex(SourceError, 'network used'):
            download.refresh([HOME])
        self.assertEqual(league_matches(CURRENT_SEASON)[0].id, '1')

    def test_careers_of_the_stored_coach_name_the_seasons_to_download(self):
        career = [{'club': 'Old', 'team_id': '900', 'from': '2013-08-01', 'to': '2014-05-01'}, {'club': 'Unknown', 'team_id': None, 'from': '2015-08-01', 'to': None}]
        save_text(HOME, 'coach', dict(updated='2026-12-20', career=career))
        self.assertEqual(download.career_seasons([HOME, AWAY]), [('900', 2013)])

    def test_lineups_are_expected_only_around_the_kickoff(self):
        self.save_schedules([raw(str(hours), kickoff=KICKOFF + timedelta(hours=hours), score=None) for hours in (-4, -1, 2, 5)])
        found = download.expected_lineups(league_matches(CURRENT_SEASON), KICKOFF)
        self.assertEqual([match.id for match in found], ['-1', '2'])


if __name__ == '__main__':
    main()
