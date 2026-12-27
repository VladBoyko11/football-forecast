"""Refresh generated team files: python3 -m services.team_docs newcastle-united manchester-city."""
from contextlib import closing
import sys

from services.database import connect, sync
from services.match_data.clubs import find_club
from services.match_data.markdown import now
from services.match_data.source import ROOT, SourceError
from services.model.coach import CoachError
from services.model.morale import MoraleError
from services.team_docs import coach, europe, events, form, head_to_head, lineups, morale, ratings, seasons, squad, tactics

TEAMS = ROOT / 'docs' / 'teams'
DESCRIPTION = ROOT / 'docs' / 'templates' / 'team' / 'README.md'
PAGES = (
    ('form.md', 'current form', form),
    ('squad.md', 'players and absences', squad),
    ('lineups.md', 'lineups and units', lineups),
    ('ratings.md', 'player ratings', ratings),
    ('morale.md', 'morale', morale),
    ('coach.md', 'coach', coach),
    ('tactics.md', 'formations and tactics', tactics),
    ('events.md', 'cards, corners and set pieces', events),
    ('europe.md', 'European competitions', europe),
    ('head-to-head.md', 'head to head', head_to_head),
    ('seasons.md', 'season history', seasons),
)


def navigation(current):
    """Link every page of the team, so the agent can jump without going back to the index."""
    links = ['[team profile](README.md)'] + [f'[{title}]({name})' for name, title, _ in PAGES if name != current]
    return ' · '.join(links + ['[all teams](../README.md)'])


def page(club, name, title, body):
    return f'''# {club.name}: {title}

Related: {navigation(name)}

Generated {now():%d.%m.%Y %H:%M} Kyiv time using `python3 -m services.team_docs {club.slug}`. Do not edit manually: the next run overwrites this file. See [sources](../../sources.md).

{body}'''


def pages(club):
    return {name: page(club, name, title, module.render(club)) for name, title, module in PAGES}


def write(club, texts):
    folder = TEAMS / club.slug
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        (folder / name).write_text(text, encoding='utf-8')
    description = folder / 'README.md'
    if not description.exists():
        description.write_text(DESCRIPTION.read_text(encoding='utf-8').replace('{Team}', club.name), encoding='utf-8')
        print(f'{club.name}: created a profile template README.md, the agent fills it in')
    for name, role in (('morale.json', 'morale-analyst'), ('coach.json', 'coach-analyst')):
        if not (folder / name).exists():
            print(f'{club.name}: missing {name}, written by {role} using template docs/templates/team/{name}')
    print(f'{club.name}: updated {", ".join(texts)} in {folder.relative_to(ROOT)}')


def refresh(clubs):
    with closing(connect()) as db:
        sync(db, live=True, clubs=clubs)


def main(slugs):
    """Render every page of every team first, so a failed source leaves all old files untouched.

    The database is refreshed first: it feeds events.md and keeps the history of news and assessments.
    """
    if not slugs:
        raise SystemExit('Specify a team: python3 -m services.team_docs newcastle-united')
    clubs = [find_club(slug) for slug in slugs]
    try:
        refresh(clubs)
        ready = [(club, pages(club)) for club in clubs]
    except SourceError as error:
        raise SystemExit(f'Source unavailable, no files changed: {error}')
    except (CoachError, MoraleError) as error:
        raise SystemExit(f'No files changed. {error}')
    for club, texts in ready:
        write(club, texts)


if __name__ == '__main__':
    main(sys.argv[1:])
