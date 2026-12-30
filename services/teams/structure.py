"""Check that pages have the sections and columns of the templates: python3 -m services.teams.structure [team …]."""
import sys

from services.context.texts import STORED, team_text
from services.match_data.clubs import CLUBS, find_club
from services.match_data.source import ROOT, SourceError

TEMPLATES = ROOT / 'docs' / 'templates' / 'team'


def sections(text):
    """Return [(second-level heading, headers of its first table or None)] in order."""
    found = []
    for line in text.splitlines():
        if line.startswith('## '):
            found.append([line[3:].strip(), None])
        elif found and found[-1][1] is None and line.startswith('| '):
            found[-1][1] = [cell.strip() for cell in line.strip('|').split('|')]
    return [tuple(section) for section in found]


def page_problems(name, template, page):
    expected, actual = sections(template), sections(page)
    titles = [[title for title, _ in found] for found in (expected, actual)]
    if titles[0] != titles[1]:
        missing = [title for title in titles[0] if title not in titles[1]]
        extra = [title for title in titles[1] if title not in titles[0]]
        parts = [f'missing sections: {", ".join(missing)}'] if missing else []
        parts += [f'extra sections: {", ".join(extra)}'] if extra else []
        return [f'{name}: {"; ".join(parts) or "different section order"}']
    return [f'{name}, “{title}”: columns differ from template' for (title, wanted), (_, found) in zip(expected, actual)
            if wanted and found and wanted != found]


def template(name):
    return (TEMPLATES / f'{name}.md').read_text(encoding='utf-8')


def profile_problems(text):
    return page_problems('profile', template('profile'), text)


def team_problems(club, page):
    """Compare every page of the team with its template. The page function builds a page by name."""
    names = sorted(file.stem for file in TEMPLATES.glob('*.md'))
    found = [problem for name in names for problem in page_problems(name, template(name), page(club, name))]
    found += [f'no {kind} text' for kind in STORED if team_text(club, kind) is None]
    return [f'{club.slug}: {problem}' for problem in found]


def main(slugs):
    from services.teams.__main__ import page
    clubs = [find_club(slug) for slug in slugs] or CLUBS
    found = [problem for club in clubs for problem in team_problems(club, page)]
    print('\n'.join(found) if found else f'Consistent structure, teams — {len(clubs)}, pages each — {len(list(TEMPLATES.glob("*.md")))}')
    return 1 if found else 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
