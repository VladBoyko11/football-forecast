"""Check that every team has the files and sections of the templates: python3 -m services.team_docs.structure."""
import sys

from services.match_data.source import ROOT

TEMPLATES = ROOT / 'docs' / 'templates' / 'team'
TEAMS = ROOT / 'docs' / 'teams'


def sections(text):
    """Return [(second-level heading, headers of its first table or None)] in order."""
    found = []
    for line in text.splitlines():
        if line.startswith('## '):
            found.append([line[3:].strip(), None])
        elif found and found[-1][1] is None and line.startswith('| '):
            found[-1][1] = [cell.strip() for cell in line.strip('|').split('|')]
    return [tuple(section) for section in found]


def file_problems(name, template, page):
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


def team_problems(folder, templates=TEMPLATES):
    found = []
    for template in sorted(templates.glob('*.md')):
        page = folder / template.name
        if not page.exists():
            found.append(f'{folder.name}: missing file {template.name}')
        else:
            found += [f'{folder.name}/{problem}' for problem in
                      file_problems(template.name, template.read_text(encoding='utf-8'), page.read_text(encoding='utf-8'))]
    known = {template.name for template in templates.iterdir()}
    found += [f'{folder.name}: missing file {name}' for name in sorted(known) if not name.endswith('.md') and not (folder / name).exists()
              and not name.startswith('.')]
    return found + [f'{folder.name}: extra file {file.name}' for file in sorted(folder.iterdir())
                    if file.name not in known and not file.name.startswith('.')]


def main():
    folders = sorted(folder for folder in TEAMS.iterdir() if folder.is_dir())
    found = [problem for folder in folders for problem in team_problems(folder)]
    print('\n'.join(found) if found else f'Consistent structure, teams — {len(folders)}, files each — {len(list(TEMPLATES.glob("*.md")))}')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
