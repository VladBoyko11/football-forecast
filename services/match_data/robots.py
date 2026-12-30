"""Tell whether a site lets Anthropic robots read a page: python3 -m services.match_data.robots <url> [<url> …]."""
from urllib.parse import urlsplit
import gzip
import re
import sys
import urllib.error
import urllib.request

from services.match_data.source import ROOT, USER_AGENT

ROBOTS = ('ClaudeBot', 'Claude-User', 'Claude-SearchBot', 'Claude-Web', 'anthropic-ai')
BLOCKED_SITES = (
    'football-data.co.uk', 'espn.com', 'espn.co.uk', 'bbc.co.uk', 'bbc.com', 'transfermarkt.com', 'transfermarkt.co.uk',
    'yahoo.com', 'dave.sport', 'fbref.com', 'sofascore.com', 'theguardian.com', 'flashscore.co.uk', 'flashscore.com',
    'reuters.com', 'apnews.com', 'aljazeera.com', 'theathletic.com', 'talksport.com', 'manchestereveningnews.co.uk',
    'chroniclelive.co.uk', 'nytimes.com', 'nottinghamforest.co.uk', 'nottinghampost.com', 'ccfc.co.uk',
    'avfc.co.uk', 'safc.com', 'afcb.co.uk', 'evertonfc.com', 'fulhamfc.com', 'wearehullcity.co.uk',
    'itfc.co.uk',
)
BLOCKED_NAMES = ('transfermarkt',)
SOURCES = ROOT / 'docs' / 'rules' / 'sources.md'
REFUSED_SECTION = '## Excluded sources'


def site(url):
    host = (urlsplit(url).hostname or '').lower()
    return host[4:] if host.startswith('www.') else host


def is_listed_as_blocked(url):
    host = site(url)
    return any(host == blocked or host.endswith(f'.{blocked}') for blocked in BLOCKED_SITES) \
        or any(name in host.split('.') for name in BLOCKED_NAMES)


def listed_sites(*, morale=False):
    """Use the news table and the supplemental morale outlets for new morale evidence."""
    allowed = SOURCES.read_text(encoding='utf-8').split(REFUSED_SECTION)[0]
    if morale:
        news = allowed.partition('## News sources')[2].partition('## Possible later additions')[0]
        allowed = '\n'.join(line for line in news.splitlines()
                            if line.startswith(('|', 'For [morale](morale.md)')))
    return {site(url) for url in re.findall(r'\]\((https://[^)]+)\)', allowed)}


def link_errors(title, url, *, morale=False, known=()):
    """Check a link an agent cites. The list of outlets has one owner, docs/rules/sources.md.

    Known links are already stored for the club. They stay valid when their site starts to refuse robots.
    """
    if not isinstance(url, str) or not url.startswith('https://'):
        return [f'{title}: requires a link https']
    if is_listed_as_blocked(url):
        return [] if url in known else [f'{title}: site blocks crawlers from Anthropic']
    host = site(url)
    if morale and (host == 'fantasy.premierleague.com' or host.endswith('.fantasy.premierleague.com')):
        return [f'{title}: Fantasy is a statistics source, use a news outlet']
    if not any(host == known or host.endswith(f'.{known}') for known in listed_sites(morale=morale)):
        return [f'{title}: publisher {host} not in docs/rules/sources.md, verify it and add it there']
    return []


def morale_link_errors(title, url, *, known=()):
    """Check an article against the news sources approved for morale."""
    return link_errors(title, url, morale=True, known=known)


def rule_groups(rules):
    """Return {robot name in lower case: [(is allowed, path pattern)]}."""
    groups, names, is_naming = {}, [], False
    for line in rules.splitlines():
        key, _, value = line.split('#')[0].partition(':')
        key, value = key.strip().lower(), value.strip()
        if key == 'user-agent':
            names = names + [value.lower()] if is_naming else [value.lower()]
            is_naming = True
            groups.setdefault(value.lower(), [])
        elif key in ('allow', 'disallow'):
            is_naming = False
            if value:
                for name in names:
                    groups[name].append((key == 'allow', value))
    return groups


def matches(pattern, path):
    expression = re.escape(pattern).replace(r'\*', '.*')
    return re.match(expression[:-2] + '$' if expression.endswith(r'\$') else expression, path) is not None


def may_read(rules, path):
    """Follow the longest matching rule, as crawlers do. Nothing matches — the page is open."""
    fitting = [(len(pattern), is_allowed) for is_allowed, pattern in rules if matches(pattern, path)]
    return max(fitting)[1] if fitting else True


def allows(rules, url):
    """Return False when any Anthropic robot is refused. The rules are the text of robots.txt."""
    groups, parts = rule_groups(rules), urlsplit(url)
    path = (parts.path or '/') + (f'?{parts.query}' if parts.query else '')
    return all(may_read(groups.get(robot.lower(), groups.get('*', [])), path) for robot in ROBOTS)


def rules_text(response):
    """Return robots.txt as text. Unread compressed rules would look like no rules at all."""
    encoding, body = (response.headers.get('Content-Encoding') or 'identity').lower(), response.read()
    if encoding == 'gzip':
        body = gzip.decompress(body)
    elif encoding != 'identity':
        raise OSError(f'unknown compression {encoding}')
    return body.decode('utf-8', 'replace')


def verdict(url):
    if is_listed_as_blocked(url):
        return 'blocked, listed in sources'
    parts = urlsplit(url)
    request = urllib.request.Request(f'{parts.scheme}://{parts.netloc}/robots.txt', headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            rules = rules_text(response)
    except urllib.error.HTTPError as error:
        return 'allowed, no rules' if error.code == 404 else f'do not use, robots.txt returns HTTP {error.code}'
    except (urllib.error.URLError, OSError) as error:
        return f'do not use, robots.txt unavailable: {error}'
    return 'allowed' if allows(rules, url) else 'blocked for crawlers from Anthropic'


if __name__ == '__main__':
    for address in sys.argv[1:]:
        print(f'{address} — {verdict(address)}')
