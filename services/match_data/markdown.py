"""Small Markdown and number helpers for generated English text."""
from datetime import datetime
from zoneinfo import ZoneInfo

KYIV = ZoneInfo('Europe/Kiev')
MISSING = '—'


def table(headers, rows):
    lines = [headers, ['---'] * len(headers)] + [list(row) for row in rows]
    return '\n'.join(f"| {' | '.join(str(cell) for cell in line)} |" for line in lines)


def number(value, digits=2):
    """Format a number with a decimal point, a dash when the source has no value."""
    return MISSING if value is None else f'{value:.{digits}f}'


def mean(values):
    return sum(values) / len(values) if values else None


def percent(value):
    return f'{value * 100:.0f}%'


def day(moment):
    return moment.astimezone(KYIV).strftime('%d.%m.%Y')


def day_and_time(moment):
    return moment.astimezone(KYIV).strftime('%d.%m.%Y %H:%M')


def now():
    return datetime.now(KYIV)


def score(match):
    text = f'{match.home_goals}:{match.away_goals}'
    return f'{text} (pens. {match.penalties})' if match.penalties else text
