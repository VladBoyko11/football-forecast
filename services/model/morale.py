"""Morale of players and the team by fixed criteria.

python3 -m services.model.morale <team>                      players to assess and what the data says about them
python3 -m services.model.morale <team> --draft draft.json   check the stories of a draft and list the players they add
python3 -m services.model.morale <team> --check              check the review that was saved
"""
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit
import json
import sys

from services.context.texts import stored_links, team_text
from services.match_data.analysis import player_seasons, record
from services.match_data.clubs import find_club
from services.match_data.markdown import MISSING, now, number, table
from services.match_data.matches import CURRENT_SEASON, PAST_SEASONS, standing, team_matches
from services.match_data.robots import morale_link_errors
from services.match_data.source import SourceError
from services.match_data.squads import availability, departed, team_lineups
from services.model.ratings import league_ratings

NEWS_COUNT = 20
NEWS_DAYS = 90
NEWS_HALF_LIFE = 90
USABLE_DAYS = 7
RECENT_MATCHES = 10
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
LEAST_ABOUT_PLAYERS = 3
NEWS_FIELDS = ('date', 'event', 'title', 'source', 'url', 'outlets', 'about', 'impact', 'why')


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
    seasons = [season for season in PAST_SEASONS if standing(club.id, season)]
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


def news_errors(index, item, updated, known=()):
    title = f'story {index}'
    if not isinstance(item, dict):
        return [f'{title}: must be an object']
    missing = [name for name in NEWS_FIELDS if item.get(name) in (None, '', [])]
    if missing:
        return [f'{title}: missing fields {", ".join(missing)}']
    errors = mark_errors(title, item['impact'])
    try:
        errors += morale_link_errors(title, item['url'], known=known)
    except ValueError:
        errors.append(f'{title}: invalid URL')
    for key in ('title', 'source', 'why', 'event'):
        if not isinstance(item[key], str) or not item[key].strip():
            errors.append(f'{title}: {key} must be text')
    day = parse_day(item['date'])
    if day is None or day.isoformat() != item['date']:
        errors.append(f'{title}: date must be YYYY-MM-DD')
    elif not 0 <= (updated - day).days <= NEWS_DAYS:
        errors.append(f'{title}: date outside the last {NEWS_DAYS} days')
    if not isinstance(item['about'], list) or not all(isinstance(name, str) and name.strip() for name in item['about']):
        errors.append(f'{title}: about must be a list of names')
    if not isinstance(item['outlets'], int) or isinstance(item['outlets'], bool) or item['outlets'] < 1:
        errors.append(f'{title}: number of reporting outlets — integer from 1')
    return errors


def event_keys(item):
    """Identify repeat coverage even if a link has a fragment or a headline differs in case."""
    url = urlsplit(item['url'])
    host = url.hostname.removeprefix('www.')
    title = ' '.join(item['title'].casefold().split())
    event = ' '.join(item['event'].casefold().split())
    return {('url', host, url.path.rstrip('/'), url.query), ('title', title), ('event', event)}


def evidence_errors(news, updated, known=()):
    """Check every story, then the choice as a whole."""
    errors = [error for index, item in enumerate(news, 1) for error in news_errors(index, item, updated, known)]
    if errors:
        return errors
    errors = [] if len(news) == NEWS_COUNT else [f'stories {len(news)}, expected {NEWS_COUNT}']
    if len({item['url'] for item in news}) < len(news):
        errors.append('duplicate story URLs')
    if sum(item['about'] != [TEAM] for item in news) < LEAST_ABOUT_PLAYERS:
        errors.append(f'too few stories about individual players, minimum {LEAST_ABOUT_PLAYERS}')
    seen = set()
    for item in news:
        keys = event_keys(item)
        if not seen.isdisjoint(keys):
            errors.append(f'duplicate event: {item["title"]}')
        seen.update(keys)
    return errors


def entry_errors(name, entry, keys, needs_link, known=()):
    if not isinstance(entry, dict):
        return [f'{name}: must be an object']
    errors = [error for key in keys for error in mark_errors(name if key == 'mark' else f'{name}, {key}', entry.get(key))]
    if not isinstance(entry.get('why'), str) or not entry['why'].strip():
        errors.append(f'{name}: missing explanation')
    if entry.get('url') or needs_link:
        try:
            errors += morale_link_errors(name, entry.get('url'), known=known)
        except ValueError:
            errors.append(f'{name}: invalid URL')
    return errors


def review_day(data, today):
    """Return the day of the review and what is wrong with the file as a whole."""
    if not isinstance(data, dict):
        return None, ['file must contain an object JSON']
    updated = parse_day(data.get('updated'))
    if updated is None or updated.isoformat() != data['updated']:
        return None, ['updated: date must be YYYY-MM-DD']
    if not isinstance(data.get('news'), list):
        return updated, ['news: must be a list']
    return updated, ['updated: date in the future'] if updated > today else []


def problems(data, today=None, known=()):
    """List everything wrong with the agent's file. Known links are already stored for the club."""
    updated, errors = review_day(data, today or now().date())
    if updated is None:
        return errors
    wrong = [f'{key}: must be an object' for key in ('players', 'team') if not isinstance(data.get(key), dict)]
    if wrong or not isinstance(data.get('news'), list):
        return errors + wrong
    news = evidence_errors(data['news'], updated, known)
    in_news = {name for item in data['news'] for name in item['about']} if not news else set()
    errors += news
    for name, entry in data['players'].items():
        has_opinion = isinstance(entry, dict) and any(entry.get(key) not in (0, None) for key in AGENT_PLAYER)
        errors += entry_errors(name, entry, AGENT_PLAYER, has_opinion and name not in in_news and not news, known)
    for key in AGENT_TEAM:
        errors += entry_errors(key, data['team'].get(key), ('mark',), True, known)
    if not isinstance(data.get('conclusion'), str) or not data['conclusion'].strip():
        errors.append('conclusion: missing conclusion')
    return errors


def checked(club, data):
    """Return a valid assessment or list what to fix."""
    found = problems(data, known=stored_links(club))
    if found:
        raise MoraleError(f'{club.name}: correct the morale assessment:\n- ' + '\n- '.join(found))
    return data


def load(club):
    """Return the last saved assessment, None when there is none on this computer."""
    data = team_text(club, 'morale')
    return None if data is None else checked(club, data)


def mentioned_players(data):
    return ({name for item in data['news'] for name in item['about']} | set(data.get('players', {}))) - {TEAM}


def player_marks(signal, data):
    entry = data['players'].get(signal.name, {})
    return {'role': signal.role, 'level': signal.level, 'news': entry.get('news', 0), 'health': entry.get('health', 0)}


def is_stale(data, day=None):
    """Tell whether the review is too old to be used in a forecast on the day."""
    return (day or now().date()) - date.fromisoformat(data['updated']) > timedelta(days=USABLE_DAYS)


def assess(club, data):
    """Return the score of the team, marks with reasons, and signals of the players."""
    signals = key_players(club, mentioned_players(data))
    scores = [(to_score(player_marks(signal, data), PLAYER_WEIGHTS), signal.minutes) for signal in signals]
    minutes_played = sum(minutes for _, minutes in scores)
    average = sum(score * minutes for score, minutes in scores) / minutes_played if minutes_played else 5
    current, usual, results = results_signal(club)
    today = date.fromisoformat(data['updated'])
    marks = {'results': results, 'players': (average - 5) / 2.5, 'news': news_mark(data['news'], today),
             **{key: data['team'][key]['mark'] for key in ('dressing_room', 'pressure')}}
    reasons = {
        'results': f'{number(current)} points per match in the last {RECENT_MATCHES}, ' + (
            'no basis for comparison: no Premier League games in the past two seasons' if usual is None else f'over previous Premier League seasons {number(usual)}'),
        'players': (f'minutes-weighted average for key players — {number(average, 1)}'
                    if minutes_played else 'no recorded minutes, neutral mark'),
        'news': f'average impact of {len(data["news"])} stories, recent stories carry more weight',
        **{key: data['team'][key]['why'] for key in ('dressing_room', 'pressure')},
    }
    return to_score(marks, TEAM_WEIGHTS), marks, reasons, signals


def signals_text(club, signals):
    current, before, mark = results_signal(club)
    rows = [(signal.name, signal.minutes, number(signal.recent_share), number(signal.earlier_share), signal.role,
             number(signal.level_change, 1), signal.level, signal.status) for signal in signals]
    return (f'{club.name}. Results: {number(current)} points per match in the last {RECENT_MATCHES}, normally {number(before)}, score {mark}.\n\n'
            + table(['Player', 'Minutes', f'Starts in last {RECENT_MATCHES}', 'Previously', 'Role', 'Rating change', 'Level', 'Status'], rows))


def check_players(club, data):
    """Compare the assessed players with those the data asks for."""
    known = [signal.name for signal in key_players(club, mentioned_players(data))]
    missing, unknown = [name for name in known if name not in data['players']], mentioned_players(data) - set(known)
    if missing:
        raise MoraleError(f'{club.name}: missing player assessments: {", ".join(missing)}')
    if unknown:
        raise MoraleError(f'{club.name}: these names do not match players, who played this season and remain at the club: {", ".join(sorted(unknown))}')


def draft_signals(club, path):
    """Check the stories of a draft before the players are assessed. Return signals of everyone to assess."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    updated, errors = review_day(data, now().date())
    errors = errors or evidence_errors(data['news'], updated, stored_links(club))
    if errors:
        raise MoraleError(f'{club.name}: correct the stories:\n- ' + '\n- '.join(errors))
    return key_players(club, mentioned_players({'news': data['news']}))


def main(arguments):
    if len(arguments) == 3 and arguments[1] == '--draft':
        club = find_club(arguments[0])
        return print(signals_text(club, draft_signals(club, arguments[2])))
    if len(arguments) not in (1, 2) or arguments[1:] not in ([], ['--check']):
        raise SystemExit(__doc__)
    club = find_club(arguments[0])
    if arguments[1:] != ['--check']:
        return print(signals_text(club, key_players(club)))
    data = load(club)
    if data is None:
        raise SystemExit(f'{club.name}: morale is not assessed yet')
    check_players(club, data)
    print(f'{club.name}: the review of {data["updated"]} is valid, stories {len(data["news"])}, players {len(data["players"])}'
          + (f'. It is older than {USABLE_DAYS} days, so a forecast will not use it' if is_stale(data) else ''))


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
