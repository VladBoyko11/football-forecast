"""Write stored context as files: English only, never half-written, with links that work from the folder of the file."""
from pathlib import Path
import json
import os
import re

from services.match_data.source import ROOT

TEAMS = ROOT / 'docs' / 'teams'
REVIEWS = ROOT / 'data' / 'morale'
LOCAL_LINK = re.compile(r'\]\((?![a-z]+:|#)([^)\s#]+)')


def require_english(text):
    """Reject Cyrillic text. The reviewer still checks the wording."""
    if re.search(r'[\u0400-\u052f]', text):
        raise ValueError('Use English in stored project context')


def encode(data):
    """Return JSON that is easy to read and to compare in git."""
    return json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1) + '\n'


def draft_of(path, text):
    """Write the text next to its future place and return the draft."""
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    draft.write_text(text, encoding='utf-8')
    return draft


def write(path, text):
    """Replace a file in one step, so a reader never meets a part of it."""
    require_english(text)
    draft_of(path, text).replace(path)


def create(path, text):
    """Write a new file and refuse to touch an existing one."""
    require_english(text)
    draft = draft_of(path, text)
    try:
        os.link(draft, path)
    finally:
        draft.unlink()


def path_between(target, folder):
    """Return a relative path with forward slashes on every system, the way links need it."""
    return os.path.relpath(target, folder).replace(os.sep, '/')


def links_from(folder, text):
    """Turn links written from the project root into links from the folder. Links that already fit it stay."""
    def relative(found):
        is_from_root = (ROOT / found[1]).exists() and not (Path(folder) / found[1]).exists()
        return f']({path_between(ROOT / found[1], folder)}' if is_from_root else found[0]
    return LOCAL_LINK.sub(relative, text)


def links_from_root(folder, text):
    """Turn links of a file in the folder into links from the project root, the way printed pages show them."""
    return LOCAL_LINK.sub(lambda found: f']({path_between(os.path.join(folder, found[1]), ROOT)}', text)
