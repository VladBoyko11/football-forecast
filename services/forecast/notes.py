"""Check what the analysts wrote about one match: its character, cards and corners. An error names the field to fix.

python3 -m services.forecast.notes character|cards|corners <fixture id>   check a note in data/notes before the forecast, offline
"""
from argparse import ArgumentParser
from datetime import datetime, timezone
import json

from services.context.files import require_english
from services.match_data.clubs import CLUBS
from services.match_data.matches import CURRENT_SEASON, team_matches
from services.match_data.robots import link_errors
from services.match_data.source import ROOT, SourceError
from services.model.activity import ACTIVITIES, BOTH, other
from services.model.character import CONFIDENCE, TEMPOS
from services.model.events import SIDES
from services.model.markets import COUNT_MARKETS, analyst_of

COMMON_FIELDS = {'fixture_id', 'observed_at', 'confidence', 'summary', 'sources'}
CHARACTER_FIELDS = COMMON_FIELDS | {'tempo', 'activity', 'attacking_side', 'deep_side', 'alternate'}
COUNT_FIELDS = COMMON_FIELDS | {'risks', 'rejected'}
REJECTED_FIELDS = {'market', 'selection', 'line', 'why'}
LONGEST_TEXT = 700
CHARACTER_TITLE = 'Match character'
COUNT_TITLES = {'cards': 'Cards note', 'corners': 'Corners note'}
NOTES = ROOT / 'data' / 'notes'
ENDINGS = {'character': '', 'cards': '-cards', 'corners': '-corners'}


def read_json(path):
    """Read a file written before the forecast, None when it was not given."""
    if path is None:
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except ValueError as error:
        raise ValueError(f'{path} is not valid JSON: {error}') from error


def fail(title, field, problem):
    raise ValueError(f'{title}, {field}: {problem}')


def moment_of(value):
    """Return a moment with a time zone, None when the value is something else."""
    try:
        moment = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (AttributeError, ValueError):
        return None
    return moment if moment.tzinfo else None


def check_fields(title, data, wanted):
    if not isinstance(data, dict) or set(data) != wanted:
        raise ValueError(f'{title} needs exactly these fields: {", ".join(sorted(wanted))}')


def check_text(title, field, value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= LONGEST_TEXT:
        fail(title, field, f'must have 1 to {LONGEST_TEXT} characters')


def check_choice(title, field, value, allowed):
    if value not in allowed:
        fail(title, field, f'{value} is not one of {", ".join(map(str, allowed))}')


def check_common(title, note, fixture, now):
    """Check what every note has: the match, the time, confidence, a summary and sources."""
    require_english(json.dumps(note, ensure_ascii=False))
    if note['fixture_id'] != fixture.id:
        fail(title, 'fixture_id', f'{note["fixture_id"]} is another match, expected {fixture.id}')
    moment = moment_of(note['observed_at'])
    if moment is None:
        fail(title, 'observed_at', 'needs a time with a time zone')
    if moment > now:
        fail(title, 'observed_at', 'the time is in the future')
    check_choice(title, 'confidence', note['confidence'], tuple(CONFIDENCE))
    check_text(title, 'summary', note['summary'])
    if not isinstance(note['sources'], list) or not note['sources']:
        fail(title, 'sources', 'cite pages from docs/rules/sources.md')
    for url in note['sources']:
        for problem in link_errors('sources', url):
            raise ValueError(f'{title}, {problem}')


def check_behaviour(title, note):
    """Refuse a call that contradicts itself: who attacks, who sits deep and what kind of game it is must fit together."""
    attacking, deep = note['attacking_side'], note['deep_side']
    check_choice(title, 'activity', note['activity'], ACTIVITIES)
    check_choice(title, 'attacking_side', attacking, (None, *SIDES, BOTH))
    check_choice(title, 'deep_side', deep, (None, *SIDES))
    if note['activity'] == 'active' and attacking != BOTH:
        fail(title, 'attacking_side', f'an active game needs {BOTH}, because both teams attack')
    if note['activity'] == 'passive' and attacking not in SIDES:
        fail(title, 'attacking_side', 'a passive game needs the one team that keeps the ball')
    if attacking == BOTH and deep:
        fail(title, 'deep_side', 'must be null when both teams attack')
    if note['activity'] == 'passive' and deep != other(attacking):
        fail(title, 'deep_side', f'must be {other(attacking)} in a passive game, where the other team attacks')
    if deep and deep == attacking:
        fail(title, 'deep_side', 'the attacking team cannot be the one that sits deep')


def check_character(note, fixture, now):
    """Return the match analyst's call. It is a judgement, so it must be dated, sourced and in English."""
    if note is None:
        return None
    check_fields(CHARACTER_TITLE, note, CHARACTER_FIELDS)
    check_common(CHARACTER_TITLE, note, fixture, now)
    check_choice(CHARACTER_TITLE, 'tempo', note['tempo'], TEMPOS)
    check_behaviour(CHARACTER_TITLE, note)
    check_text(CHARACTER_TITLE, 'alternate', note['alternate'])
    return note


def check_rejection(title, kind, rejection):
    """Check one rejected selection. An analyst may only reject a selection of their own markets, with a reason."""
    check_fields(title, rejection, REJECTED_FIELDS)
    market, line = rejection['market'], rejection['line']
    if not isinstance(market, str) or analyst_of(market) != kind:
        fail(title, 'market', f'{market} is not a {kind} market')
    has_line = market in COUNT_MARKETS
    check_choice(title, 'selection', rejection['selection'], ('over', 'under') if has_line else ('home', 'draw', 'away'))
    if line is not None and not (has_line and type(line) in (int, float) and line > 0 and line % 1 == 0.5):
        fail(title, 'line', f'{line} must be a half line such as 4.5, or null for every line')
    check_text(title, 'why', rejection['why'])


def check_counts(kind, note, fixture, now):
    """Return the note of the card or the corner analyst."""
    if note is None:
        return None
    title = COUNT_TITLES[kind]
    check_fields(title, note, COUNT_FIELDS)
    check_common(title, note, fixture, now)
    check_text(title, 'risks', note['risks'])
    if not isinstance(note['rejected'], list):
        fail(title, 'rejected', 'must be a list, empty when nothing is rejected')
    for index, rejection in enumerate(note['rejected'], 1):
        check_rejection(f'{title}, rejected {index}', kind, rejection)
    return note


def coming_match(fixture_id, now):
    """Return the match a note is about. After kickoff no note is needed."""
    for club in CLUBS:
        for match in team_matches(club.id, CURRENT_SEASON):
            if match.id == fixture_id and not match.finished and match.kickoff > now:
                return match
    raise ValueError(f'No coming match with the fixture ID {fixture_id} in the saved data')


def main(arguments=None):
    parser = ArgumentParser(description='Check one note of an analyst before the forecast, without going online')
    parser.add_argument('kind', choices=tuple(ENDINGS))
    parser.add_argument('fixture_id')
    options = parser.parse_args(arguments)
    now, file = datetime.now(timezone.utc), NOTES / f'{options.fixture_id}{ENDINGS[options.kind]}.json'
    try:
        fixture, note = coming_match(options.fixture_id, now), read_json(file)
        if note is None:
            raise ValueError(f'{file.name} holds no note')
        if options.kind == 'character':
            check_character(note, fixture, now)
        else:
            check_counts(options.kind, note, fixture, now)
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}') from error
    except (ValueError, OSError) as error:
        raise SystemExit(f'Not valid. {error}') from error
    print(f'Valid: {file.name}, {fixture.home} – {fixture.away}')


if __name__ == '__main__':
    main()
