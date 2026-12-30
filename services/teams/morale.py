"""Morale of the players and the team: morale.md. The news comes from the last review of the morale analyst, a local file outside git."""
from datetime import date

from services.match_data.markdown import number, table
from services.model.morale import (
    LIMIT, PLAYER_WEIGHTS, TEAM_WEIGHTS, USABLE_DAYS, assess, is_stale, label, load, player_marks, to_score)

NOT_ASSESSED = 'Not assessed on this computer. The [morale analyst](services/forecast/agents/morale-analyst.md) does it before a forecast.'
PLAYER_TITLES = {'role': 'Role', 'level': 'Performance', 'news': 'News', 'health': 'Health'}


def mark_text(mark):
    mark = round(mark, 1) + 0.0 if isinstance(mark, float) else mark
    text = number(mark, 1) if isinstance(mark, float) else str(mark)
    return f'+{text}' if mark > 0 else text.replace('-', '−')


def with_source(text, entry):
    return f'{text} [Source]({entry["url"]}).' if entry.get('url') else text


def level_text(signal):
    return '0, no previous comparison' if signal.level_change is None else mark_text(signal.level)


def page(team, players, news, conclusion, notice=''):
    """Keep the same sections for every team, assessed or not."""
    return f'''Rating from 0 to 10, where 5 — neutral. Each criterion ranges from −{LIMIT} to +{LIMIT}. Criteria and weights — in [morale rules](docs/rules/morale.md). This assessment uses public news and performance data. Personal feelings remain unknown.{notice}

## Team assessment

{team}

## Player morale

{players}

## Recent stories

{news}

## Conclusion

{conclusion}
'''


def players_table(signals, data):
    rows = []
    for signal in signals:
        marks = player_marks(signal, data)
        score = to_score(marks, PLAYER_WEIGHTS)
        entry = data['players'].get(signal.name)
        cells = {**{key: mark_text(mark) for key, mark in marks.items()}, 'level': level_text(signal)}
        rows.append((score, (signal.name, f'**{number(score, 1)}**', label(score), *(cells[key] for key in PLAYER_TITLES),
                             with_source(entry['why'], entry) if entry else 'Player news not yet reviewed')))
    rows.sort(key=lambda row: -row[0])
    return table(['Player', 'Rating', 'Status', *PLAYER_TITLES.values(), 'Reason'], [cells for _, cells in rows])


def team_table(marks, reasons):
    titles = {'results': 'Results', 'players': 'Player morale', 'news': 'Recent news', 'dressing_room': 'Coach and dressing room',
              'pressure': 'Pressure and goals'}
    return table(['Criterion', 'Weight', 'Rating', 'Reason'],
                 [(titles[key], f'{weight * 100:.0f}%', mark_text(marks[key]), reasons[key]) for key, weight in TEAM_WEIGHTS.items()])


def news_table(news):
    return table(['№', 'Date', 'News', 'Subject', 'Outlets', 'Impact', 'Significance'],
                 [(index, f'{date.fromisoformat(item["date"]):%d.%m.%Y}', f'[{item["title"]}]({item["url"]}), {item["source"]}',
                   ', '.join(item['about']), item['outlets'], mark_text(item['impact']), item['why'])
                  for index, item in enumerate(news, 1)])


def render(club):
    data = load(club)
    if data is None:
        return page(NOT_ASSESSED, NOT_ASSESSED, NOT_ASSESSED, NOT_ASSESSED)
    score, marks, reasons, signals = assess(club, data)
    updated = f'{date.fromisoformat(data["updated"]):%d.%m.%Y}'
    notice = f' News reviewed {updated}' + (f', **stale**: older than {USABLE_DAYS} days, a forecast does not use it.' if is_stale(data) else '.')
    recent = news_table(sorted(data['news'], key=lambda item: item['date'], reverse=True))
    reasons.update({key: with_source(reasons[key], data['team'][key]) for key in data['team'] if key in reasons})
    team = f'**{number(score, 1)} of 10, status {label(score)}.**\n\n{team_table(marks, reasons)}'
    return page(team, players_table(signals, data), recent, data['conclusion'], notice)
