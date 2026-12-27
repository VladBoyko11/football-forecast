"""Morale of players and the team by fixed criteria: python3 -m services.model.morale <team> [--check]."""
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
import json
import sys

from services.match_data.analysis import player_seasons, record
from services.match_data.clubs import find_club
from services.match_data.markdown import MISSING, now, number, table
from services.match_data.matches import CURRENT_SEASON, standing, team_matches
from services.match_data.robots import link_errors
from services.match_data.source import ROOT, SourceError
from services.match_data.squads import availability, departed, team_lineups
from services.model.ratings import league_ratings

NEWS_COUNT = 10
NEWS_DAYS = 365
NEWS_HALF_LIFE = 90
STALE_DAYS = 30
RECENT_MATCHES = 10
USUAL_SEASONS = 3
MOST_USED, BEST_RATED = 11, 5
ROLE_CHANGE = 0.3
LIMIT = 2
PLAYER_WEIGHTS = {'role': 0.30, 'level': 0.25, 'news': 0.30, 'health': 0.15}
TEAM_WEIGHTS = {'results': 0.25, 'players': 0.25, 'news': 0.20, 'dressing_room': 0.15, 'pressure': 0.15}
AGENT_PLAYER, AGENT_TEAM = ('news', 'health'), ('dressing_room', 'pressure')
ROLE_STEPS = ((0.8, 2), (0.6, 1), (0.4, 0), (0.2, -1))
LEVEL_STEPS = ((0.8, 2), (0.4, 1), (-0.4, 0), (-0.8, -1))
RESULT_STEPS = ((0.4, 2), (0.15, 1), (-0.15, 0), (-0.4, -1))
LABELS = ((7.5, 'buoyant'), (6.0, 'good'), (4.5, 'steady'), (3.0, 'subdued'))
LOWEST_LABEL = 'low'
TEAM = 'team'
LEAST_ABOUT_PLAYERS, LEAST_RECENT, RECENT_NEWS_DAYS = 3, 3, 90
NEWS_FIELDS = ('date', 'title', 'source', 'url', 'outlets', 'about', 'impact', 'why')


class MoraleError(ValueError):
    """The agent's file cannot be used, the message lists what to fix."""


@dataclass(frozen=True)
class Signal:
    """What the data says about a player, without any news."""
    player_id: str
    name: str
    minutes: int
    recent_share: float
    earlier_share: float
    role: int
    level_change: float
    level: int
    status: str


def step(value, steps):
    """Turn a value into a mark from -2 to 2 by descending thresholds."""
    return next((mark for limit, mark in steps if value >= limit), -LIMIT)


def clip(value):
    return max(-LIMIT, min(LIMIT, value))


def to_score(marks, weights):
    """Weigh marks from -2 to 2 and return a score from 0 to 10, where 5 is neutral."""
    return 5 + 2.5 * sum(marks[key] * weight for key, weight in weights.items())


def label(score):
    return next((name for limit, name in LABELS if round(score, 1) >= limit), LOWEST_LABEL)


def start_share(player_id, lineups):
    started = sum(any(starter.player_id == player_id for starter in lineup.starters) for lineup in lineups)
    return started / len(lineups) if lineups else None


def role_mark(recent, earlier):
    """Judge playing time, one mark up or down when it changed a lot against the first part of the season."""
    difference = 0 if earlier is None else round(recent - earlier, 6)
    return clip(step(round(recent, 6), ROLE_STEPS) + (difference >= ROLE_CHANGE) - (difference <= -ROLE_CHANGE))


def key_players(club, mentioned=()):
    """Return signals for the most used and the best rated players, and for everyone the news is about."""
    matches = [match for match in team_matches(club.id, CURRENT_SEASON) if match.finished]
    lineups, gone = team_lineups(matches, club.id), departed(club.id)
    seasons = {player_id: player for player_id, player in player_seasons(lineups).items() if player_id not in gone}
    ratings = {rating.player_id: rating for rating in league_ratings() if rating.team_id == club.id}
    statuses = availability(club.id)
    by_minutes = sorted(seasons.values(), key=lambda player: -player.minutes)
    chosen = {player.player_id for player in by_minutes[:MOST_USED]}
    best = sorted((rating for rating in ratings.values() if rating.minutes and rating.player_id in seasons),
                  key=lambda rating: -rating.estimate)
    chosen |= {rating.player_id for rating in best[:BEST_RATED]}
    chosen |= {player.player_id for player in by_minutes if player.name in mentioned}
    signals = []
    for player in by_minutes:
        if player.player_id not in chosen:
            continue
        recent = start_share(player.player_id, lineups[-RECENT_MATCHES:])
        earlier = start_share(player.player_id, lineups[:-RECENT_MATCHES])
        rating = ratings.get(player.player_id)
        change = None if rating is None or None in (rating.current, rating.before) else rating.current - rating.before
        status = statuses.get(player.player_id)
        signals.append(Signal(player.player_id, player.name, player.minutes, recent, earlier, role_mark(recent, earlier), change,
                              0 if change is None else step(change, LEVEL_STEPS), status.label if status else MISSING))
    return signals


def results_signal(club):
    """Compare points per match in the last ten with the usual level of the club. Return both and the mark.

    Only Premier League seasons show the usual level. Without them there is nothing to compare, and the mark is 0.
    """
    recent = [match for match in team_matches(club.id, CURRENT_SEASON) if match.finished][-RECENT_MATCHES:]
    seasons = [season for season in range(CURRENT_SEASON - USUAL_SEASONS, CURRENT_SEASON) if standing(club.id, season)]
    usual = [match for season in seasons for match in team_matches(club.id, season) if match.finished]
    current = record(recent, club.id).points_per_match
    if not usual:
        return current, None, 0
    before = record(usual, club.id).points_per_match
    return current, before, step(round(current - before, 6), RESULT_STEPS)


def news_mark(news, today):
    """Average the impact of news. Every three months a piece of news weighs half as much."""
    weights = [0.5 ** ((today - date.fromisoformat(item['date'])).days / NEWS_HALF_LIFE) for item in news]
    return sum(weight * item['impact'] for weight, item in zip(weights, news)) / sum(weights)


def mark_errors(title, value):
    good = isinstance(value, int) and not isinstance(value, bool) and -LIMIT <= value <= LIMIT
    return [] if good else [f'{title}: rating must be an integer from −{LIMIT} to {LIMIT}']


def parse_day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def news_errors(index, item, updated):
    title = f'story {index}'
    if not isinstance(item, dict):
        return [f'{title}: must be an object']
    missing = [name for name in NEWS_FIELDS if item.get(name) in (None, '', [])]
    if missing:
        return [f'{title}: missing fields {", ".join(missing)}']
    errors, day = mark_errors(title, item['impact']) + link_errors(title, item['url']), parse_day(item['date'])
    if day is None:
        errors.append(f'{title}: date must be YYYY-MM-DD')
    elif not 0 <= (updated - day).days <= NEWS_DAYS:
        errors.append(f'{title}: date outside the last {NEWS_DAYS} days')
    if not isinstance(item['about'], list) or not all(isinstance(name, str) for name in item['about']):
        errors.append(f'{title}: about must be a list of names')
    if not isinstance(item['outlets'], int) or item['outlets'] < 1:
        errors.append(f'{title}: number of reporting outlets — integer from 1')
    return errors


def choice_errors(news, updated):
    """Check the choice as a whole: the number, repeats, and the least share of players and of recent news."""
    errors = [] if len(news) == NEWS_COUNT else [f'stories {len(news)}, expected {NEWS_COUNT}']
    if len({item['url'] for item in news}) < len(news):
        errors.append('duplicate story URLs')
    if sum(item['about'] != [TEAM] for item in news) < LEAST_ABOUT_PLAYERS:
        errors.append(f'too few stories about individual players, minimum {LEAST_ABOUT_PLAYERS}')
    if sum((updated - parse_day(item['date'])).days <= RECENT_NEWS_DAYS for item in news) < LEAST_RECENT:
        errors.append(f'stories over the last {RECENT_NEWS_DAYS} days below minimum {LEAST_RECENT}')
    return errors


def entry_errors(name, entry, keys, needs_link):
    if not isinstance(entry, dict):
        return [f'{name}: must be an object']
    errors = [error for key in keys for error in mark_errors(name if key == 'mark' else f'{name}, {key}', entry.get(key))]
    if not entry.get('why'):
        errors.append(f'{name}: missing explanation')
    if entry.get('url') or needs_link:
        errors += link_errors(name, entry.get('url'))
    return errors


def problems(data, today=None):
    """List everything wrong with the agent's file."""
    if not isinstance(data, dict):
        return ['file must contain an object JSON']
    updated, today = parse_day(data.get('updated')), today or now().date()
    if updated is None:
        return ['updated: date must be YYYY-MM-DD']
    wrong = [f'{key}: must be {kind}' for key, kind, wanted in (('news', 'a list', list), ('players', 'an object', dict),
                                                               ('team', 'an object', dict)) if not isinstance(data.get(key), wanted)]
    if wrong:
        return wrong
    errors = ['updated: date in the future'] if updated > today else []
    news = [error for index, item in enumerate(data['news'], 1) for error in news_errors(index, item, updated)]
    errors += news or choice_errors(data['news'], updated)
    in_news = {name for item in data['news'] if not news for name in item['about']}
    for name, entry in data['players'].items():
        has_opinion = isinstance(entry, dict) and entry.get('news') not in (0, None)
        errors += entry_errors(name, entry, AGENT_PLAYER, needs_link=has_opinion and name not in in_news and not news)
    for key in AGENT_TEAM:
        errors += entry_errors(key, data['team'].get(key), ('mark',), needs_link=True)
    return errors + ([] if data.get('conclusion') else ['conclusion: missing conclusion'])


def morale_file(club):
    return ROOT / 'docs' / 'teams' / club.slug / 'morale.json'


def load(club, folder=None):
    """Return the agent's file, None when the team was not assessed yet."""
    file = Path(folder) / 'morale.json' if folder else morale_file(club)
    if not file.exists():
        return None
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except ValueError as error:
        raise MoraleError(f'{club.name}: morale.json unreadable: {error}')
    found = problems(data)
    if found:
        raise MoraleError(f'{club.name}: correct morale.json:\n- ' + '\n- '.join(found))
    return data


def mentioned_players(data):
    return ({name for item in data['news'] for name in item['about']} | set(data['players'])) - {TEAM}


def player_marks(signal, data):
    entry = data['players'].get(signal.name, {})
    return {'role': signal.role, 'level': signal.level, 'news': entry.get('news', 0), 'health': entry.get('health', 0)}


def is_stale(data):
    return now().date() - date.fromisoformat(data['updated']) > timedelta(days=STALE_DAYS)


def assess(club, data):
    """Return the score of the team, marks with reasons, and signals of the players."""
    signals = key_players(club, mentioned_players(data))
    scores = [(to_score(player_marks(signal, data), PLAYER_WEIGHTS), signal.minutes) for signal in signals]
    average = sum(score * minutes for score, minutes in scores) / sum(minutes for _, minutes in scores)
    current, usual, results = results_signal(club)
    today = date.fromisoformat(data['updated'])
    marks = {'results': results, 'players': (average - 5) / 2.5, 'news': news_mark(data['news'], today),
             **{key: data['team'][key]['mark'] for key in ('dressing_room', 'pressure')}}
    reasons = {
        'results': f'{number(current)} points per match in the last {RECENT_MATCHES}, ' + (
            'no basis for comparison: no Premier League games in the past three seasons' if usual is None else f'over previous Premier League seasons {number(usual)}'),
        'players': f'minutes-weighted average for key players — {number(average, 1)}',
        'news': f'average impact of {NEWS_COUNT} stories, recent stories carry more weight',
        **{key: data['team'][key]['why'] for key in ('dressing_room', 'pressure')},
    }
    return to_score(marks, TEAM_WEIGHTS), marks, reasons, signals


def signals_text(club, signals):
    current, before, mark = results_signal(club)
    rows = [(signal.name, signal.minutes, number(signal.recent_share), number(signal.earlier_share), signal.role,
             number(signal.level_change, 1), signal.level, signal.status) for signal in signals]
    return (f'{club.name}. Results: {number(current)} points per match in the last {RECENT_MATCHES}, normally {number(before)}, score {mark}.\n\n'
            + table(['Player', 'Minutes', f'Starts in last {RECENT_MATCHES}', 'Previously', 'Role', 'Rating change', 'Level', 'Status'], rows))


def main(arguments):
    names = [argument for argument in arguments if not argument.startswith('--')]
    if len(names) != 1:
        raise SystemExit('Specify one team: python3 -m services.model.morale newcastle-united')
    club = find_club(names[0])
    if '--check' not in arguments:
        return print(signals_text(club, key_players(club)))
    data = load(club)
    if data is None:
        raise SystemExit(f'{club.name}: none {morale_file(club).relative_to(ROOT)}')
    known = [signal.name for signal in key_players(club, mentioned_players(data))]
    missing, unknown = [name for name in known if name not in data['players']], mentioned_players(data) - set(known)
    if missing:
        raise MoraleError(f'{club.name}: missing player assessments: {", ".join(missing)}')
    if unknown:
        raise MoraleError(f'{club.name}: these names do not match players, who played this season and remain at the club: {", ".join(sorted(unknown))}')
    print(f'{club.name}: morale.json valid, stories {len(data["news"])}, players {len(data["players"])}')


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
    except MoraleError as error:
        raise SystemExit(str(error))
