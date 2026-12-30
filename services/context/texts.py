"""Team texts written by agents: docs/teams/<team>/profile.md, coach.json and morale.json. Older versions are in git history."""
import json
import re

from services.context import files
from services.context.files import encode, links_from, links_from_root, require_english, write
from services.context.news import save_news

FILES = {'profile': 'profile.md', 'coach': 'coach.json', 'morale': 'morale.json'}
KINDS = tuple(FILES)
EXTERNAL_LINK = re.compile(r'"(https?://[^"\s]+)"|\]\((https?://[^)\s]+)\)')


def text_file(club, kind):
    return files.TEAMS / club.slug / FILES[kind]


def team_text(club, kind):
    """Return the profile with links from the project root, or the coach or morale text as an object. None when there is none."""
    file = text_file(club, kind)
    if not file.is_file():
        return None
    text = file.read_text(encoding='utf-8')
    return links_from_root(file.parent, text) if kind == 'profile' else json.loads(text)


def links_in(text):
    """Return external links of a text, both Markdown links and values of JSON."""
    return {value or link for value, link in EXTERNAL_LINK.findall(text)}


def stored_links(club):
    """Return external links in the stored texts and news of the club."""
    return {link for file in (files.TEAMS / club.slug).glob('*') if file.is_file() for link in links_in(file.read_text(encoding='utf-8'))}


def save_text(club, kind, content):
    """Store a checked text of a team. A review older than the stored one is refused, since only the latest is kept.

    The whole text is checked before the news of a morale review is written, so a refused review changes nothing.
    """
    file = text_file(club, kind)
    if kind == 'profile':
        return write(file, links_from(file.parent, content.rstrip() + '\n'))
    known = team_text(club, kind)
    if known and known['updated'] > content['updated']:
        raise ValueError(f'{club.name}: the stored {kind} review of {known["updated"]} is newer than {content["updated"]}')
    text = encode(content)
    require_english(text)
    if kind == 'morale':
        save_news(club, content['news'])
    write(file, text)
