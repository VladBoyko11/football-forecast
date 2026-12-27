"""Turn a saved BetKing price list into quotes. The page is read in a browser, this module never goes online."""
from datetime import datetime
from urllib.parse import urlsplit
import re

HOSTS = ('betkings.com.ua', 'www.betkings.com.ua', 'betking.com.ua', 'www.betking.com.ua')
RESULT, DRAW = 'Перемога', 'Нічия'
MATCH_TOTALS = {'Тотал': 'total_goals', 'Тотал кутових': 'total_corners', 'Тотал карток': 'total_cards',
                'Тотал ударів': 'total_shots', 'Тотал ударів в площину': 'total_shots_on_target'}
TEAM_TOTALS = {'Тотал голів': 'goals', 'Тотал кутових': 'corners', 'Тотал карток': 'cards'}
THREE_WAY = {RESULT: '1x2', 'Кутові 1x2': 'corners_1x2', 'Картки 1x2': 'cards_1x2'}
YES_NO = {'Обидві команди заб\'ють': 'btts', 'Пенальті у матчі': 'penalty'}
SIDES = {'Більше': 'over', 'Менше': 'under'}
ANSWERS = {'Так': 'yes', 'Ні': 'no'}
JOIN = ' або '


class LineError(ValueError):
    """The saved price list cannot be used."""


def plain(text):
    return re.sub(r'[ʼ’`]', "'", text).replace('1х2', '1x2').strip()


def market_of(title, home, away):
    """Return (market name, kind of selections) or None for a market the project does not price."""
    if title in MATCH_TOTALS:
        return MATCH_TOTALS[title], 'total'
    if title in THREE_WAY:
        return THREE_WAY[title], 'three-way'
    if title in YES_NO:
        return YES_NO[title], 'yes-no'
    if title == 'Подвійний шанс':
        return 'double_chance', 'pair'
    for side, team in (('home', home), ('away', away)):
        if title.startswith(team):
            kind = TEAM_TOTALS.get(title[len(team):].strip(' -'))
            return (f'{side}_{kind}', 'total') if kind else None
    return None


def selection_of(label, kind, home, away):
    """Return (selection, line), or None when the label is not understood."""
    names = {home: 'home', DRAW: 'draw', DRAW.lower(): 'draw', away: 'away'}
    if kind == 'total':
        found = re.fullmatch(r'(\w+) (\d+\.5)', label)
        return (SIDES[found[1]], float(found[2])) if found and found[1] in SIDES else None
    if kind == 'three-way':
        return (names[label], None) if label in names else None
    if kind == 'yes-no':
        return (ANSWERS[label], None) if label in ANSWERS else None
    parts = {names.get(part) for part in label.split(JOIN)}
    ordered = [name for name in ('home', 'draw', 'away') if name in parts]
    return ('_'.join(ordered), None) if len(ordered) == 2 and None not in parts else None


def parse(saved):
    """Return {source, captured_at, home, away, kickoff_clock, quotes, skipped} from the reader's JSON."""
    try:
        link, moment = urlsplit(saved['url']), datetime.fromisoformat(saved['captured_at'].replace('Z', '+00:00'))
        markets = {plain(title): rows for title, rows in saved['markets'].items()}
        home, draw, away = (plain(label) for label, _ in markets[RESULT])
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise LineError('The price list has no address, time or match result market') from error
    if link.scheme != 'https' or link.netloc.lower() not in HOSTS:
        raise LineError('The price list is not from BetKing')
    if moment.tzinfo is None or draw != DRAW:
        raise LineError('The price list has no time zone or a wrong result market')
    quotes, skipped = [], []
    for title, rows in markets.items():
        market = market_of(title, home, away)
        for label, odds in rows:
            selection = market and selection_of(plain(label), market[1], home, away)
            if selection and type(odds) in (int, float) and 1 < odds < 1000:
                quotes.append({'market': market[0], 'selection': selection[0], 'line': selection[1], 'odds': odds})
            else:
                skipped.append(f'{title}: {label}')
    return {'source': saved['url'], 'captured_at': moment.isoformat(), 'home': home, 'away': away,
            'kickoff_clock': saved.get('kickoff_clock'), 'quotes': quotes, 'skipped': skipped}
