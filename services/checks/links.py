"""Find broken links, missing headings, unlinked mentions and pages the agent cannot reach from AGENTS.md.

References to printed team pages, like team:arsenal/form#summary, are checked in files and in the JSON texts of the teams.
Run python3 -B -m services.checks.links.
"""
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote
import re
import sys

from services.context.texts import text_file
from services.match_data.clubs import CLUBS, find_club
from services.match_data.markdown import now
from services.match_data.robots import link_errors
from services.match_data.source import ROOT, SourceError
from services.teams.__main__ import page as team_page
from services.teams.sections import anchor as anchor_of, headings

START = 'AGENTS.md'
CONTEXT = ('*.md', 'docs/**/*.md', 'forecasts/*.md', 'services/*.md', 'services/*/*.md', 'services/*/agents/*.md', '.claude/agents/*.md')
EXAMPLES = ('docs/templates/team/', 'docs/templates/forecast.md')
ENTRIES = ('CLAUDE.md', '.claude/agents/')
FORECAST_DAY = re.compile(r'forecasts/(\d{4}-\d\d-\d\d)-')
LINK = re.compile(r'(?<!!)\[[^\]]*\]\(([^)\s]+)\)')
SCHEME = re.compile(r'([a-z]+):')
KNOWN_SCHEMES = ('https', 'http', 'mailto', 'team')
REFERENCE = re.compile(r'\]\((team:[^)\s]+)\)')
LINKS_PAGE = 'docs/links.md'
BARE = re.compile(r'(?<![\w/.@-])((?:[\w-]+/)*[\w-]+\.md)\b')


def prose(text):
    """Drop front matter, code blocks and inline code, where paths are only examples."""
    text = re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S)
    return re.sub(r'```.*?```|`[^`\n]*`', '', text, flags=re.S)


def anchors_of(text):
    """Return heading anchors the way GitHub builds them."""
    return frozenset(anchor_of(title) for _, title, _ in headings(text))


@lru_cache(maxsize=None)
def printed_anchors(name):
    """Return anchors of a printed team page, or None when there is no such page."""
    slug, _, page = name.partition(':')[2].partition('/')
    try:
        return anchors_of(team_page(find_club(slug), page))
    except (SystemExit, ValueError):
        return None


def reference_problems(text, drafts=None):
    """Check references to printed pages and their sections. Drafts are {page name: text} not stored yet."""
    found = []
    for target in sorted(set(REFERENCE.findall(text))):
        name, _, wanted = target.partition('#')
        draft = (drafts or {}).get(name)
        known = printed_anchors(name) if draft is None else anchors_of(draft)
        if known is None:
            found.append(f'no team page — {target}')
        elif wanted and wanted not in known:
            found.append(f'no section on the team page — {target}')
    return found


def local_links(text, folder):
    """Yield links to files as (link text, file or None for the same page, anchor)."""
    for target in LINK.findall(prose(text)):
        if not SCHEME.match(target):
            name, _, anchor = unquote(target).partition('#')
            yield target, (folder / name).resolve() if name else None, anchor


def text_problems(text, folder, drafts=None, has_pages=True):
    """Check every link of a text that lies in the folder. Printed team pages are left out when the text is older than they are."""
    found = []
    for target, file, anchor in local_links(text, folder):
        if file and not file.exists():
            found.append(f'missing file — {target}')
        elif anchor and anchor not in anchors_of(file.read_text(encoding='utf-8') if file else text):
            found.append(f'missing heading — {target}')
    schemes = ((target, SCHEME.match(target)) for target in LINK.findall(prose(text)))
    found += [f'unknown kind of link — {target}' for target, scheme in schemes if scheme and scheme[1] not in KNOWN_SCHEMES]
    return found + (reference_problems(prose(text), drafts) if has_pages else [])


def json_problems():
    """Check links in the coach texts, which are written from the project root."""
    files = [text_file(club, 'coach') for club in CLUBS]
    return [f'{file.relative_to(ROOT)}: {problem}' for file in files if file.is_file()
            for problem in text_problems(file.read_text(encoding='utf-8'), ROOT)]


def outlet_problems():
    """Check that docs/links.md sends agents only to outlets the sources rule allows. It does not open the pages."""
    text = prose((ROOT / LINKS_PAGE).read_text(encoding='utf-8'))
    return [f'{LINKS_PAGE}: {problem}' for url in LINK.findall(text) if url.startswith('http') for problem in link_errors(url, url)]


def is_past_forecast(name):
    found = FORECAST_DAY.match(name)
    return bool(found) and date.fromisoformat(found[1]) < now().date()


def problems(path, root):
    """Check one file. A forecast is not changed after its match, while the team pages it refers to are, so then those references are left out."""
    text = path.read_text(encoding='utf-8')
    found = text_problems(text, path.parent, has_pages=not is_past_forecast(path.relative_to(root).as_posix()))
    for name in BARE.findall(LINK.sub('', prose(text))):
        if (root / name).exists() or (path.parent / name).exists():
            found.append(f'mentioned without a link — {name}')
    return found


def distances(root):
    """Return {page: number of links from AGENTS.md}."""
    start = (root / START).resolve()
    found, queue = {start: 0}, [start]
    for page in queue:
        for _, file, _ in local_links(page.read_text(encoding='utf-8'), page.parent):
            if file and file.suffix == '.md' and file.exists() and file not in found:
                found[file] = found[page] + 1
                queue.append(file)
    return found


def main(root=ROOT):
    root = Path(root).resolve()
    files = sorted({file.resolve() for pattern in CONTEXT for file in root.glob(pattern)})
    names = {file: file.relative_to(root).as_posix() for file in files}
    checked = [file for file in files if not names[file].startswith(EXAMPLES)]
    found = [f'{names[file]}: {text}' for file in checked for text in problems(file, root)]
    reached = distances(root)
    found += [f'{names[file]}: unreachable from {START}' for file in files
              if file not in reached and not names[file].startswith(ENTRIES)]
    if root == ROOT:
        found += json_problems() + outlet_problems()
    if found:
        print('\n'.join(found))
        return 1
    farthest = max(reached.values())
    print(f'Links valid, files — {len(files)}, maximum distance from {START} — is {farthest} links')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
