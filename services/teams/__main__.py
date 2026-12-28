"""Read, refresh and save team data in the local database.

python3 -m services.teams                                     teams and pages
python3 -m services.teams arsenal form#summary tactics        pages or single sections
python3 -m services.teams team:arsenal/form#summary           the same by a stored link
python3 -m services.teams --refresh arsenal chelsea           new data from the sources
python3 -m services.teams --refresh arsenal chelsea --fresh-schedule   check results again after a match
python3 -m services.teams --save arsenal morale draft.json    a checked text: profile, coach or morale
"""
from contextlib import closing
from pathlib import Path
import json
import re
import sqlite3
import sys

from services.database import connect, sync
from services.database.texts import KINDS, export, save_text
from services.match_data import snapshots, store
from services.match_data.clubs import CLUBS, find_club
from services.match_data.source import SourceError
from services.model import coach as coach_model, morale as morale_model
from services.model.coach import CoachError
from services.model.morale import MoraleError
from services.teams import coach, europe, events, form, head_to_head, lineups, morale, ratings, seasons, squad, tactics
from services.teams.sections import section_of
from services.teams.structure import profile_problems

PAGES = {
    'form': ('current form', form),
    'squad': ('players and absences', squad),
    'lineups': ('lineups and units', lineups),
    'ratings': ('player ratings', ratings),
    'morale': ('morale', morale),
    'coach': ('coach', coach),
    'tactics': ('formations and tactics', tactics),
    'events': ('cards, corners and set pieces', events),
    'europe': ('European competitions', europe),
    'head-to-head': ('head to head', head_to_head),
    'seasons': ('season history', seasons),
}
PROFILE = 'profile'
LINK = re.compile(r'team:([a-z-]+)/([a-z-]+(?:#[\w-]+)?)')


def data_moment(club):
    moment = store.refreshed(club.id)
    return f'{moment[:16].replace("T", " ")} UTC' if moment else 'an unknown date'


def page(club, name):
    """Return a page of the team as Markdown."""
    if name == PROFILE:
        text = store.team_text(club.id, PROFILE)
        return text or f'# {club.name}\n\nNo profile yet. It is written by [team analyst](services/forecast/agents/team-analyst.md).\n'
    if name not in PAGES:
        raise SystemExit(f'No page {name}. Pages: {", ".join((PROFILE, *PAGES))}')
    title, module = PAGES[name]
    return f'# {club.name}: {title}\n\nData from {data_moment(club)}.\n\n{module.render(club)}'


def read(club, target):
    """Return a page, or one section of it for a target like form#summary."""
    name, _, wanted = target.partition('#')
    text = page(club, name)
    return section_of(text, wanted) if wanted else text


def index():
    teams = '\n'.join(f'- {club.slug}: {club.name}, data from {data_moment(club)}' for club in CLUBS)
    pages = '\n'.join(f'- {name}: {title}' for name, title in ((PROFILE, 'who they are and what to expect'),
                                                               *((name, title) for name, (title, _) in PAGES.items())))
    return f'Teams\n\n{teams}\n\nPages\n\n{pages}'


def refresh(clubs, *, fresh_schedule=False):
    """Load new data of the teams. A failed source leaves the stored data untouched."""
    with closing(connect()) as db:
        if fresh_schedule:
            snapshots.refresh_schedules(clubs)
        sync(db, live=True, clubs=clubs)


def draft(kind, path):
    text = Path(path).read_text(encoding='utf-8')
    if kind == PROFILE:
        return text
    try:
        return json.loads(text)
    except ValueError as error:
        raise SystemExit(f'{path} is not valid JSON: {error}')


def broken_references(club, kind, content):
    """Check references to stored pages. A profile may point to its own new sections."""
    from services.checks.links import reference_problems
    text = content if kind == PROFILE else json.dumps(content, ensure_ascii=False)
    return reference_problems(text, {f'team:{club.slug}/{PROFILE}': text} if kind == PROFILE else {})


def check(club, kind, content):
    """Refuse a text with errors before anything is stored."""
    if kind == 'coach':
        coach_model.checked(club, content)
        current = coach_model.current_coach(club)
        if current and current.id != content['coach_id']:
            raise CoachError(f'{club.name}: the coach in charge is {current.name}, coach_id {current.id}')
    elif kind == 'morale':
        morale_model.checked(club, content)
        if content['archive'] != morale_model.ranked_archive(club, content):
            raise MoraleError(f'{club.name}: run services.model.morale {club.slug} --select on the draft first')
        morale_model.check_players(club, content)
    else:
        found = profile_problems(content)
        if found:
            raise SystemExit(f'{club.name}: correct the profile:\n- ' + '\n- '.join(found))
    broken = broken_references(club, kind, content)
    if broken:
        raise SystemExit(f'{club.name}: correct the references:\n- ' + '\n- '.join(broken))


def save(club, kind, path):
    """Check and store an agent's text, then update the tracked copy."""
    if kind not in KINDS:
        raise SystemExit(f'Unknown text {kind}. Texts: {", ".join(KINDS)}')
    content = draft(kind, path)
    check(club, kind, content)
    with closing(connect()) as db:
        with db:
            save_text(db, club, kind, content)
        export(db)
    store.forget()
    print(f'{club.name}: {kind} saved')
    if kind == 'coach':
        try:
            refresh([club])
        except SourceError as error:
            print(f'Matches of new jobs are not loaded yet, run --refresh {club.slug} later: {error}')


def main(arguments):
    if not arguments:
        return print(index())
    if arguments[0] == '--refresh' and len(arguments) > 1:
        fresh_schedule = '--fresh-schedule' in arguments
        clubs = [find_club(slug) for slug in arguments[1:] if slug != '--fresh-schedule']
        if not clubs:
            raise SystemExit(__doc__)
        refresh(clubs, fresh_schedule=fresh_schedule)
        return print(f'Refreshed: {", ".join(club.name for club in clubs)}')
    if arguments[0] == '--save' and len(arguments) == 4:
        return save(find_club(arguments[1]), *arguments[2:])
    if arguments[0].startswith('--'):
        raise SystemExit(__doc__)
    links = [LINK.fullmatch(argument) for argument in arguments]
    if all(links):
        wanted = [(find_club(link[1]), link[2]) for link in links]
    else:
        wanted = [(find_club(arguments[0]), target) for target in arguments[1:] or [PROFILE]]
    print('\n\n'.join(read(club, target).strip() for club, target in wanted))


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable, stored data unchanged: {error}')
    except (CoachError, MoraleError, ValueError, sqlite3.Error) as error:
        raise SystemExit(str(error))
