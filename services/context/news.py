"""Every story ever saved about a team: python3 -m services.context.news [<team>] [--search words] [--since YYYY-MM-DD]."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from functools import lru_cache
import json
import re
import unicodedata

from services.context import files
from services.context.files import encode, write
from services.match_data.clubs import CLUBS, find_club

SHOWN = 40
STORY_FIELDS = ('date', 'title', 'source', 'url', 'outlets', 'about', 'impact', 'why')
SEARCHED = ('title', 'why', 'about')
SPECIAL_LETTERS = str.maketrans({'ı': 'i', 'ø': 'o', 'ł': 'l', 'đ': 'd', 'ð': 'd', 'ß': 'ss', 'æ': 'ae', 'œ': 'oe'})
VOWEL = re.compile('[aeiouy]')
VERB_ENDINGS, LONG_ENDINGS = ('ing', 'ed'), ('ment', 'er', 'ion', 'ly')
LEAST_STEM, LEAST_LONG_STEM = 3, 5


def news_file(club):
    return files.TEAMS / club.slug / 'news.json'


def stored_news(club):
    """Return saved stories of the club, the newest first."""
    file = news_file(club)
    return json.loads(file.read_text(encoding='utf-8')) if file.is_file() else []


def save_news(club, stories, moment=None):
    """Keep earlier stories and mark only those of the latest review as current."""
    saved = (moment or datetime.now(timezone.utc)).isoformat(timespec='seconds')
    known = {(item['date'], item['url']): {**item, 'is_current': False} for item in stored_news(club)}
    for story in stories:
        key = story['date'], story['url']
        before = known.get(key, {})
        fields = {name: story.get(name) for name in STORY_FIELDS}
        event = story.get('event') or before.get('event')
        known[key] = {**fields, **({'event': event} if event else {}), 'is_current': True,
                      'first_saved': before.get('first_saved', saved), 'last_saved': saved}
    write(news_file(club), encode(sorted(known.values(), key=lambda item: item['date'], reverse=True)))


def saved_news(club, since, until):
    """Return every story between two days in the format of the review, for the ranked archive."""
    wanted = (*STORY_FIELDS, 'event')
    return [{name: item[name] for name in wanted if name in item} for item in stored_news(club)
            if since.isoformat() <= item['date'] <= until.isoformat()]


def plain(text):
    """Drop accents and case, so that Kadioglu finds Kadıoğlu."""
    letters = unicodedata.normalize('NFKD', text.casefold().translate(SPECIAL_LETTERS))
    return ''.join(letter for letter in letters if not unicodedata.combining(letter))


def without_ending(word, endings, least):
    """Cut the first ending that leaves enough of the word, and undo a doubled consonant: planned gives plan."""
    for ending in endings:
        root = word[:-len(ending)]
        if word.endswith(ending) and len(root) >= least and VOWEL.search(root):
            return root[:-1] if root[-1] == root[-2] and root[-1] not in 'aeiouylsz' else root
    return word


def singular(word):
    if word.endswith('ies') and len(word) > LEAST_STEM + 1:
        return word[:-3] + 'y'
    is_plural = word.endswith('s') and not word.endswith(('ss', 'us', 'is')) and len(word) > LEAST_STEM
    return word[:-1] if is_plural else word


@lru_cache(maxsize=None)
def stem(word):
    """Bring forms of an English word together: coach and coaches, signed and signing, appointed and appointment."""
    word = singular(word)
    word = word[:-1] if word.endswith('eed') and len(word) > 5 else without_ending(word, VERB_ENDINGS, LEAST_STEM)
    word = without_ending(word, LONG_ENDINGS, LEAST_LONG_STEM)
    if word.endswith('e') and len(word) > LEAST_STEM:
        return word[:-1]
    return word[:-1] + 'i' if word.endswith('y') and len(word) > 2 and not VOWEL.match(word[-2]) else word


def stems(text):
    return [stem(word) for word in re.findall(r'[^\W_]+', plain(text))]


def alternatives(words):
    """Split a search by OR. Each part is a list of (is wanted, phrase), and all its phrases must fit."""
    found, is_wanted = [[]], True
    for token in re.findall(r'"[^"]+"|\S+', words):
        if token == 'OR':
            found.append([])
        elif token == 'NOT':
            is_wanted = False
        elif token != 'AND' and stems(token):
            found[-1].append((is_wanted, stems(token)))
            is_wanted = True
    return [part for part in found if any(wanted for wanted, _ in part)]


def hits(phrase, words):
    size = len(phrase)
    return sum(words[start:start + size] == phrase for start in range(len(words) - size + 1))


def relevance(story, parts):
    """Return how often the wanted phrases occur in a story, zero when no part fits."""
    fields = [stems(' '.join(story[name]) if name == 'about' else story[name]) for name in SEARCHED]
    found = 0
    for part in parts:
        counts = [(wanted, sum(hits(phrase, words) for words in fields)) for wanted, phrase in part]
        if all(bool(count) == wanted for wanted, count in counts):
            found += sum(count for _, count in counts)
    return found


def find_news(club=None, words=None, since=None, until=None, limit=SHOWN):
    """Return saved stories with the club name, the best text match first, otherwise the newest first."""
    rows = [{**item, 'team': one.name} for one in ([club] if club else CLUBS) for item in stored_news(one)
            if (not since or item['date'] >= since) and (not until or item['date'] <= until)]
    rows.sort(key=lambda item: item['date'], reverse=True)
    if words:
        parts = alternatives(words)
        if not parts:
            raise ValueError(f'Cannot read this search: {words}')
        ranked = [(relevance(item, parts), item) for item in rows]
        rows = [item for found, item in sorted(ranked, key=lambda pair: -pair[0]) if found]
    return rows[:limit]


def line(item):
    state = 'current review' if item['is_current'] else 'archive'
    return f"{item['date']} | {item['team']} | {item['impact']:+d} | {state} | {item['title']} | {item['why']} | {item['url']}"


def main(args=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('team', nargs='?', help='Team slug, all teams when omitted')
    parser.add_argument('--search', help='Words to find. Join synonyms with OR')
    parser.add_argument('--since', help='First day, YYYY-MM-DD')
    parser.add_argument('--limit', type=int, default=SHOWN)
    options = parser.parse_args(args)
    try:
        found = find_news(find_club(options.team) if options.team else None, options.search, options.since, limit=options.limit)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print('\n'.join(map(line, found)) or 'No saved stories match')


if __name__ == '__main__':
    main()
