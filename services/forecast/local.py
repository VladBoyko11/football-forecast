"""The pre-match report: result, score, total, match character and the best BetKing selection. Every run is frozen."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import re
from textwrap import shorten

from services.database import career, chances, history, require_english, sync
from services.database.migrate import refresh_lineups
from services.database.news import find_news
from services.database.texts import RUN_TABLE
from services.forecast import brief
from services.forecast.prediction import Prediction, lineup_key, predict, view_teams
from services.match_data.betking import parse
from services.match_data.markdown import day_and_time, number, percent, table
from services.match_data.matches import CURRENT_SEASON, Match
from services.match_data.robots import link_errors
from services.match_data.source import PREMIER_LEAGUE, SourceError, fetch
from services.model.character import CLEAR_TEMPO, CONFIDENCE, TEMPOS, foresee
from services.model.events import METRICS, SIDES, expectations, load_games
from services.model.markets import Pricer, agrees, book_problem, leanings, pick_of, price, title
from services.model.verdict import choose

NOTE_FIELDS = {'fixture_id', 'observed_at', 'tempo', 'confidence', 'deep_side', 'summary', 'alternate', 'sources'}
NOTE_LENGTH = 700
SHOWN_BETS, SHOWN_LEANINGS, SHOWN_NEWS = 6, 4, 3
TEMPO_TEXT = {
    'cautious': 'Few risks, few shots, long settled spells. Goals run at about 0.86 of the usual rate in such matches.',
    'balanced': 'An ordinary Premier League rhythm. The usual number of goals and chances.',
    'open': 'Both teams attack and leave space. Goals run at about 1.08 and shots at about 1.22 of the usual rate.',
}
GRADE_TEXT = {
    'value': 'The price is higher than the chance deserves.',
    'fair price': 'The price is about right, so there is no clear advantage.',
    'overpriced': 'No listed price gives an advantage. This is only the least bad option, so skipping the match is better.',
}


@dataclass(frozen=True)
class Analysis:
    """Everything calculated for one match before the report is written."""
    character: object
    base_means: tuple
    means: tuple
    events: dict
    pricer: Pricer


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0)


def upcoming(db, clubs, as_of, fixture_id=None):
    rows = db.execute('''SELECT * FROM matches
        WHERE home_id=? AND away_id=? AND season=? AND NOT is_friendly
          AND (? IS NULL OR id=?) ORDER BY kickoff,id''',
                      (clubs[0].id, clubs[1].id, CURRENT_SEASON, fixture_id, fixture_id))
    for row in rows:
        values = dict(row)
        values['kickoff'] = datetime.fromisoformat(values['kickoff'])
        if not values['finished'] and values['kickoff'] > as_of:
            return Match(**values)
    raise ValueError('No matching future fixture. A started or completed match is locked.')


def check_note(note, fixture, now):
    """Validate the analyst's match character. It is a judgement, so it must be dated, sourced and in English."""
    if note is None:
        return None
    if not isinstance(note, dict) or set(note) != NOTE_FIELDS:
        raise ValueError(f'Match character needs exactly these fields: {", ".join(sorted(NOTE_FIELDS))}')
    require_english(json.dumps(note, ensure_ascii=False))
    if note['fixture_id'] != fixture.id or datetime.fromisoformat(note['observed_at'].replace('Z', '+00:00')) > now:
        raise ValueError('Match character belongs to another fixture or a later time')
    if note['tempo'] not in TEMPOS or note['confidence'] not in CONFIDENCE or note['deep_side'] not in (None, *SIDES):
        raise ValueError(f'Use tempo {TEMPOS}, confidence {tuple(CONFIDENCE)}, deep_side null or {SIDES}')
    for field in ('summary', 'alternate'):
        if not isinstance(note[field], str) or not 1 <= len(note[field].strip()) <= NOTE_LENGTH:
            raise ValueError(f'{field} must have 1 to {NOTE_LENGTH} characters')
    sources = note['sources']
    if not isinstance(sources, list) or not sources or any(link_errors('Match character', url) for url in sources):
        raise ValueError('Cite pages from docs/rules/sources.md in sources')
    return note


def referee_of(fixture):
    """Return the appointed referee, or None before the appointment."""
    try:
        data = fetch(f'{PREMIER_LEAGUE}/v1/matches/{fixture.id}/officials')
    except SourceError as error:
        if 'HTTP 404' in str(error):
            return None
        raise
    return next((row['official']['name'] for row in data.get('matchOfficials', []) if row['type'] == 'Referee'), None)


def baseline(db, fixture, teams, cutoff):
    """Expected goals from strength, lineups and formations, using matches before the cutoff."""
    played = [m for m in history(db) if m.finished and m.kickoff < cutoff]
    formations = {row[0]: (row[1], row[2]) for row in db.execute('''
        SELECT m.id,h.formation,a.formation FROM matches m
        JOIN lineups h ON h.match_id=m.id AND h.team_id=m.home_id
        JOIN lineups a ON a.match_id=m.id AND a.team_id=m.away_id
        WHERE m.is_league AND m.finished AND m.kickoff < ?''', (cutoff.isoformat(),))}
    return predict(fixture, *teams, history=played, chances=chances(db), career=career(db), formations=formations)


def analyse(games, fixture, cutoff, means, note=None, referee=None):
    """Apply the match character to expected goals and counts, and prepare prices."""
    character = foresee(games, cutoff, fixture.home_id, fixture.away_id, note)
    factors = character.factors('goals')
    adjusted = tuple(mean * factor for mean, factor in zip(means, factors))
    events = {metric: expected.scaled(*character.factors(metric)) for metric, expected
              in expectations(games, cutoff, fixture.home_id, fixture.away_id, referee).items()}
    recent = [game for game in games if game.season == CURRENT_SEASON and game.kickoff < cutoff] or games
    league = tuple(sum(getattr(game, f'{side}_goals') for game in recent) / len(recent) for side in SIDES)
    return Analysis(character, tuple(means), adjusted, events, Pricer(adjusted, league, events))


def without_links(text):
    return re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)


def team_summary(db, team, cutoff):
    day = cutoff.date().isoformat()
    summary = dict(club=team.club.name, formation=team.lineup.formation, official=team.lineup.is_official,
                   is_formation_known=team.lineup.is_formation_known,
                   starters=[p.name for p in team.lineup.starters],
                   unavailable=[p.name for p in team.statuses.values() if (p.is_out or p.is_doubtful) and not p.has_left])
    for key in ('coach', 'morale'):
        row = db.execute('SELECT content FROM team_texts WHERE team_id=? AND kind=? AND updated<=? ORDER BY updated DESC LIMIT 1',
                         (team.club.id, key, day)).fetchone()
        content = json.loads(row[0]) if row else None
        if content:
            summary[key] = dict(updated=content['updated'], conclusion=shorten(without_links(content['conclusion']), width=320, placeholder=' …'))
    summary['news'] = [dict(date=item['day'], title=item['title'], url=item['url'])
                       for item in find_news(db, team.club.id, until=day, limit=SHOWN_NEWS)]
    return summary


def tempo_text(chances_by_tempo):
    return ', '.join(f'{name} {percent(chance)}' for name, chance in chances_by_tempo.items())


def character_text(analysis, note, clubs):
    """Describe the expected game: tempo, depth, what it changed and what could turn it."""
    character = analysis.character
    names = dict(zip(SIDES, (club.name for club in clubs)))
    is_open_question = not note and max(character.statistical.values()) < CLEAR_TEMPO
    lines = ['**No clear tempo yet.** Statistics do not favour a cautious, balanced or open match.' if is_open_question
             else f'**{character.tempo.capitalize()}.** {TEMPO_TEXT[character.tempo]}']
    if character.deep_side:
        name, rival = names[character.deep_side], names[SIDES[character.deep_side == 'home']]
        lines.append(f'{name} should sit deep. That moves corners and shots to {rival}, but does not lower the goal total by itself.'
                     if character.deep_weight else
                     f'{name} usually spends less time high up the pitch than an average {character.deep_side} side.')
    if note:
        lines.append(f"{note['summary']} {note['alternate']} Analyst's call, confidence {note['confidence']}: "
                     + ' '.join(f'[source {index}]({url})' for index, url in enumerate(note['sources'], 1)))
    else:
        lines.append('No analyst call yet, so the numbers follow statistics only.')
    lines.append(f'Tempo by statistics: {tempo_text(character.statistical)}. Used in the forecast: {tempo_text(character.expected)}. '
                 f'Expected goals {number(analysis.base_means[0])} : {number(analysis.base_means[1])} became '
                 f'{number(analysis.means[0])} : {number(analysis.means[1])}.')
    return '\n\n'.join(lines)


def rests_on_call(pick, plain):
    """Tell whether the pick is good value only because of the analyst's call. Plain is the ranking without it."""
    before = {(item.market, item.selection, item.line): item.grade for item in plain}
    return pick.grade == 'value' and before.get((pick.market, pick.selection, pick.line), 'value') != 'value'


def bet_text(ranked, book, clubs, score, problem=None, plain=()):
    """Name one selection, how good its price is, and the runners-up."""
    names = [club.name for club in clubs]
    if problem:
        return f'**No bet named:** {problem}.'
    pick = pick_of(ranked, score)
    if pick is None:
        return '**No bet named:** no selection has both a usable price and a reasonable chance.'
    others = [item for item in ranked if item.is_eligible and item != pick]
    verdict = {'value': 'Take it', 'fair price': 'Only if you want to bet on this match', 'overpriced': 'Better skip'}[pick.grade]
    caution = " The value rests on the analyst's call: by statistics alone this price is not a bargain." if rests_on_call(pick, plain) else ''
    if not agrees(pick, score):
        caution += ' It loses at the forecast score: the price is good, the outcome is not the most likely one.'
    rows = [(title(item.market, item.selection, item.line, *names), f'{item.odds:.2f}', percent(item.model), percent(item.league),
             percent(item.bookmaker), percent(item.chance), f'{item.edge * 100:+.1f}%') for item in [pick, *others][:SHOWN_BETS]]
    return f'''**{title(pick.market, pick.selection, pick.line, *names)} at {pick.odds:.2f}.** {verdict}. {GRADE_TEXT[pick.grade]}{caution} Break-even price {pick.needed_odds:.2f}.

{table(['Selection', 'Price', 'This match', 'League norm', 'Bookmaker', 'Blended chance', 'Expected return'], rows)}

{len(ranked)} selections priced from [BetKing]({book['source']}), read {book['captured_at'][:16].replace('T', ' ')} UTC.'''


def leaning_text(analysis, clubs):
    """Show where this match differs most from an average one, with the price that would be worth taking."""
    names = [club.name for club in clubs]
    rows = [(title(market, selection, line, *names), percent(here), percent(league), f'{(here - league) * 100:+.0f} pts', f'{1 / here:.2f}')
            for market, selection, line, here, league in leanings(analysis.pricer)[:SHOWN_LEANINGS]]
    return table(['Selection', 'This match', 'League norm', 'Difference', 'Fair price'], rows)


def counts_table(events, clubs):
    rows = [(METRICS[metric].title, number(item.home, 1), number(item.away, 1), number(item.total, 1), number(item.league_mean('total'), 1))
            for metric, item in events.items()]
    return table(['Expected', clubs[0].name, clubs[1].name, 'Match', 'League average'], rows)


def team_text(team):
    kind = 'Official' if team['official'] else 'Expected'
    shape = team['formation'] or 'unknown'
    if not team.get('is_formation_known', True):
        shape = f'formation pending (forecast uses {shape})'
    lines = [f"### {team['club']}", f"{kind} lineup {shape}: {', '.join(team['starters'])}. "
             f"Out or doubtful: {', '.join(team['unavailable']) or 'none flagged'}."]
    lines += [f"{key.capitalize()} ({team[key]['updated']}): {team[key]['conclusion']}" for key in ('coach', 'morale') if key in team]
    lines += [f"- {item['date']}: [{item['title']}]({item['url']})" for item in team['news']]
    return '\n\n'.join(lines[:-len(team['news'])] + ['\n'.join(lines[-len(team['news']):])]) if team['news'] else '\n\n'.join(lines)


def report(fixture, clubs, analysis, evidence, bets):
    referee = evidence['referee'] or 'not appointed yet'
    return '\n\n'.join([
        f'# {clubs[0].name} – {clubs[1].name}',
        f"{fixture.competition}, {day_and_time(fixture.kickoff)} Kyiv. Fixture {fixture.id}. Referee: {referee}. "
        f"Forecast from {evidence['observed_at']}.",
        '## Forecast', brief.verdict_text(choose(*analysis.means), *clubs),
        '## Match character', character_text(analysis, evidence['analyst'], clubs),
        '## Best bet', bets,
        '## Where this match differs from the norm', leaning_text(analysis, clubs),
        '## Expected counts', counts_table(analysis.events, clubs),
        '## Teams', *map(team_text, evidence['teams']),
        '## Calculation', brief.steps_table(Prediction(evidence['steps'])),
    ])


def record(db, fixture, evidence, text):
    """Save the run. A run cannot be added after kickoff and is never changed."""
    payload = json.dumps(evidence, allow_nan=False, ensure_ascii=False, separators=(',', ':'))
    require_english(payload)
    require_english(text)
    with db:
        db.execute(RUN_TABLE)
        db.execute('CREATE INDEX IF NOT EXISTS runs_by_match ON forecast_runs(match_id,observed_at)')
        if utcnow() >= fixture.kickoff:
            raise ValueError('Kickoff reached during refresh. No new forecast.')
        row = db.execute('''INSERT INTO forecast_runs(match_id,observed_at,kickoff,evidence,report)
                            VALUES(?,?,?,?,?)''', (fixture.id, evidence['observed_at'], fixture.kickoff.isoformat(),
                                                  payload, text))
        return row.lastrowid


def replay(db, run_id):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='forecast_runs'").fetchone():
        row = db.execute('SELECT report FROM forecast_runs WHERE id=?', (run_id,)).fetchone()
        if row:
            return row[0]
    raise ValueError('No saved pre-match run with this ID')


def choose_bet(book, fixture, clubs, pricer, now, score, plain_pricer=None):
    """Return (ranked selections, text, problem). The plain pricer ignores the analyst's call."""
    if book is None:
        problem = 'no BetKing prices supplied'
        return [], bet_text([], None, clubs, score, problem), problem
    problem = book_problem(book, fixture, now)
    ranked = [] if problem else price(book['quotes'], pricer)
    plain = price(book['quotes'], plain_pricer) if plain_pricer and not problem else ()
    return ranked, bet_text(ranked, book, clubs, score, problem, plain), problem


def run(db, clubs, *, without=(), line=None, note=None, detail=False, fixture_id=None, expected_key=None):
    """Refresh both teams, calculate the forecast and save it."""
    sync(db, live=True, clubs=clubs)
    cutoff = utcnow()
    fixture = upcoming(db, clubs, cutoff, fixture_id)
    note, book = check_note(note, fixture, cutoff), parse(line) if line else None
    refresh_lineups(db, fixture)
    teams = view_teams(fixture, *clubs, without, include_stats=detail)
    if expected_key is not None and lineup_key(fixture, teams) != expected_key:
        raise ValueError('Lineup, formation or absences changed. Check both teams and repeat the match analysis.')
    prediction = baseline(db, fixture, teams, cutoff)
    referee = referee_of(fixture)
    games = load_games(db, cutoff)
    analysis = analyse(games, fixture, cutoff, prediction.means, note, referee)
    plain = analyse(games, fixture, cutoff, prediction.means, None, referee) if note else None
    observed = utcnow()
    verdict = choose(*analysis.means)
    score = verdict.home_goals, verdict.away_goals
    ranked, bets, problem = choose_bet(book, fixture, clubs, analysis.pricer, observed, score, plain and plain.pricer)
    pick = pick_of(ranked, score)
    evidence = dict(
        fixture=fixture.id, observed_at=observed.isoformat(), referee=referee, base_means=analysis.base_means, means=analysis.means,
        steps=prediction.steps, verdict=asdict(verdict), analyst=note, without=list(without),
        character=dict(tempo=analysis.character.tempo, deep_side=analysis.character.deep_side,
                       statistical=analysis.character.statistical, expected=analysis.character.expected),
        events={metric: asdict(item) for metric, item in analysis.events.items()},
        pick=dict(asdict(pick), grade=pick.grade) if pick else None, bet_problem=problem,
        prices=[asdict(item) for item in ranked], teams=[team_summary(db, team, cutoff) for team in teams],
    )
    text = report(fixture, clubs, analysis, evidence, bets)
    if detail:
        text += '\n\n' + brief.detailed(fixture, teams, prediction)
    return record(db, fixture, evidence, text), text
