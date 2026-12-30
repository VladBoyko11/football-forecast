"""Pre-match isolation, the notes of the analysts, frozen runs and their review."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase, main, mock
import contextlib
import io
import json

from services.context.runs import last_runs, load_run, run_ids
from services.forecast import __main__ as command, counts, local, notes, review
from services.match_data import snapshots, source
from services.match_data.clubs import find_club
from services.match_data.matches import CURRENT_SEASON, Match
from services.match_data.source import SourceError
from services.model.events import load_games
from services.model.markets import Priced
from services.test_events import WILD, season
from services.test_readers import AWAY, HOME, KICKOFF, SmallCache, fantasy, raw

UTC = timezone.utc
NOW = datetime(CURRENT_SEASON, 11, 2, 12, tzinfo=UTC)
CLUBS = find_club('arsenal'), find_club('chelsea')
FIXTURE = Match('91', NOW + timedelta(hours=2), CURRENT_SEASON, 'Premier League', True, False, False,
                '3', '8', 'Arsenal', 'Chelsea', None, None, None)
SOURCES = ['https://www.premierleague.com/en/news']
NOTE = dict(fixture_id=FIXTURE.id, observed_at=NOW.isoformat(), tempo='cautious', confidence='high', activity='passive', attacking_side='home', deep_side='away',
            summary='Chelsea wait in a low block.', alternate='An early goal opens the game.', sources=SOURCES)
REJECTED = dict(market='total_cards', selection='over', line=4.5, why='A lenient referee was appointed today.')
CARDS = dict(fixture_id=FIXTURE.id, observed_at=NOW.isoformat(), confidence='medium', summary='Both teams foul little.',
             risks='A derby can turn.', rejected=[REJECTED], sources=SOURCES)
CORNERS = dict(CARDS, summary='Arsenal win many corners.', risks='An early lead.', rejected=[])


def priced(market, selection, line, odds, chance):
    return Priced(market, selection, line, odds, chance, chance, chance, chance, chance * odds - 1)


BOOK = dict(source='https://betkings.com.ua/x', captured_at=NOW.isoformat(), kickoff_clock=None)
RANKED = [priced('total_cards', 'over', 4.5, 1.5, 0.7), priced('home_corners', 'over', 4.5, 1.5, 0.65), priced('total_goals', 'under', 3.5, 1.4, 0.6)]


class MatchCharacterNote(TestCase):
    def test_complete_note_is_accepted(self):
        self.assertEqual(notes.check_character(NOTE, FIXTURE, NOW), NOTE)
        self.assertIsNone(notes.check_character(None, FIXTURE, NOW))
        for call in (dict(activity='active', attacking_side='both', deep_side=None), dict(activity='mixed', attacking_side='both', deep_side=None),
                     dict(activity='mixed', attacking_side='away', deep_side=None), dict(activity='mixed', attacking_side='away', deep_side='home'),
                     dict(activity='mixed', attacking_side=None, deep_side=None)):
            self.assertIsNotNone(notes.check_character({**NOTE, **call}, FIXTURE, NOW), call)

    def test_call_that_contradicts_itself_names_the_field(self):
        for call, field in ((dict(activity='active', attacking_side='home', deep_side=None), 'attacking_side: an active game'),
                            (dict(activity='active', attacking_side='both', deep_side='away'), 'deep_side: must be null'),
                            (dict(activity='passive', attacking_side='both', deep_side=None), 'attacking_side: a passive game'),
                            (dict(activity='passive', attacking_side='home', deep_side=None), 'deep_side: must be away'),
                            (dict(activity='passive', attacking_side='away', deep_side='away'), 'deep_side: must be home'),
                            (dict(activity='mixed', attacking_side='home', deep_side='home'), 'deep_side: the attacking team'),
                            (dict(activity='lively'), 'activity: lively'), (dict(attacking_side='nobody'), 'attacking_side: nobody'),
                            (dict(activity='passive', attacking_side=None), 'attacking_side: a passive game'),
                            (dict(activity='active', attacking_side=None, deep_side=None), 'attacking_side: an active game')):
            with self.assertRaisesRegex(ValueError, field):
                notes.check_character({**NOTE, **call}, FIXTURE, NOW)

    def test_every_mistake_names_its_field(self):
        for change, field in ((dict(summary=chr(1040)), 'English'), (dict(sources=[]), 'sources'), (dict(sources=['https://example.org/x']), 'example.org'),
                              (dict(fixture_id='100'), 'fixture_id'), (dict(observed_at=FIXTURE.kickoff.isoformat()), 'observed_at'),
                              (dict(observed_at='2026-11-02T10:00:00'), 'observed_at'), (dict(observed_at=5), 'observed_at'), (dict(tempo='wild'), 'tempo'),
                              (dict(sources=['https://www.itfc.co.uk/news/1']), 'site blocks'), (dict(confidence='sure'), 'confidence'), (dict(deep_side='Chelsea'), 'deep_side'), (dict(means=[100, 0]), 'exactly these fields'),
                              (dict(summary='x' * 701), 'summary'), (dict(alternate=' '), 'alternate')):
            with self.assertRaisesRegex(ValueError, field):
                notes.check_character({**NOTE, **change}, FIXTURE, NOW)


class CountNotes(TestCase):
    def test_complete_notes_are_accepted(self):
        self.assertEqual(notes.check_counts('cards', CARDS, FIXTURE, NOW), CARDS)
        self.assertIsNone(notes.check_counts('corners', None, FIXTURE, NOW))
        for rejection in (dict(REJECTED, line=None), dict(REJECTED, market='cards_1x2', selection='draw', line=None)):
            self.assertIsNotNone(notes.check_counts('cards', dict(CARDS, rejected=[rejection]), FIXTURE, NOW))

    def test_every_mistake_names_its_field(self):
        for change, field in ((dict(fixture_id='100'), 'fixture_id'), (dict(observed_at=FIXTURE.kickoff.isoformat()), 'observed_at'),
                              (dict(sources=['https://example.org/x']), 'sources: publisher example.org'), (dict(sources=['https://www.itfc.co.uk/news/1']), 'sources: site blocks'), (dict(risks=''), 'risks'),
                              (dict(confidence=None), 'confidence'), (dict(chance=0.9), 'exactly these fields'), (dict(rejected={}), 'rejected')):
            with self.assertRaisesRegex(ValueError, field):
                notes.check_counts('cards', {**CARDS, **change}, FIXTURE, NOW)

    def test_only_known_selections_of_the_own_markets_can_be_rejected(self):
        for change, field in ((dict(market='throw_ins'), 'rejected 1, market: throw_ins'), (dict(market='total_corners'), 'market'), (dict(market='total_goals'), 'market'),
                              (dict(market=['total_cards']), 'market'), (dict(selection='yes'), 'selection'), (dict(line=4), 'line'), (dict(line='4.5'), 'line'),
                              (dict(why=''), 'why'), (dict(odds=2), 'exactly these fields'), (dict(market='cards_1x2', selection='home', line=0.5), 'line')):
            with self.assertRaisesRegex(ValueError, field):
                notes.check_counts('cards', dict(CARDS, rejected=[{**REJECTED, **change}]), FIXTURE, NOW)


class BetWithAnalysts(TestCase):
    def bet(self, **found):
        return local.bet_text(RANKED, BOOK, CLUBS, (1, 1), counts={'cards': None, 'corners': None, **found})

    def test_rejected_selection_gives_way_to_the_next_one_with_the_reason(self):
        text = self.bet(cards=CARDS, corners=CORNERS)
        self.assertTrue(text.startswith('**Arsenal corners: over 4.5 at 1.50, chance 65%.**'))
        self.assertIn('Rejected by the card analyst: Total cards: over 4.5 at 1.50, chance 70%. A lenient referee', text)
        self.assertNotIn(local.NOT_CHECKED, text)
        self.assertNotIn('| Total cards: over 4.5 |', text)

    def test_unchecked_cards_or_corners_bet_says_so(self):
        text = self.bet(corners=CORNERS)
        self.assertTrue(text.startswith('**Total cards: over 4.5'))
        self.assertIn('not checked by the analyst', text)
        self.assertIn('not checked by the analyst', local.bet_text(RANKED[1:], BOOK, CLUBS, (1, 1)))
        self.assertNotIn('not checked by the analyst', local.bet_text(RANKED[2:], BOOK, CLUBS, (1, 1)))

    def test_nothing_is_named_when_everything_is_rejected(self):
        text = local.bet_text(RANKED[:1], BOOK, CLUBS, (1, 1), counts={'cards': CARDS, 'corners': None})
        self.assertIn('rejected every usable selection', text)
        self.assertIn('lenient referee', text)

    def test_both_findings_stand_next_to_the_bet(self):
        text = local.counts_text({'cards': dict(CARDS, rejected=[dict(REJECTED, line=None)]), 'corners': CORNERS}, CLUBS)
        for expected in ('**Cards**, confidence medium. Both teams foul little. Risks: A derby can turn. [source 1](https://www.premierleague.com/en/news)',
                         '- Rejected: Total cards: over, every line. A lenient', '**Corners**, confidence medium. Arsenal win many corners.'):
            self.assertIn(expected, text)
        self.assertIn('**Corners** were not checked by the analyst', local.counts_text({'cards': None, 'corners': None}, CLUBS))


class MatchAnalysis(TestCase):
    def test_cautious_call_lowers_goals_and_is_explained(self):
        games = season(NOW)
        fixture = SimpleNamespace(home_id='4', away_id='5')
        calm, plain = (local.analyse(games, fixture, NOW, (1.9, 1.5), note) for note in (NOTE, None))
        self.assertEqual(plain.means, (1.9, 1.5))
        self.assertLess(sum(calm.means), sum(plain.means))
        self.assertGreater(calm.events['corners_taken'].home / calm.events['corners_taken'].away,
                           plain.events['corners_taken'].home / plain.events['corners_taken'].away)
        norms = {'passive': dict(matches=159, share=0.17, goals=2.03, over=0.31, of=933)}
        without_call = local.character_text(plain, None, CLUBS, norms)
        self.assertIn('No clear tempo yet', without_call)
        self.assertIn('Nobody has judged yet who will attack', without_call)
        self.assertRegex(without_call, r'By statistics (Arsenal|Chelsea) should have about 5\d% of the ball')
        text = local.character_text(calm, NOTE, CLUBS, norms)
        self.assertIn('**Passive game.** Arsenal keep the ball and attack, but should create few big chances. Chelsea defend.', text)
        self.assertIn('17% of 933 league matches on record: 2.03 goals on average, over 2.5 in 31%', text)
        self.assertIn('Chelsea should sit deep', text)
        self.assertIn('1.90 : 1.50', text)

    def test_every_kind_of_game_says_who_attacks(self):
        names, empty = dict(home='Arsenal', away='Chelsea'), {name: dict(matches=0) for name in ('active', 'mixed', 'passive')}
        for call, expected in ((('active', 'both', None), 'Active game.** Both teams attack'), (('mixed', 'both', None), 'Both teams attack in turns'),
                               (('mixed', 'away', None), 'Chelsea attack more.'), (('mixed', 'home', 'away'), 'Arsenal attack more, Chelsea defend.'),
                               (('mixed', None, None), 'Neither team clearly attacks.')):
            note = dict(zip(('activity', 'attacking_side', 'deep_side'), call))
            self.assertIn(expected, local.behaviour_text(note, empty, names))

    def test_call_of_the_kind_of_game_does_not_move_the_numbers(self):
        games, fixture = season(NOW), SimpleNamespace(home_id='4', away_id='5')
        calls = (NOTE, dict(NOTE, activity='mixed'))
        first, second = (local.analyse(games, fixture, NOW, (1.9, 1.5), note) for note in calls)
        self.assertEqual(first.means, second.means)
        self.assertEqual({key: (item.home, item.away) for key, item in first.events.items()}, {key: (item.home, item.away) for key, item in second.events.items()})

    def test_value_that_rests_on_the_call_is_marked(self):
        games, fixture = season(NOW), SimpleNamespace(home_id='4', away_id='5')
        calm, plain = (local.analyse(games, fixture, NOW, (1.9, 1.5), note).pricer for note in (NOTE, None))
        chances = [pricer.chances('total_goals', 'under', 2.5)[0] for pricer in (calm, plain)]
        fair = sum(chances) / 2
        book = dict(BOOK, quotes=[dict(market='total_goals', selection='under', line=2.5, odds=1.03 / fair),
                                  dict(market='total_goals', selection='over', line=2.5, odds=1.03 / (1 - fair))])
        self.assertIn('rests on the analyst', local.choose_bet(book, FIXTURE, CLUBS, calm, NOW, (1, 1), plain)[1])
        self.assertNotIn('rests on the analyst', local.choose_bet(book, FIXTURE, CLUBS, calm, NOW, (1, 1))[1])

    def test_report_without_prices_still_shows_leanings(self):
        analysis = local.analyse(season(NOW), SimpleNamespace(home_id='1', away_id='2'), NOW, (1.9, 1.5))
        ranked, text, _ = local.choose_bet(None, FIXTURE, CLUBS, analysis.pricer, NOW, (2, 1))
        self.assertEqual(ranked, [])
        self.assertIn('No bet named', text)
        self.assertIn('Arsenal corners: over', local.leaning_text(analysis, CLUBS))


class SavedForecast(SmallCache):
    def setUp(self):
        super().setUp()
        self.save_schedules([raw('91', kickoff=FIXTURE.kickoff, score=None)])

    def finish(self, home_goals=2, away_goals=0):
        self.save_schedules([raw('91', kickoff=FIXTURE.kickoff, score=(home_goals, away_goals))])

    def test_unknown_counts_differ_from_zero(self):
        self.finish()
        self.save_match('91', stats=[{'teamId': '3', 'stats': {'totalPass': 400, 'totalScoringAtt': 9}}], match_events={'homeTeam': {'cards': [], 'subs': [{}]}})
        game, = load_games(FIXTURE.kickoff + timedelta(days=1))
        self.assertEqual(game.sides[0]['card_points'], 0)
        self.assertEqual(game.sides[0]['shots_on_target'], 0)
        self.assertIsNone(game.sides[1]['card_points'])
        self.assertIsNone(game.total('card_points'))
        self.assertEqual(load_games(FIXTURE.kickoff), [])

    def test_live_failure_makes_no_forecast(self):
        with mock.patch.object(local, 'refresh', side_effect=SourceError('https://site.test — HTTP 500')):
            with self.assertRaisesRegex(SystemExit, 'Source unavailable, no forecast: https://site.test'):
                command.main(['arsenal', 'chelsea'])
        self.assertEqual(run_ids(), [])

    def test_wrong_note_saves_no_forecast(self):
        path = self.root / 'note.json'
        for change, field in ((dict(fixture_id='100'), 'fixture_id'), (dict(rejected=[dict(REJECTED, market='throw_ins')]), 'market')):
            path.write_text(json.dumps({**CARDS, **change}), encoding='utf-8')
            with mock.patch.object(local, 'refresh'), mock.patch.object(local, 'utcnow', return_value=NOW), self.assertRaisesRegex(SystemExit, field):
                command.main(['arsenal', 'chelsea', '--cards', str(path)])
        path.write_text('{', encoding='utf-8')
        with self.assertRaisesRegex(SystemExit, 'note.json is not valid JSON'):
            command.main(['arsenal', 'chelsea', '--corners', str(path)])
        self.assertEqual(run_ids(), [])

    def test_forecast_with_both_notes_freezes_their_findings(self):
        teams = [SimpleNamespace(club=club) for club in CLUBS]
        summary = dict(formation='4-3-3', official=False, starters=['A'], unavailable=[], news=[],
                       ratings=[dict(name='A', rating=7.0, reliability='high')])
        quotes = [dict(market='total_cards', selection='over', line=4.5, odds=1.35), dict(market='total_cards', selection='under', line=4.5, odds=3.2),
                  dict(market='total_goals', selection='over', line=1.5, odds=1.5), dict(market='total_goals', selection='under', line=1.5, odds=2.6)]
        self.save_schedules([raw('91', kickoff=FIXTURE.kickoff, score=None), raw('7', AWAY, HOME, kickoff=KICKOFF, score=(0, 3))])
        with mock.patch.object(local, 'refresh'), mock.patch.object(local, 'refresh_lineups'), mock.patch.object(local, 'utcnow', return_value=NOW), \
                mock.patch.object(local, 'view_teams', return_value=teams), mock.patch.object(local, 'load_games', return_value=season(NOW)), \
                mock.patch.object(local, 'referee_of', return_value=WILD), mock.patch.object(local, 'parse', return_value=dict(BOOK, quotes=quotes)), \
                mock.patch.object(local, 'predict', return_value=local.Prediction([('Team strength', (1.6, 1.1), 'test')])), \
                mock.patch.object(local, 'league_ratings', return_value=[]), \
                mock.patch.object(local, 'team_summary', side_effect=lambda team, cutoff, ratings: dict(summary, club=team.club.name)):
            run_id, text = local.run(CLUBS, line={'url': 'saved'}, cards=CARDS, corners=CORNERS)
        self.assertEqual(load_run(run_id)['report'], text)
        self.assertEqual(load_run(run_id)['evidence']['counts'], {'cards': CARDS, 'corners': CORNERS})
        for note in (CARDS, CORNERS):
            self.assertIn(note['summary'], text)
        saved = load_run(run_id)['evidence']
        self.assertEqual([(match['home'], match['score']) for match in saved['meetings']['matches']], [('Chelsea', '0:3')])
        self.assertIn('Arsenal vs Chelsea since 2021/22: 1-0-0, goals 3:0', text)
        self.assertEqual(saved['teams'][0]['ratings'], summary['ratings'])
        self.assertEqual(set(saved['activity_norms']), {'active', 'mixed', 'passive'})
        self.assertEqual((saved['prices'][0]['market'], saved['prices'][0]['selection']), ('total_cards', 'over'))
        self.assertEqual((saved['pick']['market'], saved['pick']['selection']), ('total_goals', 'over'))
        self.assertIn('Rejected by the card analyst', text)
        self.assertLess(text.index('## Best bet'), text.index('## Cards and corners'))

    def test_kickoff_lock_and_exact_replay(self):
        with self.assertRaises(ValueError):
            local.upcoming(CLUBS, FIXTURE.kickoff)
        with self.assertRaises(ValueError):
            local.upcoming(CLUBS, NOW, '100')
        self.assertEqual(local.upcoming(CLUBS, NOW, '91').id, '91')
        with mock.patch.object(local, 'utcnow', return_value=NOW):
            run_id = local.record(FIXTURE, {'observed_at': NOW.isoformat()}, 'Saved original')
        with mock.patch.object(local, 'utcnow', return_value=FIXTURE.kickoff), self.assertRaises(ValueError):
            local.record(FIXTURE, {'observed_at': NOW.isoformat()}, 'Changed')
        with contextlib.redirect_stdout(io.StringIO()) as output:
            command.main(['--replay', str(run_id)])
        self.assertEqual(output.getvalue(), 'Saved original\n')
        self.assertEqual(run_ids(), [run_id])

    def test_review_settles_the_last_run_only(self):
        def evidence(odds):
            return {'observed_at': NOW.isoformat(), 'verdict': dict(result='home', home_goals=2, away_goals=1),
                    'character': dict(tempo='cautious'), 'analyst': NOTE,
                    'pick': dict(market='total_goals', selection='under', line=2.5, odds=odds), 'teams': [dict(club='Relegated Town'), dict(club='Chelsea')]}
        with mock.patch.object(local, 'utcnow', return_value=NOW):
            for odds in (1.5, 2.1):
                local.record(FIXTURE, evidence(odds), 'Report')
        self.finish()
        run, = last_runs()
        game, = load_games(FIXTURE.kickoff + timedelta(days=1))
        found = review.review(run, game, [game])
        self.assertTrue(found['result'])
        self.assertFalse(found['total'])
        self.assertTrue(found['won'])
        self.assertAlmostEqual(found['profit'], 1.1)
        self.assertIsNone(found['real_tempo'])
        self.assertEqual((found['kind'], found['real_kind']), (('passive', 'home'), None))
        shown = replace(game, sides=(dict(possession=65, big_chances=3), dict(possession=35, big_chances=2)))
        self.assertEqual(review.kind_text(review.real_kind(shown), CLUBS), 'active, both attack')
        self.assertIsNone(review.called_kind({name: value for name, value in NOTE.items() if name not in ('activity', 'attacking_side')}))
        left_the_league = replace(game, home_id='900')
        with contextlib.redirect_stdout(io.StringIO()) as output, mock.patch.object(review, 'load_games', return_value=[left_the_league]):
            review.main([])
        self.assertIn('Relegated Town – Chelsea | 2:1 | 2:0 | yes | no | cautious | — | passive, Relegated Town attack | — |', output.getvalue())
        self.assertIn('Bets settled 1, units +1.10', output.getvalue())


class EmptyCache(SmallCache):
    def test_review_names_the_command_instead_of_crashing(self):
        with self.assertRaisesRegex(SystemExit, r'Source unavailable: .*services\.teams --refresh'):
            review.main([])


class NoteCommand(SmallCache):
    """The check an analyst runs before handing a note over."""

    def setUp(self):
        super().setUp()
        self.now = datetime.now(UTC)
        self.save_schedules([raw('91', kickoff=self.now + timedelta(hours=2), score=None), raw('92', kickoff=self.now - timedelta(hours=2), score=None)])
        patch = mock.patch.object(notes, 'NOTES', self.root)
        patch.start()
        self.addCleanup(patch.stop)

    def check(self, kind, note, fixture_id='91'):
        name = {'character': '91.json', 'cards': '91-cards.json', 'corners': '91-corners.json'}[kind]
        if note is not None:
            (self.root / name).write_text(note if isinstance(note, str) else json.dumps(dict(note, observed_at=(self.now - timedelta(minutes=1)).isoformat())), encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()) as output:
            notes.main([kind, fixture_id])
        return output.getvalue().strip()

    def test_valid_note_of_every_kind_is_confirmed(self):
        for kind, note in (('character', NOTE), ('cards', CARDS), ('corners', CORNERS)):
            self.assertRegex(self.check(kind, note), r'^Valid: 91.*\.json, Arsenal – Chelsea$')

    def test_wrong_note_is_named_with_its_field(self):
        for kind, note, expected in (('corners', None, 'No such file'), ('character', dict(NOTE, tempo='wild'), 'tempo'), ('cards', dict(CARDS, summary='x' * 701), 'summary: must have 1 to 700'),
                                     ('corners', CARDS, 'rejected 1, market'), ('cards', '{', 'not valid JSON'), ('cards', 'null', 'holds no note')):
            with self.assertRaisesRegex(SystemExit, f'Not valid.*{expected}'):
                self.check(kind, note)

    def test_unknown_or_started_match_is_refused(self):
        for fixture_id in ('92', '404'):
            with self.assertRaisesRegex(SystemExit, f'No coming match with the fixture ID {fixture_id}'):
                self.check('cards', CARDS, fixture_id)


class Counts(SmallCache):
    """The report for the card and the corner analyst."""

    def setUp(self):
        super().setUp()
        played = [raw(str(number), *((HOME, AWAY) if number % 2 else (AWAY, HOME)), kickoff=KICKOFF + timedelta(days=number), score=(0, 0)) for number in range(1, 13)]
        self.save_schedules([*played, raw('91', kickoff=FIXTURE.kickoff, score=None)])
        cards = lambda number: [{'type': 'Yellow'}] * number + [{'type': 'StraightRed'}]
        for number in range(1, 13):
            sides = {'homeTeam': {'cards': cards(2), 'subs': [{}]}, 'awayTeam': {'cards': cards(1), 'subs': [{}]}}
            stats = [{'teamId': HOME.id, 'stats': {'cornerTaken': 6}}, {'teamId': AWAY.id, 'stats': {'cornerTaken': 3}}]
            officials = {'matchOfficials': [{'type': 'Referee', 'official': {'name': WILD if number > 4 else 'Calm'}}]}
            self.save_match(str(number), stats=stats, match_events=sides, officials=officials)
        risk = [{'property': 'suspension_risk', 'notes': 'This player currently has 9 Premier League yellow cards and will face a 2-match suspension on receiving their next.'}]
        self.save_fantasy([fantasy('1', HOME, web_name='Captain', yellow_cards=10, scout_risks=risk),
                           fantasy('2', AWAY, web_name='Calm', yellow_cards=4, scout_risks=[{'property': 'loan_ineligible', 'notes': 'x'}]),
                           fantasy('3', AWAY, web_name='Second', corners_and_indirect_freekicks_order=2),
                           fantasy('4', AWAY, web_name='First', corners_and_indirect_freekicks_order=1, status='i'),
                           fantasy('5', AWAY, web_name='Gone', corners_and_indirect_freekicks_order=3, status='u')])

    def test_card_report_names_players_near_a_ban_and_the_derby(self):
        text = self.report('cards')
        self.assertIn('| Arsenal | Captain | 9 | available | 0/5 | 2-match ban |', text)
        self.assertNotIn('Calm | 4', text)
        self.assertIn('## Derby\n\nLondon derby.', text)
        self.assertNotIn('## Corner takers', text)
        self.save_fantasy([])
        self.assertIn('Nobody in either team', self.report('cards'))
        self.assertIn('Not in the list of rivalries', counts.derby_text((HOME, find_club('everton'))))

    def test_corner_report_names_the_takers_in_order(self):
        text = self.report('corners')
        first, second = (text.index(f'| {row} |') for row in ('Chelsea | 1 | First | injured | 0/5', 'Chelsea | 2 | Second | available | 0/5'))
        self.assertLess(first, second)
        self.assertNotIn('Gone', text)
        self.assertNotIn('## Risk of suspension', text)

    def report(self, kind, referee=WILD):
        with mock.patch.object(counts, 'load_games', return_value=[
                replace(game, home_id={'1': HOME.id, '2': AWAY.id}.get(game.home_id, game.home_id), away_id={'1': HOME.id, '2': AWAY.id}.get(game.away_id, game.away_id))
                for game in season(NOW)]):
            return counts.report(kind, FIXTURE, CLUBS, referee, NOW)

    def test_cards_show_both_counts_venue_last_matches_and_the_referee(self):
        text = self.report('cards')
        self.assertIn('| Season 2026/27, all venues | Yellow cards | 1.50 | 1.50 | 3.00 | 12 |', text)
        self.assertIn('| Season 2026/27, home | Yellow cards | 2.00 | 1.00 | 3.00 | 6 |', text)
        self.assertIn('| Last 10, home | Card points | 4.00 | 3.00 | 7.00 | 6 |', text)
        self.assertIn('| Last 10, all venues | Card points | 3.50 | 3.50 | 7.00 | 10 |', text)
        self.assertIn('| Season 2026/27 | Card points | 8 | 7.00 | 7.00 |', text)
        self.assertIn('The model multiplies the expected count by 1.', text)
        self.assertRegex(text, r'\| Total cards \| \d+\.5 \| \d+% \| \d+% \| \d+% \| \d+\.\d\d \| \d+\.\d\d \| \d+ of 10 \| \d of 6 \| \d+ of 10 \| \d of 6 \|')
        self.assertIn('| Most cards: draw |', text)

    def test_corners_have_no_referee_section(self):
        text = self.report('corners', None)
        self.assertNotIn('## Referee', text)
        self.assertIn('| Season 2026/27, home | Corners taken | 6.00 | 3.00 | 9.00 | 6 |', text)
        self.assertIn('| Arsenal corners |', text)
        self.assertNotIn('## Fouls', text)

    def test_unknown_referee_and_missing_data_are_named(self):
        self.assertIn('Not named in the saved data', self.report('cards', None))
        self.save_schedules([raw('91', kickoff=FIXTURE.kickoff, score=None)])
        text = counts.report('cards', FIXTURE, CLUBS, WILD, NOW)
        self.assertIn('Too few earlier matches', text)
        self.assertIn('| Season 2026/27, home | Card points | — | — | — | 0 |', text)

    def test_report_starts_with_the_date_of_its_data_and_shows_fouls(self):
        self.respond(snapshots.totals_url(HOME.id, CURRENT_SEASON), {'stats': {'gamesPlayed': 17.0, 'totalFoulsConceded': 176.0, 'totalFoulsWon': 247.0}})
        self.respond(snapshots.totals_url(AWAY.id, CURRENT_SEASON), {'stats': {'gamesPlayed': 10.0, 'totalFoulsWon': 95.0}})
        text = self.report('cards')
        self.assertRegex(text.splitlines()[2], r'^Arsenal: data from .* UTC\. Chelsea: data from .* UTC\.$')
        self.assertIn('| Arsenal | 17 | 10.4 | 14.5 |', text)
        self.assertIn('| Chelsea | 10 | — | 9.5 |', text)
        source.cache_file(snapshots.totals_url(AWAY.id, CURRENT_SEASON)).unlink()
        self.assertIn('| Chelsea | — | — | — |', self.report('cards'))

    def test_landed_lines_match_a_count_by_hand(self):
        """Arsenal take as many corners as the number of the match, Chelsea six in matches 4 and 7 and two in the others.

        Match 12 has no statistics. Match 13 is Fulham – Arsenal with nine corners to eight.
        """
        fulham = find_club('fulham')
        played = [raw(str(number), *((HOME, AWAY) if number % 2 else (AWAY, HOME)), kickoff=KICKOFF + timedelta(days=number), score=(0, 0)) for number in range(1, 13)]
        self.save_schedules([*played, raw('13', fulham, HOME, kickoff=KICKOFF + timedelta(days=13), score=(0, 0)), raw('91', kickoff=FIXTURE.kickoff, score=None)])
        for number in range(1, 13):
            corners = ((HOME, number), (AWAY, 6 if number in (4, 7) else 2)) if number < 12 else ()
            self.save_match(str(number), stats=[{'teamId': club.id, 'stats': {'cornerTaken': count}} for club, count in corners])
        self.save_match('13', stats=[{'teamId': fulham.id, 'stats': {'cornerTaken': 9}}, {'teamId': HOME.id, 'stats': {'cornerTaken': 8}}])
        rows = {tuple(cells[:2]): cells[7:] for cells in ([cell.strip() for cell in line.strip('|').split('|')] for line in self.report('corners').splitlines()
                                                          if ' corners | ' in line) if len(cells) == 11}
        self.assertEqual(rows['Total corners', '9.5'], ['7 of 9', '3 of 6', '6 of 9', '3 of 6'])
        self.assertEqual(rows['Arsenal corners', '5.5'], ['7 of 9', '3 of 6', '6 of 9', '3 of 6'])
        self.assertEqual(rows['Chelsea corners', '4.5'], ['3 of 9', '1 of 6', '2 of 9', '1 of 6'])
        self.assertEqual([len([line for name, line in rows if name == count]) for count in ('Total corners', 'Arsenal corners', 'Chelsea corners')], [5, 5, 5])

    def test_five_lines_start_at_half_a_count(self):
        for average, expected in ((1.2, [0.5, 1.5, 2.5, 3.5, 4.5]), (10.0, [8.5, 9.5, 10.5, 11.5, 12.5])):
            self.assertEqual(counts.usual_lines(SimpleNamespace(league_mean=lambda side: average), 'total'), expected)

    def test_command_reads_the_saved_referee(self):
        self.save_match('91', officials={'matchOfficials': [{'type': 'Referee', 'official': {'name': 'Appointed'}}]})
        with mock.patch.object(counts, 'upcoming', return_value=FIXTURE), mock.patch.object(counts, 'report', return_value='') as report, \
                contextlib.redirect_stdout(io.StringIO()):
            counts.main(['cards', 'arsenal', 'chelsea'])
            counts.main(['cards', 'arsenal', 'chelsea', '--referee', 'Another'])
        self.assertEqual([call.args[3] for call in report.call_args_list], ['Appointed', 'Another'])


if __name__ == '__main__':
    main()
