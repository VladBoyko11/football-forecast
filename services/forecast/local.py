"""The pre-match report: result, score, total, match character and the best BetKing selection. Every run is frozen."""
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
import re
from textwrap import shorten

from services.context.runs import save_run
from services.context.texts import team_text as stored_text
from services.forecast import brief
from services.forecast.notes import check_character, check_counts
from services.forecast.prediction import Prediction, lineup_key, predict, view_teams
from services.match_data.betking import parse
from services.match_data.download import refresh, refresh_lineups
from services.match_data.markdown import KYIV, day_and_time, mean, number, percent, score as score_text, table
from services.match_data.matches import CURRENT_SEASON, referee_in, team_matches
from services.match_data.snapshots import match_resources
from services.match_data.source import SourceError, fetch
from services.model.activity import BOTH, activity_norms, other
from services.model.character import CLEAR_TEMPO, foresee
from services.model.events import METRICS, SIDES, expectations, load_games
from services.model.markets import Pricer, agrees, analyst_of, book_problem, leanings, pick_of, price, rejection_of, title
from services.model.morale import is_stale
from services.model.ratings import league_ratings
from services.model.verdict import choose

SHOWN_BETS, SHOWN_LEANINGS, SHOWN_NEWS = 6, 4, 3
NOT_CHECKED = 'not checked by the analyst'
ANALYST_TITLES = {'cards': 'card analyst', 'corners': 'corner analyst'}
TEMPO_TEXT = {
    'cautious': 'Few risks, few shots, long settled spells. Goals run at about 0.86 of the usual rate in such matches.',
    'balanced': 'An ordinary Premier League rhythm. The usual number of goals and chances.',
    'open': 'Both teams attack and leave space. Goals run at about 1.08 and shots at about 1.22 of the usual rate.',
}
GRADE_TEXT = {
    'value': 'The price is higher than the chance deserves.',
    'fair price': 'The price is about right, so there is no clear advantage.',
    'overpriced': 'The price is too low for this chance, so such bets lose money in the long run.',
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


def upcoming(clubs, as_of, fixture_id=None):
    """Return the next match of the pair at the ground of the first club, or exactly the requested one."""
    for match in team_matches(clubs[0].id, CURRENT_SEASON):
        if (match.home_id, match.away_id) == (clubs[0].id, clubs[1].id) and fixture_id in (None, match.id) \
                and not match.finished and match.kickoff > as_of:
            return match
    raise ValueError('No matching future fixture. A started or completed match is locked.')


def referee_of(fixture):
    """Return the appointed referee, or None before the appointment."""
    try:
        return referee_in(fetch(match_resources(fixture.id)[3]))
    except SourceError as error:
        if 'HTTP 404' in str(error):
            return None
        raise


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


def starter_ratings(starters, ratings):
    """Freeze how strong each starter is on the day of the forecast, None when there is nothing to judge by."""
    known = {rating.player_id: rating for rating in ratings}
    return [dict(name=player.name, rating=known[player.player_id].estimate, reliability=known[player.player_id].reliability)
            if player.player_id in known else dict(name=player.name, rating=None, reliability=None) for player in starters]


def meetings_evidence(home, away):
    """Freeze the earlier meetings, because they are looked up and never written to docs."""
    matches = brief.past_meetings(home, away)
    return dict(summary=brief.meetings_line(home, away, matches),
                matches=[dict(date=f'{match.kickoff:%Y-%m-%d}', competition=match.competition, home=match.home, score=score_text(match), away=match.away)
                         for match in matches])


def team_summary(team, cutoff, ratings=()):
    day = cutoff.astimezone(KYIV).date().isoformat()
    summary = dict(club=team.club.name, formation=team.lineup.formation, official=team.lineup.is_official,
                   is_formation_known=team.lineup.is_formation_known,
                   starters=[p.name for p in team.lineup.starters], ratings=starter_ratings(team.lineup.starters, ratings),
                   unavailable=[p.name for p in team.statuses.values() if (p.is_out or p.is_doubtful) and not p.has_left])
    for key in ('coach', 'morale'):
        content = stored_text(team.club, key)
        if content and content['updated'] <= day:
            summary[key] = dict(updated=content['updated'], conclusion=shorten(without_links(content['conclusion']), width=320, placeholder=' …'))
            if key == 'morale':
                summary.update(morale_evidence(content, day))
    return {'news': [], **summary}


def morale_evidence(review, day):
    """Freeze the whole review with the run, because the file is replaced before the next match. An old review is only mentioned."""
    if is_stale(review, date.fromisoformat(day)):
        return dict(morale=dict(updated=review['updated'], conclusion=brief.too_old(review['updated'])))
    latest = sorted(review['news'], key=lambda item: item['date'], reverse=True)[:SHOWN_NEWS]
    return dict(review=review, news=[{name: item[name] for name in ('date', 'title', 'url')} for item in latest])


def tempo_text(chances_by_tempo):
    return ', '.join(f'{name} {percent(chance)}' for name, chance in chances_by_tempo.items())


def source_links(note):
    return ' '.join(f'[source {index}]({url})' for index, url in enumerate(note['sources'], 1))


def behaviour_text(note, norms, names):
    """Say who attacks, who defends and whether the game is active or passive, with what such games brought before."""
    if not note:
        return 'Nobody has judged yet who will attack and whether the game will be active or passive.'
    attacking, activity = note['attacking_side'], note['activity']
    if activity == 'active':
        text = '**Active game.** Both teams attack and should create many big chances.'
    elif activity == 'passive':
        text = (f'**Passive game.** {names[attacking]} keep the ball and attack, but should create few big chances. '
                f'{names[other(attacking)]} defend.')
    else:
        text = '**Between active and passive.** ' + ('Both teams attack in turns' if attacking == BOTH else f'{names[attacking]} attack more' if attacking
                                                     else 'Neither team clearly attacks')
        text += f', {names[note["deep_side"]]} defend.' if note['deep_side'] else '.'
    norm = norms[activity]
    if norm['matches']:
        text += (f" Such games made {percent(norm['share'])} of {norm['of']} league matches on record: {number(norm['goals'])} goals on average, "
                 f"over 2.5 in {percent(norm['over'])}. This part of the call moves no number, only the tempo and a deep side do.")
    return text


def norms_of(games):
    """Return what each kind of game brought, in the form the run keeps."""
    norms = activity_norms(games)
    return {name: dict(asdict(norm), of=sum(one.matches for one in norms.values())) for name, norm in norms.items()}


def ball_text(character, names):
    """Say who should have more of the ball by statistics."""
    expected = character.profile['expected'].get('possession')
    if not expected:
        return ''
    shares = {side: value / sum(expected) for side, value in zip(SIDES, expected)}
    side = max(shares, key=shares.get)
    return f'By statistics {names[side]} should have about {percent(shares[side])} of the ball.'


def character_text(analysis, note, clubs, norms):
    """Describe the expected game: who attacks, tempo, depth, what it changed and what could turn it."""
    character = analysis.character
    names = dict(zip(SIDES, (club.name for club in clubs)))
    is_open_question = not note and max(character.statistical.values()) < CLEAR_TEMPO
    lines = [f'{behaviour_text(note, norms, names)} {ball_text(character, names)}'.strip(),
             '**No clear tempo yet.** Statistics do not favour a cautious, balanced or open match.' if is_open_question
             else f'**{character.tempo.capitalize()}.** {TEMPO_TEXT[character.tempo]}']
    if character.deep_side:
        name, rival = names[character.deep_side], names[SIDES[character.deep_side == 'home']]
        lines.append(f'{name} should sit deep. That moves corners and shots to {rival}, but does not lower the goal total by itself.'
                     if character.deep_weight else
                     f'{name} usually spends less time high up the pitch than an average {character.deep_side} side.')
    if note:
        lines.append(f"{note['summary']} {note['alternate']} Analyst's call, confidence {note['confidence']}: "
                     + source_links(note))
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


def selection_text(item, names):
    return f'{title(item.market, item.selection, item.line, *names)} at {item.odds:.2f}, chance {percent(item.chance)}'


def passed_over(ranked, pick, rejected):
    """Return the usable selections an analyst rejected that were more likely than the pick, with the reasons."""
    more_likely = ranked if pick is None else ranked[:ranked.index(pick)]
    found = ((item, rejection_of(item, rejected)) for item in more_likely if item.is_eligible)
    return [(item, rejection) for item, rejection in found if rejection]


def bet_text(ranked, book, clubs, score, problem=None, plain=(), counts=None):
    """Name one selection, how good its price is, what the analysts ruled out before it, and the runners-up."""
    names, counts = [club.name for club in clubs], counts or {}
    if problem:
        return f'**No bet named:** {problem}.'
    rejected = rejections(counts)
    pick = pick_of(ranked, score, rejected)
    passed = '\n'.join(f'- Rejected by the {ANALYST_TITLES[analyst_of(item.market)]}: {selection_text(item, names)}. {rejection["why"]}'
                       for item, rejection in passed_over(ranked, pick, rejected))
    if pick is None:
        return (f'**No bet named:** the analysts rejected every usable selection.\n\n{passed}' if passed
                else '**No bet named:** no selection has both a usable price and a reasonable chance.')
    others = [item for item in ranked if item.is_eligible and item != pick and not rejection_of(item, rejected)]
    verdict = {'value': 'Take it', 'fair price': 'Only if you want to bet on this match', 'overpriced': 'Better skip'}[pick.grade]
    caution = " The value rests on the analyst's call: by statistics alone this price is not a bargain." if rests_on_call(pick, plain) else ''
    if not agrees(pick, score):
        caution += ' It loses at the forecast score.'
    if analyst_of(pick.market) and not counts.get(analyst_of(pick.market)):
        caution += f' This selection was {NOT_CHECKED}.'
    rows = [(title(item.market, item.selection, item.line, *names), f'{item.odds:.2f}', percent(item.model), percent(item.league),
             percent(item.bookmaker), percent(item.chance), f'{item.edge * 100:+.1f}%') for item in [pick, *others][:SHOWN_BETS]]
    parts = [f'**{selection_text(pick, names)}.** {verdict}. {GRADE_TEXT[pick.grade]}{caution} Break-even price {pick.needed_odds:.2f}.',
             passed,
             table(['Selection', 'Price', 'This match', 'League norm', 'Bookmaker', 'Blended chance', 'Expected return'], rows),
             f"{len(ranked)} selections priced from [BetKing]({book['source']}), read {book['captured_at'][:16].replace('T', ' ')} UTC."]
    return '\n\n'.join(part for part in parts if part)


def rejections(counts):
    """Return the rejected selections of both analysts. Counts are {'cards': note, 'corners': note}, a missing note is None."""
    return [one for note in counts.values() if note for one in note['rejected']]


def rejection_text(one, names):
    line = ', every line' if one['line'] is None and one['selection'] in ('over', 'under') else ''
    return f"- Rejected: {title(one['market'], one['selection'], one['line'], *names)}{line}. {one['why']}"


def counts_text(counts, clubs):
    """Show what the card and the corner analysts found, next to the bet."""
    names, found = [club.name for club in clubs], []
    for kind, note in counts.items():
        if note:
            found.append(f"**{kind.capitalize()}**, confidence {note['confidence']}. {note['summary']} Risks: {note['risks']} {source_links(note)}")
            found += ['\n'.join(rejection_text(one, names) for one in note['rejected'])] if note['rejected'] else []
        else:
            found.append(f'**{kind.capitalize()}** were {NOT_CHECKED}.')
    return '\n\n'.join(found)


def leaning_text(analysis, clubs):
    """Show where this match differs most from an average one, with the price that would be worth taking."""
    names = [club.name for club in clubs]
    rows = [(title(market, selection, line, *names), percent(here), percent(league), f'{(here - league) * 100:+.0f} pts', f'{1 / here:.2f}')
            for market, selection, line, here, league in leanings(analysis.pricer)[:SHOWN_LEANINGS]]
    return table(['Selection', 'This match', 'League norm', 'Difference', 'Fair price'], rows)


def expected_table(events, clubs):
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
    known = [item['rating'] for item in team['ratings'] if item['rating'] is not None]
    lines += [f"Average rating of the starters today {number(mean(known), 1)}, known for {len(known)} of {len(team['ratings'])}."] if known else []
    lines += [f"{key.capitalize()} ({team[key]['updated']}): {team[key]['conclusion']}" for key in ('coach', 'morale') if key in team]
    lines += [] if 'morale' in team else ['Morale: there is no review for this match.']
    lines += [f"- {item['date']}: [{item['title']}]({item['url']})" for item in team['news']]
    return '\n\n'.join(lines[:-len(team['news'])] + ['\n'.join(lines[-len(team['news']):])]) if team['news'] else '\n\n'.join(lines)


def report(fixture, clubs, analysis, evidence, bets):
    referee = evidence['referee'] or 'not appointed yet'
    return '\n\n'.join([
        f'# {clubs[0].name} – {clubs[1].name}',
        f"{fixture.competition}, {day_and_time(fixture.kickoff)} Kyiv. Fixture {fixture.id}. Referee: {referee}. "
        f"Forecast from {evidence['observed_at']}.",
        '## Forecast', brief.verdict_text(choose(*analysis.means), *clubs),
        '## Match character', character_text(analysis, evidence['analyst'], clubs, evidence['activity_norms']),
        '## Best bet', bets,
        '## Cards and corners', counts_text(evidence['counts'], clubs),
        '## Where this match differs from the norm', leaning_text(analysis, clubs),
        '## Expected counts', expected_table(analysis.events, clubs),
        '## Teams', *map(team_text, evidence['teams']),
        '## Head to head', evidence['meetings']['summary'],
        '## Calculation', brief.steps_table(Prediction(evidence['steps'])),
    ])


def record(fixture, evidence, text):
    """Save the run. A run cannot be added after kickoff and is never changed."""
    if utcnow() >= fixture.kickoff:
        raise ValueError('Kickoff reached during refresh. No new forecast.')
    return save_run(fixture.id, evidence['observed_at'], fixture.kickoff.isoformat(), evidence, text)


def choose_bet(book, fixture, clubs, pricer, now, score, plain_pricer=None, counts=None):
    """Return (ranked selections, text, problem). The plain pricer ignores the match analyst's call."""
    if book is None:
        problem = 'no BetKing prices supplied'
        return [], bet_text([], None, clubs, score, problem), problem
    problem = book_problem(book, fixture, now)
    ranked = [] if problem else price(book['quotes'], pricer)
    plain = price(book['quotes'], plain_pricer) if plain_pricer and not problem else ()
    return ranked, bet_text(ranked, book, clubs, score, problem, plain, counts), problem


def run(clubs, *, without=(), line=None, note=None, cards=None, corners=None, detail=False, fixture_id=None, expected_key=None):
    """Refresh both teams, calculate the forecast and save it."""
    refresh(clubs)
    cutoff = utcnow()
    fixture = upcoming(clubs, cutoff, fixture_id)
    note, book = check_character(note, fixture, cutoff), parse(line) if line else None
    counts = {'cards': check_counts('cards', cards, fixture, cutoff), 'corners': check_counts('corners', corners, fixture, cutoff)}
    refresh_lineups(fixture)
    teams = view_teams(fixture, *clubs, without, include_stats=detail)
    if expected_key is not None and lineup_key(fixture, teams) != expected_key:
        raise ValueError('Lineup, formation or absences changed. Check both teams and repeat the match analysis.')
    prediction = predict(fixture, *teams, before=cutoff)
    referee = referee_of(fixture)
    games = load_games(cutoff)
    analysis = analyse(games, fixture, cutoff, prediction.means, note, referee)
    plain = analyse(games, fixture, cutoff, prediction.means, None, referee) if note else None
    observed = utcnow()
    verdict = choose(*analysis.means)
    score = verdict.home_goals, verdict.away_goals
    ranked, bets, problem = choose_bet(book, fixture, clubs, analysis.pricer, observed, score, plain and plain.pricer, counts)
    pick = pick_of(ranked, score, rejections(counts))
    ratings = league_ratings()
    evidence = dict(
        fixture=fixture.id, observed_at=observed.isoformat(), referee=referee, base_means=analysis.base_means, means=analysis.means,
        steps=prediction.steps, verdict=asdict(verdict), analyst=note, counts=counts, without=list(without), activity_norms=norms_of(games),
        character=dict(tempo=analysis.character.tempo, deep_side=analysis.character.deep_side,
                       statistical=analysis.character.statistical, expected=analysis.character.expected),
        events={metric: asdict(item) for metric, item in analysis.events.items()},
        pick=dict(asdict(pick), grade=pick.grade) if pick else None, bet_problem=problem,
        prices=[asdict(item) for item in ranked], teams=[team_summary(team, cutoff, ratings) for team in teams],
        meetings=meetings_evidence(*clubs),
    )
    text = report(fixture, clubs, analysis, evidence, bets)
    if detail:
        text += '\n\n' + brief.detailed(fixture, teams, prediction)
    return record(fixture, evidence, text), text
