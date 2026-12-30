"""Morale of players and the team by fixed criteria: python3 -m services.model.morale <team> [--check | --select draft.json]."""
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit
import json
import sys

from services.context.news import saved_news
from services.context.texts import stored_links, team_text
from services.match_data.analysis import player_seasons, record
from services.match_data.clubs import find_club
from services.match_data.markdown import MISSING, now, number, table
from services.match_data.matches import CURRENT_SEASON, standing, team_matches
from services.match_data.robots import link_errors, morale_link_errors
from services.match_data.source import SourceError
from services.match_data.squads import availability, departed, team_lineups
from services.model.ratings import league_ratings

NEWS_COUNT, ARCHIVE_COUNT = 20, 10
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


def news_errors(index, item, updated, *, legacy=False, known=()):
    title = f'story {index}'
    if not isinstance(item, dict):
        return [f'{title}: must be an object']
    missing = [name for name in NEWS_FIELDS if item.get(name) in (None, '', [])]
    if missing:
        return [f'{title}: missing fields {", ".join(missing)}']
    errors = mark_errors(title, item['impact'])
    try:
        check_link = link_errors if legacy else morale_link_errors
        errors += check_link(title, item['url'], known=known)
    except ValueError:
        errors.append(f'{title}: invalid URL')
    day = parse_day(item['date'])
    if not legacy:
        for key in ('title', 'source', 'why', 'event'):
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(f'{title}: {key} must be text')
    if day is None or (not legacy and day.isoformat() != item['date']):
        errors.append(f'{title}: date must be YYYY-MM-DD')
    elif not 0 <= (updated - day).days <= NEWS_DAYS:
        errors.append(f'{title}: date outside the last {NEWS_DAYS} days')
    if not isinstance(item['about'], list) or not all(isinstance(name, str) and (legacy or name.strip()) for name in item['about']):
        errors.append(f'{title}: about must be a list of names')
    if not isinstance(item['outlets'], int) or (not legacy and isinstance(item['outlets'], bool)) or item['outlets'] < 1:
        errors.append(f'{title}: number of reporting outlets — integer from 1')
    return errors


def event_keys(item):
    """Identify repeat coverage even if a link has a fragment or a headline differs in case."""
    url = urlsplit(item['url'])
    host = url.hostname.removeprefix('www.')
    title = ' '.join(item['title'].casefold().split())
    event = ' '.join(item.get('event', item['title']).casefold().split())
    return {('url', host, url.path.rstrip('/'), url.query), ('title', title), ('event', event)}


def archive_rank(item):
    return abs(item['impact']), item['outlets'], item['date']


def select_archive(recent, saved, updated, known=()):
    """Rank distinct saved events outside the recent window, excluding repeat coverage."""
    seen = {key for item in recent for key in event_keys(item)}
    candidates = []
    for item in saved:
        # Earlier reviews predate event names. Their headline is the only available identifier.
        item = {'event': item.get('title'), **item}
        if news_errors('saved', item, updated, known=known):
            continue
        if (updated - parse_day(item['date'])).days > RECENT_NEWS_DAYS:
            candidates.append(item)
    selected = []
    for item in sorted(candidates, key=archive_rank, reverse=True):
        keys = event_keys(item)
        if not seen.isdisjoint(keys):
            continue
        selected.append(item)
        seen.update(keys)
        if len(selected) == ARCHIVE_COUNT:
            break
    return selected


def choice_errors(news, updated, archive=None):
    """Check the old ten-story format on read and the two windows on new saves."""
    legacy = archive is None
    count = ARCHIVE_COUNT if legacy else NEWS_COUNT
    errors = [] if len(news) == count else [f'stories {len(news)}, expected {count}']
    stories = news + (archive or [])
    if len({item['url'] for item in stories}) < len(stories):
        errors.append('duplicate story URLs')
    if sum(item['about'] != [TEAM] for item in news) < LEAST_ABOUT_PLAYERS:
        errors.append(f'too few stories about individual players, minimum {LEAST_ABOUT_PLAYERS}')
    recent = sum((updated - parse_day(item['date'])).days <= RECENT_NEWS_DAYS for item in news)
    if legacy:
        if recent < LEAST_RECENT:
            errors.append(f'stories over the last {RECENT_NEWS_DAYS} days below minimum {LEAST_RECENT}')
        return errors
    if recent != len(news):
        errors.append(f'news must be from the last {RECENT_NEWS_DAYS} days')
    if any((updated - parse_day(item['date'])).days <= RECENT_NEWS_DAYS for item in archive):
        errors.append(f'archive must be older than {RECENT_NEWS_DAYS} days')
    seen = set()
    for item in stories:
        keys = event_keys(item)
        if not seen.isdisjoint(keys):
            errors.append(f'duplicate event: {item["title"]}')
        seen.update(keys)
    return errors


def evidence_errors(data, updated, known=()):
    if 'archive' not in data:
        return ['archive: a list is required for a new review']
    if not isinstance(data['archive'], list):
        return ['archive: must be a list']
    stories = data['news'] + data['archive']
    errors = [error for index, item in enumerate(stories, 1) for error in news_errors(index, item, updated, known=known)]
    return errors or choice_errors(data['news'], updated, data['archive'])


def entry_errors(name, entry, keys, needs_link, *, legacy=False, known=()):
    if not isinstance(entry, dict):
        return [f'{name}: must be an object']
    errors = [error for key in keys for error in mark_errors(name if key == 'mark' else f'{name}, {key}', entry.get(key))]
    if not entry.get('why') or (not legacy and (not isinstance(entry['why'], str) or not entry['why'].strip())):
        errors.append(f'{name}: missing explanation')
    if entry.get('url') or needs_link:
        try:
            check_link = link_errors if legacy else morale_link_errors
            errors += check_link(name, entry.get('url'), known=known)
        except ValueError:
            errors.append(f'{name}: invalid URL')
    return errors


def problems(data, today=None, *, legacy=False, known=()):
    """List everything wrong with the agent's file. Known links are already stored for the club."""
    if not isinstance(data, dict):
        return ['file must contain an object JSON']
    updated, today = parse_day(data.get('updated')), today or now().date()
    legacy = legacy and 'archive' not in data
    if updated is None or (not legacy and updated.isoformat() != data['updated']):
        return ['updated: date must be YYYY-MM-DD']
    wrong = [f'{key}: must be {kind}' for key, kind, wanted in (('news', 'a list', list), ('players', 'an object', dict),
                                                               ('team', 'an object', dict)) if not isinstance(data.get(key), wanted)]
    if wrong:
        return wrong
    errors = ['updated: date in the future'] if updated > today else []
    if legacy:
        news = [error for index, item in enumerate(data['news'], 1) for error in news_errors(index, item, updated, legacy=True, known=known)]
        news = news or choice_errors(data['news'], updated)
    else:
        news = evidence_errors(data, updated, known)
        if not news:
            archive = data['archive']
            if len(archive) > ARCHIVE_COUNT or archive != sorted(archive, key=archive_rank, reverse=True):
                news.append(f'archive: at most {ARCHIVE_COUNT} stories, ranked by impact, coverage and date')
    errors += news
    in_news = {name for item in stories(data) for name in item['about']} if not news else set()
    for name, entry in data['players'].items():
        criteria = ('news',) if legacy else AGENT_PLAYER
        has_opinion = isinstance(entry, dict) and any(entry.get(key) not in (0, None) for key in criteria)
        errors += entry_errors(name, entry, AGENT_PLAYER, needs_link=has_opinion and name not in in_news and not news, legacy=legacy, known=known)
    for key in AGENT_TEAM:
        errors += entry_errors(key, data['team'].get(key), ('mark',), needs_link=True, legacy=legacy, known=known)
    conclusion = data.get('conclusion')
    if not conclusion or (not legacy and (not isinstance(conclusion, str) or not conclusion.strip())):
        errors.append('conclusion: missing conclusion')
    return errors


def checked(club, data, *, legacy=False):
    """Return a valid assessment or list what to fix."""
    found = problems(data, legacy=legacy, known=stored_links(club))
    if found:
        raise MoraleError(f'{club.name}: correct the morale assessment:\n- ' + '\n- '.join(found))
    return data


def load(club):
    """Return the stored assessment, None when the team was not assessed yet."""
    data = team_text(club, 'morale')
    return None if data is None else checked(club, data, legacy=True)


def stories(data):
    return data['news'] + data.get('archive', [])


def mentioned_players(data):
    return ({name for item in stories(data) for name in item['about']} | set(data.get('players', {}))) - {TEAM}


def player_marks(signal, data):
    entry = data['players'].get(signal.name, {})
    return {'role': signal.role, 'level': signal.level, 'news': entry.get('news', 0), 'health': entry.get('health', 0)}


def is_stale(data):
    return now().date() - date.fromisoformat(data['updated']) > timedelta(days=STALE_DAYS)


def assess(club, data):
    """Return the score of the team, marks with reasons, and signals of the players."""
    signals = key_players(club, mentioned_players(data))
    scores = [(to_score(player_marks(signal, data), PLAYER_WEIGHTS), signal.minutes) for signal in signals]
    minutes_played = sum(minutes for _, minutes in scores)
    average = sum(score * minutes for score, minutes in scores) / minutes_played if minutes_played else 5
    current, usual, results = results_signal(club)
    today = date.fromisoformat(data['updated'])
    evidence = stories(data)
    marks = {'results': results, 'players': (average - 5) / 2.5, 'news': news_mark(evidence, today),
             **{key: data['team'][key]['mark'] for key in ('dressing_room', 'pressure')}}
    reasons = {
        'results': f'{number(current)} points per match in the last {RECENT_MATCHES}, ' + (
            'no basis for comparison: no Premier League games in the past three seasons' if usual is None else f'over previous Premier League seasons {number(usual)}'),
        'players': (f'minutes-weighted average for key players — {number(average, 1)}'
                    if minutes_played else 'no recorded minutes, neutral mark'),
        'news': f'average impact of {len(evidence)} stories, recent stories carry more weight',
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


def ranked_archive(club, data):
    updated = parse_day(data['updated'])
    saved = saved_news(club, updated - timedelta(days=NEWS_DAYS), updated)
    known, known_events = {item['url'] for item in saved}, {}
    for item in saved:
        if item.get('event') and not news_errors('saved', item, updated, known=known):
            for key in event_keys(item):
                if key[0] != 'event':
                    known_events.setdefault(key, item['event'])
    for item in data['news']:
        keys = event_keys(item)
        for key in keys:
            event = known_events.get(key)
            if event and ('event', ' '.join(event.casefold().split())) not in keys:
                raise MoraleError(f'{item["title"]}: use the saved event name {event}')
    archive = select_archive(data['news'], saved, updated, known)
    mentioned = {name for item in archive for name in item['about']} - {TEAM}
    if mentioned:
        known = {signal.name for signal in key_players(club, mentioned)}
        for item in archive:
            item['about'] = [name for name in item['about'] if name in known] or [TEAM]
    return archive


def main(arguments):
    names = [argument for argument in arguments if not argument.startswith('--')]
    if len(names) != (2 if '--select' in arguments else 1):
        raise SystemExit('Specify one team: python3 -m services.model.morale newcastle-united')
    club = find_club(names[0])
    if '--select' in arguments:
        path = Path(names[1])
        data = json.loads(path.read_text(encoding='utf-8'))
        updated = parse_day(data.get('updated')) if isinstance(data, dict) else None
        if not updated or updated.isoformat() != data['updated'] or updated > now().date() or not isinstance(data.get('news'), list):
            raise MoraleError('Supply a review date and a list of recent stories')
        data['archive'] = []
        errors = evidence_errors(data, updated, stored_links(club))
        if errors:
            raise MoraleError('\n'.join(errors))
        data['archive'] = ranked_archive(club, data)
        signals = key_players(club, mentioned_players({**data, 'players': {}}))
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'Selected {len(data["news"])} recent and {len(data["archive"])} earlier stories in {path}')
        return print(signals_text(club, signals))
    if '--check' not in arguments:
        return print(signals_text(club, key_players(club)))
    data = load(club)
    if data is None:
        raise SystemExit(f'{club.name}: morale is not assessed yet')
    if 'archive' not in data:
        return print(f'{club.name}: legacy review, {len(data["news"])} stories. A fresh review is required for a forecast.')
    check_players(club, data)
    print(f'{club.name}: stored morale is valid, stories {len(data["news"])}, players {len(data["players"])}')


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
