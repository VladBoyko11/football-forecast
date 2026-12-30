"""Facts of finished matches in docs/seasons: what is stored, when, and that readers see the same as in the responses."""
from datetime import timedelta
from unittest import main, mock
import json
import os

from services.match_data import download, facts, snapshots, source, stored
from services.match_data.history import season_lines
from services.match_data.matches import CURRENT_SEASON, PAST_SEASONS, league_matches, match_stats, referee, season_stats, standings
from services.match_data.memory import forget
from services.match_data.restarts import match_counts
from services.match_data.source import PREMIER_LEAGUE
from services.match_data.squads import match_lineups, match_sheets
from services.model import styles
from services.model.events import BIG_CHANCES, STATS
from services.test_readers import AWAY, EVENTS, HOME, KICKOFF, PART, PLAYERS, SmallCache, raw, sheet

OLD = KICKOFF.replace(year=PAST_SEASONS[0])
OFFICIALS = {'matchOfficials': [{'type': 'Referee', 'official': {'name': 'A Referee'}}]}
COMMENTARY = {'pagination': {}, 'data': [{'type': 'goal', 'team1': HOME.id, 'comment': 'Goal! A header following a corner.', 'timestamp': '2026-09-05 14:20:00'},
                                         {'type': 'goal', 'team1': HOME.id, 'comment': 'Goal! A shot into the corner.', 'timestamp': '2026-09-05 14:50:00'}]}
NAMED = dict(type='Yellow', time='70', playerId='p3')
FULL_EVENTS = {'homeTeam': {**EVENTS['homeTeam'], 'cards': [NAMED], 'goals': [{**EVENTS['homeTeam']['goals'][0], 'time': '48', 'period': 'FirstHalf', 'timestamp': 'x'}]},
               'awayTeam': {'goals': [], 'cards': [], 'subs': []}}


class StoredFacts(SmallCache):
    def setUp(self):
        super().setUp()
        sides = {'homeTeam': {'id': HOME.id, 'name': 'Arsenal', 'score': 2, 'halfTimeScore': 1}, 'awayTeam': {'id': AWAY.id, 'name': 'Chelsea', 'score': 0, 'halfTimeScore': 0}}
        self.save_schedules([raw('1', **sides)])
        self.save_match('1', stats=[{'teamId': HOME.id, 'stats': {'expectedGoals': 1.5, 'cornerTaken': 4, 'bigChanceScored': 1, 'unusedCount': 9}},
                                    {'teamId': AWAY.id, 'stats': {'expectedGoals': 0.4}}],
                        sheets={'home_team': sheet(), 'away_team': {}}, match_events=FULL_EVENTS, officials=OFFICIALS)
        self.respond(f'{PREMIER_LEAGUE}/v1/matches/1/commentary?_limit=100', COMMENTARY)
        self.match, = league_matches(CURRENT_SEASON)
        self.later = KICKOFF + timedelta(days=3)

    def age(self, moment):
        """Pretend that every response was downloaded at the moment."""
        for file in source.CACHE.glob('*.json'):
            os.utime(file, (moment.timestamp(), moment.timestamp()))
        forget()

    def read(self):
        forget()
        return (match_stats('1')[HOME.id]['expectedGoals'], match_stats('1')[HOME.id]['bigChanceScored'], match_counts(self.match), match_lineups('1'), match_sheets('1'), referee('1'))

    def stored(self):
        return json.loads(stored.season_file(CURRENT_SEASON).read_text(encoding='utf-8'))['matches']

    def test_readers_see_the_same_from_the_file_as_from_the_responses(self):
        self.age(self.later)
        before = self.read()
        self.assertEqual(facts.store(self.later)[CURRENT_SEASON], 1)
        for url in snapshots.match_resources('1'):
            source.cache_file(url).unlink()
        self.assertEqual(self.read(), before)
        self.assertEqual(before[2][HOME.id]['corner_goals'], 1)

    def test_cards_and_corners_survive_without_the_commentary_and_the_cache(self):
        source.cache_file(f'{PREMIER_LEAGUE}/v1/matches/1/commentary?_limit=100').unlink()
        self.age(self.later)
        known = match_counts(self.match)
        facts.store(self.later)
        self.assertIsNone(self.stored()[0]['counts'])
        for url in snapshots.match_resources('1'):
            source.cache_file(url).unlink()
        forget()
        self.assertEqual(match_counts(self.match), known)
        self.assertEqual((known[HOME.id]['yellow'], known[HOME.id]['corners_taken']), (1, 4))

    def test_season_file_that_cannot_be_read_asks_for_a_complete_download(self):
        self.age(self.later)
        for season in PAST_SEASONS:
            self.assertFalse(download.are_seasons_readable())
            stored.season_file(season).parent.mkdir(parents=True, exist_ok=True)
            stored.season_file(season).write_text(json.dumps(dict(statistics=list(stored.STATS), matches=[])), encoding='utf-8')
            forget()
        self.assertTrue(download.are_seasons_readable())
        facts.store(self.later)
        self.assertTrue(download.are_seasons_readable())
        file = stored.season_file(CURRENT_SEASON)
        file.write_text(file.read_text(encoding='utf-8').replace('"saves", ', ''), encoding='utf-8')
        forget()
        self.assertFalse(download.are_seasons_readable())

    def test_file_holds_half_time_minutes_and_only_needed_statistics(self):
        self.age(self.later)
        facts.store(self.later)
        match, = self.stored()
        self.assertEqual((match['half_time'], match['score'], match['referee']), ([1, 0], [2, 0], 'A Referee'))
        self.assertEqual(match['events']['homeTeam']['goals'][0], {'time': '48', 'period': 'FirstHalf', 'playerId': 's1', 'assistPlayerId': 'p5', 'goalType': 'Goal'})
        self.assertNotIn('unusedCount', match['stats'][HOME.id])

    def test_match_is_stored_only_two_days_after_the_kickoff(self):
        self.age(KICKOFF + timedelta(hours=3))
        self.assertEqual(facts.store(KICKOFF + timedelta(hours=40))[CURRENT_SEASON], 0)
        self.assertFalse(stored.season_file(CURRENT_SEASON).exists())

    def test_response_downloaded_too_early_is_not_stored_and_is_taken_later(self):
        self.age(self.later)
        early = source.cache_file(snapshots.match_resources('1')[0])
        os.utime(early, (KICKOFF.timestamp() + 7200,) * 2)
        facts.store(self.later)
        match, = self.stored()
        self.assertIsNone(match['stats'])
        self.assertIsNone(match['counts'])
        self.assertEqual(match['referee'], 'A Referee')
        self.assertFalse(facts.has_details(self.match))
        self.assertEqual(match_stats('1')[HOME.id]['expectedGoals'], 1.5)
        self.age(self.later)
        facts.store(self.later)
        self.assertEqual(self.stored()[0]['stats'][HOME.id]['expectedGoals'], 1.5)
        self.assertTrue(facts.has_details(self.match))

    def test_missing_commentary_leaves_the_counts_out(self):
        source.cache_file(f'{PREMIER_LEAGUE}/v1/matches/1/commentary?_limit=100').unlink()
        self.age(self.later)
        facts.store(self.later)
        self.assertIsNone(self.stored()[0]['counts'])

    def test_stored_match_is_not_downloaded_again(self):
        self.age(self.later)
        facts.store(self.later)
        for file in list(source.CACHE.glob('*.json')):
            file.unlink()
        with mock.patch.object(download, 'expected_lineups', return_value=[]):
            download.download_details([self.match])

    def test_file_with_fewer_statistics_is_ignored_and_written_again(self):
        self.age(self.later)
        facts.store(self.later)
        file = stored.season_file(CURRENT_SEASON)
        file.write_text(file.read_text(encoding='utf-8').replace('"saves", ', ''), encoding='utf-8')
        forget()
        self.assertEqual(stored.stored_matches(), {})
        facts.store(self.later)
        self.assertIn('"saves", ', file.read_text(encoding='utf-8'))

    def test_completed_season_keeps_the_table_totals_and_players(self):
        season = PAST_SEASONS[0]
        self.save_schedules([raw('old', kickoff=OLD, season=season)])
        table = {'tables': [{'entries': [{'team': {'id': HOME.id}, 'overall': PART, 'home': PART, 'away': PART}]}]}
        player = dict(code='9', element_type='4', minutes='900', bps='200', expected_goals='3.5', expected_assists='1.5')
        self.respond(snapshots.standings_url(season), table)
        self.respond(snapshots.totals_url(HOME.id, season), {'stats': {'gamesPlayed': 38, 'goals': 80, 'unusedTotal': 1}})
        self.respond(snapshots.archive_url(season, 'players_raw'), [player])
        after = facts.season_settled(season) + timedelta(days=1)
        self.age(after)
        before = standings(season), season_lines(season)
        facts.store(after)
        self.assertEqual((facts.whole_table(season), facts.whole_totals(season)), (standings(season), {}))
        for file in list(source.CACHE.glob('*.json')):
            file.unlink()
        self.assertEqual((standings(season), season_lines(season)), before)
        self.assertEqual(season_stats(HOME.id, season), {'gamesPlayed': 38, 'goals': 80})

    def test_table_without_a_club_is_looked_up_again_and_kept_until_then(self):
        season = PAST_SEASONS[0]
        self.save_schedules([raw('old', kickoff=OLD, season=season)])
        file, part_of = stored.season_file(season), {'9': {'overall': {'position': 1}}}
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(dict(statistics=list(stored.STATS), table=part_of, matches=[])), encoding='utf-8')
        after = facts.season_settled(season) + timedelta(days=1)
        self.age(after)
        facts.store(after)
        self.assertEqual((standings(season), facts.whole_table(season)), (part_of, None))
        self.respond(snapshots.standings_url(season), {'tables': [{'entries': [{'team': {'id': HOME.id}, 'overall': PART, 'home': PART, 'away': PART}]}]})
        self.age(after)
        facts.store(after)
        self.assertEqual(list(standings(season)), [HOME.id])

    def test_overview_names_the_state_of_the_last_matches(self):
        self.age(self.later)
        self.assertIn('| 05.09.2026 | Premier League | Arsenal 2:0 Chelsea | not stored, run --refresh |', facts.overview([HOME], self.later))
        self.assertIn('waits until', facts.overview([HOME], KICKOFF + timedelta(hours=5)))
        facts.store(self.later)
        self.assertIn('| Arsenal 2:0 Chelsea | stored |', facts.overview([HOME], self.later))


class Asked(dict):
    """Remember which statistics are read."""

    def __init__(self):
        super().__init__()
        self.names = set()

    def get(self, name, default=None):
        self.names.add(name)
        return 1


class NeededStatistics(SmallCache):
    def test_every_statistic_the_models_read_is_stored(self):
        asked = Asked()
        for metric in styles.METRICS.values():
            metric.count(asked, asked)
        self.assertLessEqual(asked.names | set(STATS.values()) | set(BIG_CHANCES), set(stored.STATS))
        self.assertEqual(len(PLAYERS), 11)


if __name__ == '__main__':
    main()
