"""Find broken links, missing headings, unlinked mentions and pages the agent cannot reach from AGENTS.md.

References to stored pages, like team:arsenal/form#summary and tactics:low-block, are checked in files and in stored texts.
Run python3 -B -m services.checks.links.
"""
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote
import json
import re
import sys

from services.match_data import store
from services.match_data.clubs import CLUBS, find_club
from services.match_data.source import ROOT
from services.tactics.__main__ import read as read_tactic
from services.teams.__main__ import page as team_page
from services.teams.sections import anchor as anchor_of, headings

START = 'AGENTS.md'
CONTEXT = ('*.md', 'docs/**/*.md', 'forecasts/*.md', 'services/*.md', 'services/*/*.md', 'services/*/agents/*.md', '.claude/agents/*.md')
EXAMPLES = ('docs/templates/team/', 'docs/templates/forecast.md')
ENTRIES = ('CLAUDE.md', '.claude/agents/')
LINK = re.compile(r'(?<!!)\[[^\]]*\]\(([^)\s]+)\)')
REFERENCE = re.compile(r'\]\(((?:team|tactics):[^)\s]+)\)')
BARE = re.compile(r'(?<![\w/.@-])((?:[\w-]+/)*[\w-]+\.md)\b')


def prose(text):
    """Drop front matter, code blocks and inline code, where paths are only examples."""
    text = re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S)
    return re.sub(r'```.*?```|`[^`\n]*`', '', text, flags=re.S)


def anchors(path):
    """Return heading anchors the way GitHub builds them."""
    return {anchor_of(title) for _, title, _ in headings(path.read_text(encoding='utf-8'))}


@lru_cache(maxsize=None)
def stored_anchors(name):
    """Return anchors of a stored page, or None when there is no such page."""
    kind, _, rest = name.partition(':')
    try:
        if kind == 'tactics':
            text = read_tactic(rest)
        else:
            slug, _, page = rest.partition('/')
            text = team_page(find_club(slug), page)
    except (SystemExit, ValueError):
        return None
    return frozenset(anchor_of(title) for _, title, _ in headings(text))


def reference_problems(text, drafts=None):
    """Check references to stored pages and their sections. Drafts are {page name: text} not stored yet."""
    found = []
    for target in sorted(set(REFERENCE.findall(text))):
        name, _, wanted = target.partition('#')
        draft = (drafts or {}).get(name)
        known = stored_anchors(name) if draft is None else {anchor_of(title) for _, title, _ in headings(draft)}
        if known is None:
            found.append(f'no stored page — {target}')
        elif wanted and wanted not in known:
            found.append(f'no stored section — {target}')
    return found


def stored_problems():
    """Check references inside texts and tactics kept in the database."""
    slugs = {club.id: club.slug for club in CLUBS}
    texts = [(f'{slugs[club.id]} {kind}', store.team_text(club.id, kind)) for club in CLUBS for kind in ('profile', 'coach', 'morale')]
    texts += [(f"tactic {row['slug']}", dict(row)) for row in store.rows('SELECT * FROM tactics')]
    return [f'{name}: {problem}' for name, content in texts if content
            for problem in reference_problems(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))]


def targets(path):
    """Return local links of a page as (link text, file, anchor)."""
    for target in LINK.findall(prose(path.read_text(encoding='utf-8'))):
        if not re.match(r'[a-z]+:', target):
            name, _, anchor = unquote(target).partition('#')
            yield target, (path.parent / name).resolve() if name else path, anchor


def problems(path, root):
    found, known = [], {}
    for target, file, anchor in targets(path):
        if not file.exists():
            found.append(f'missing file — {target}')
        elif anchor and anchor not in known.setdefault(file, anchors(file)):
            found.append(f'missing heading — {target}')
    found += reference_problems(prose(path.read_text(encoding='utf-8')))
    for name in BARE.findall(LINK.sub('', prose(path.read_text(encoding='utf-8')))):
        if (root / name).exists() or (path.parent / name).exists():
            found.append(f'mentioned without a link — {name}')
    return found


def distances(root):
    """Return {page: number of links from AGENTS.md}."""
    start = (root / START).resolve()
    found, queue = {start: 0}, [start]
    for page in queue:
        for _, file, _ in targets(page):
            if file.suffix == '.md' and file.exists() and file not in found:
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
        found += stored_problems()
    if found:
        print('\n'.join(found))
        return 1
    farthest = max(reached.values())
    print(f'Links valid, files — {len(files)}, maximum distance from {START} — is {farthest} links')
    return 0


if __name__ == '__main__':
    sys.exit(main())
