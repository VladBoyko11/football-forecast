"""Read descriptions and comparisons of formations and styles from the local database.

python3 -m services.tactics                                   what there is
python3 -m services.tactics low-block 4-2-3-1                 descriptions
python3 -m services.tactics formations styles#style-matchups  comparisons calculated from the matches
python3 -m services.tactics --save draft.json                 a new or corrected description
"""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from statistics import mean, pstdev
import json
import sys

from services.database import connect
from services.database.texts import export, save_tactic
from services.match_data import store
from services.match_data.clubs import club_name
from services.match_data.markdown import MISSING, number, table
from services.match_data.matches import CURRENT_SEASON, league_history, season_name
from services.match_data.source import SourceError
from services.model.formations import FORMATION_SEASONS, formation_matches, pair_effects
from services.model.styles import LEADERS, METRICS, STYLE_SEASONS, TRAITS, league_styles, trait_clashes
from services.teams.sections import section_of
from services.teams.tactics import scheme_link

LEAST_FORMATION = 20
LEAST_PAIR = 15
LEAST_CLASH = 10
SURE = 2


def signed(value):
    return f'{round(value, 2) + 0.0:+.2f}'


def with_error(values):
    return f'{signed(mean(values))} ± {number(pstdev(values) / len(values) ** 0.5)}'


def sureness(values):
    """Say whether a difference is larger than twice its error."""
    error = pstdev(values) / len(values) ** 0.5
    return 'yes' if abs(mean(values)) > SURE * error else 'no, may be random'


def uneven(rows):
    """Keep only matches against another formation: equal ones cancel each other out."""
    return [row.surplus for row in rows if row.own != row.rival]


def trait_link(trait):
    return f'[{trait.title}](tactics:{trait.slug})'


def head(title):
    return f'''# {title}

How this affects the forecast — in [rules](docs/rules/forecast.md#formations).
'''


def formations_page(history):
    rows = formation_matches(history)
    groups = defaultdict(list)
    for row in rows:
        groups[row.own].append(row)
    known = {name: found for name, found in groups.items() if len(found) >= LEAST_FORMATION}
    ordered = sorted(known.items(), key=lambda item: -mean(uneven(item[1])))
    strength = table(
        ['Formation', 'Appearances', 'Points per match', 'Goals per game', 'Above expectation', 'Reliable difference'],
        [(scheme_link(name), len(found), number(mean(row.points for row in found)),
          f'{number(mean(row.scored for row in found), 1)} : {number(mean(row.conceded for row in found), 1)}',
          with_error(uneven(found)), sureness(uneven(found))) for name, found in ordered])
    pairs = [(pair, effect) for pair, effect in pair_effects(rows).items()
             if effect.matches >= LEAST_PAIR and mean(effect.surplus) > 0]
    pairs.sort(key=lambda item: -item[1].shrunk)
    clashes = table(
        ['Stronger', 'Against', 'Matches', 'Above expectation', 'Forecast adjustment, goals', 'Reliable difference'],
        [(scheme_link(own), scheme_link(rival), effect.matches, with_error(effect.surplus), signed(effect.shrunk),
          sureness(effect.surplus)) for (own, rival), effect in pairs])
    seasons = ', '.join(season_name(season) for season in FORMATION_SEASONS)
    return f'''{head('Comparing formations')}
Premier League, seasons {seasons}, {len(rows) // 2} matches. “Above expectation” — goal difference per match above the prediction based on team strength. This controls for the strength of teams using each formation. Points per match lack this adjustment. “Appearances” — the number of times teams used a formation, so games between equal formations count twice. In “Above expectation” these games are excluded.

## Formation overview

{strength}

## Formation matchups

Pairings seen at least {LEAST_PAIR} times. “Forecast adjustment” — how much goal difference the model adds: few games — closer to zero.

{clashes}

A difference is flagged as reliable when it exceeds two standard errors. With many pairings, one or two such differences may occur by chance. Coaches adapt formations to opponents and personnel, so this is an association with no proven causal effect.
'''


def styles_page(history):
    styles = league_styles(history)
    teams = [style for found in styles.values() for style in found.values()]
    strength = []
    for trait in TRAITS:
        leaders = [style for style in teams if style.has(trait)]
        surplus = [value for style in leaders for value in style.surplus]
        strength.append((trait_link(trait), number(sum(style.points for style in leaders) / sum(style.matches for style in leaders)),
                         with_error(surplus), sureness(surplus)))
    clashes, rows = trait_clashes(history, styles), []
    for own in TRAITS:
        cells = [[] if own == rival else clashes[own.slug, rival.slug] for rival in TRAITS]
        rows.append((trait_link(own), *(with_error(values) if len(values) >= LEAST_CLASH else MISSING for values in cells)))
    current = sorted(styles[CURRENT_SEASON].values(), key=lambda style: -style.points)
    league = table(['Team', *(metric.title for metric in METRICS.values())],
                   [(club_name(style.team_id, style.team_id),
                     *(f'{number(style.values[key], metric.digits)} ({style.ranks[key]})' for key, metric in METRICS.items()))
                    for style in current])
    seasons = ', '.join(season_name(season) for season in STYLE_SEASONS)
    return f'''{head('Comparing styles')}
Premier League, seasons {seasons}. A team qualifies for a style if it ranks in the top {LEADERS} of 20 for that measure. “Above expectation” — goal difference per match beyond team strength.

## Style overview

{table(['Style', 'Points per match', 'Above expectation', 'Reliable difference'], strength)}

## Style matchups

Rows play against columns. Positive values — the row team performs better than predicted. Differences below two standard errors may be random, so styles inform the analysis without affecting the calculation.

{table(['Style', *(trait.title for trait in TRAITS)], rows)}

## Premier League teams, {season_name(CURRENT_SEASON)}

Per-match averages, rank in parentheses. Teams sorted by points.

{league}
'''


COMPARISONS = {'formations': formations_page, 'styles': styles_page}
LINK = 'tactics:'


def description(slug):
    """Return the stored description of a formation or a style."""
    found = store.rows('SELECT * FROM tactics WHERE slug=?', (slug,))
    if not found:
        raise SystemExit(f'No tactic {slug}. {index()}')
    row = found[0]
    return f'''# {row['title']}

{row['summary']}

Recognised by: {row['recognised_by']}.

## Strengths

{row['strengths']}

## Weaknesses

{row['weaknesses']}

## Against whom

{row['matchups']}

## In the forecast

{row['advice']}'''


def index():
    names = {kind: ', '.join(row['slug'] for row in store.rows('SELECT slug FROM tactics WHERE kind=? ORDER BY slug', (kind,)))
             for kind in ('formation', 'style')}
    return f"Formations: {names['formation']}. Styles: {names['style']}. Comparisons: {', '.join(COMPARISONS)}."


def read(target):
    """Return a description or a comparison, or one section of it."""
    name, _, wanted = target[len(LINK):].partition('#') if target.startswith(LINK) else target.partition('#')
    text = COMPARISONS[name](league_history()) if name in COMPARISONS else description(name)
    return section_of(text, wanted) if wanted else text


def save(path):
    """Store a description and update the tracked copy."""
    with closing(connect()) as db:
        with db:
            save_tactic(db, json.loads(Path(path).read_text(encoding='utf-8')))
        export(db)
    store.forget()
    print('Saved')


def main(arguments):
    if arguments[:1] == ['--save'] and len(arguments) == 2:
        return save(arguments[1])
    if any(argument.startswith('--') for argument in arguments):
        raise SystemExit(__doc__)
    print('\n\n'.join(read(target).strip() for target in arguments) or index())


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except SourceError as error:
        raise SystemExit(f'Source unavailable: {error}')
    except ValueError as error:
        raise SystemExit(str(error))
