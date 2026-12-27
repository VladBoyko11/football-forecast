"""Find broken links, missing headings, unlinked mentions and pages the agent cannot reach from AGENTS.md."""
from pathlib import Path
from urllib.parse import unquote
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
START = 'AGENTS.md'
CONTEXT = ('*.md', 'docs/**/*.md', 'forecasts/*.md', 'services/*/*.md', 'services/*/agents/*.md', '.claude/agents/*.md')
EXAMPLES = ('docs/templates/team/', 'docs/templates/forecast.md')
TEAM_PAGES, TEAM_DISTANCE = 'docs/teams/', 2
ENTRIES = ('CLAUDE.md', '.claude/agents/')
LINK = re.compile(r'(?<!!)\[[^\]]*\]\(([^)\s]+)\)')
BARE = re.compile(r'(?<![\w/.@-])((?:[\w-]+/)*[\w-]+\.md)\b')


def prose(text):
    """Drop front matter, code blocks and inline code, where paths are only examples."""
    text = re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S)
    return re.sub(r'```.*?```|`[^`\n]*`', '', text, flags=re.S)


def anchors(path):
    """Return heading anchors the way GitHub builds them."""
    found = set()
    for title in re.findall(r'^#{1,6} +(.+?) *$', path.read_text(encoding='utf-8'), re.M):
        title = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', title)
        found.add(re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-'))
    return found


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
    found += [f'{names[file]}: more than {TEAM_DISTANCE} links from {START}' for file in files
              if names[file].startswith(TEAM_PAGES) and reached.get(file, 0) > TEAM_DISTANCE]
    if found:
        print('\n'.join(found))
        return 1
    farthest = max(reached.values())
    print(f'Links valid, files — {len(files)}, maximum distance from {START} — is {farthest} links')
    return 0


if __name__ == '__main__':
    sys.exit(main())
