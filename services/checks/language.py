"""List stored files with Cyrillic text. The rule and its exceptions are in docs/rules/language.md.

Run python3 -B -m services.checks.language.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
PLACES = ('*.md', 'docs/**/*', 'forecasts/**/*', 'services/**/*', '_bmad-output/**/*', '.claude/agents/*', 'data/context.json')
KINDS = ('.md', '.json', '.py', '.js', '.sql')
PAGE_LABELS = ('services/match_data/betking.py', 'services/forecast/read_line.js', 'services/test_betking.py')
CYRILLIC = re.compile('[\u0400-\u052f]')


def problems(root=ROOT):
    found = []
    for file in sorted({file for place in PLACES for file in root.glob(place)}):
        name = file.relative_to(root).as_posix()
        if file.is_file() and file.suffix in KINDS and name not in PAGE_LABELS:
            lines = file.read_text(encoding='utf-8').splitlines()
            found += [f'{name}:{number}' for number, line in enumerate(lines, 1) if CYRILLIC.search(line)]
    return found


def main():
    found = problems()
    print('\n'.join(found) if found else 'All stored context is in English')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
