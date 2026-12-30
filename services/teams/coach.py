"""The coach: career, formations and results of his own, whatever club he worked at: coach.md."""
from services.match_data.analysis import result_letter
from services.match_data.clubs import CLUBS
from services.match_data.markdown import MISSING, day, number, percent, score, table
from services.match_data.matches import SEASONS, season_name
from services.model.coach import (
    LEAST_SURPLUS, against, formation_groups, load, profile, results, surplus, surplus_text, usual_spread)

NOT_DESCRIBED = 'No profile yet. Career and style provided by [coach analyst](services/forecast/agents/coach-analyst.md).'
NO_COACH = 'The source does not name a current coach.'
NOWHERE = 'no data'


def display_date(iso):
    """Format a source date as day.month.year."""
    return '.'.join(reversed(str(iso).split('-'))) if iso else MISSING


def cells(matches):
    total = results(matches)
    if not total.played:
        return (0, MISSING, MISSING, MISSING)
    return (total.played, f'{total.won}-{total.drawn}-{total.lost}', f'{total.scored}:{total.conceded}', number(total.points_per_match))


def extra(matches):
    """Name how many matches the estimate rests on when it is not the whole row."""
    values = surplus(matches)
    text = surplus_text(values, usual_spread())
    return text if text == MISSING or len(values) == len(matches) else f'{text}, matches {len(values)}'


def at_venue(matches, venue):
    return [one for one in matches if one.match.venue(one.team_id) == venue]


def now_table(found):
    current, career = found.current, found.matches
    groups = (('Current team, all competitions', current), ('Current team, Premier League', [one for one in current if one.match.is_league]),
              ('Current team, at home', at_venue(current, 'home')), ('Current team, away', at_venue(current, 'away')),
              ('Career on record, all competitions', career), ('Career on record, Premier League', [one for one in career if one.match.is_league]))
    return table(['Matches', 'Played', 'W-D-L', 'Goals', 'Points per match', 'Above expectation per Premier League match'],
                 [(title, *cells(matches), extra(matches)) for title, matches in groups])


def period(spell):
    if spell.end is None:
        return f'{display_date(spell.start)} – present'
    note = '' if spell.has_exact_dates else ', first and last Premier League games on record'
    return f'{display_date(spell.start)} – {display_date(spell.end)}{note}'


def covered(spell):
    """Name competitions the data has, so that cup matches are not taken for the whole job."""
    return ', '.join(dict.fromkeys(one.match.competition for one in spell.matches)) or MISSING


def main_formations(groups):
    """Name the most used formation, or all that share the first place."""
    return ', '.join(formation for formation, matches in groups if len(matches) == len(groups[0][1])) or MISSING


def career_table(found):
    rows = []
    for spell in found.spells:
        groups = formation_groups(spell.matches)
        summary = f'[{spell.summary}]({spell.url})' if spell.url else MISSING
        rows.append((spell.club, period(spell), spell.role,
                     *(cells(spell.matches) if spell.matches else (NOWHERE, MISSING, MISSING, MISSING)),
                     covered(spell), main_formations(groups), spell.formation or MISSING, summary))
    return table(['Club', 'Period', 'Role', 'Matches on record', 'W-D-L', 'Goals', 'Points per match', 'Competitions on record', 'Main formation on record',
                  'Reported formation', 'Outcome'], rows)


def share(matches, known):
    return f'{len(matches)} ({percent(len(matches) / known)})' if known else MISSING


def formations_table(found):
    """Set every formation of the career beside its use at the present club."""
    career, current = dict(formation_groups(found.matches)), dict(formation_groups(found.current))
    known, known_now = sum(map(len, career.values())), sum(map(len, current.values()))
    return table(['Formation', 'Current, matches', 'Current W-D-L', 'Career on record, matches', 'Career W-D-L', 'Goals', 'Points per match'],
                 [(formation, share(current.get(formation, []), known_now), cells(current.get(formation, []))[1],
                   share(matches, known), *cells(matches)[1:]) for formation, matches in career.items()])


def clubs_table(found):
    rows = [(spell.club, ', '.join(f'{formation} — {len(matches)}' for formation, matches in formation_groups(spell.matches)) or NOWHERE,
             spell.formation or MISSING) for spell in found.spells]
    return table(['Club', 'Formations and match counts', 'Reported'], rows)


def rival_formations_table(found):
    return table(['Opponent formation', 'Matches', 'W-D-L', 'Goals', 'Points per match', 'Above expectation, Premier League only'],
                 [(formation, *cells(matches), extra(matches))
                  for formation, matches in formation_groups(found.matches, of_rival=True)])


def unnamed_text(found):
    missing = sum(not one.formation for one in found.matches)
    return f' Matches without a formation ({missing}) are excluded from this table.' if missing else ''


def rivals(found):
    """Return [(club, matches of the coach against it, the newest first)] for clubs of the present league."""
    return [(club, against(found.matches, club.id)) for club in CLUBS]


def rivals_table(found):
    rows, clubs = [], {spell.team_id: spell.club for spell in found.spells}
    for club, matches in sorted(rivals(found), key=lambda pair: -len(pair[1])):
        if not matches:
            continue
        last = matches[0]
        rows.append((club.name, *cells(matches), cells(at_venue(matches, 'home'))[1], cells(at_venue(matches, 'away'))[1],
                     extra(matches),
                     f'{day(last.match.kickoff)}, {clubs[last.team_id]} {result_letter(last.match, last.team_id)} {score(last.match)}'))
    return table(['Opponent', 'Matches', 'W-D-L', 'Goals', 'Points per match', 'Home', 'Away', 'Above expectation, Premier League only', 'Last meeting'], rows)


def age_text(found):
    return f' Matches played since then: {found.played_since}. See the tables above for current figures.' if found.played_since else ''


def style_text(found):
    if not found.data:
        return NOT_DESCRIBED
    points = '\n'.join(f'- {item["text"]} [Source]({item["url"]}).' for item in found.data['style'])
    return f'{points}\n\n{found.data["conclusion"]}\n\nReviewed {display_date(found.data["updated"])}.{age_text(found)}'


def page(who, results_now, career, formations, against, style):
    """Keep the same sections for every team, described or not."""
    return f'''These results follow the coach across all spells covered by the source. “Competitions on record” shows coverage at each club. Coverage gaps and interpretation — in [coach rules](docs/rules/coach.md).

## Current coach

{who}

{results_now}

## Career

{career}

## Formations

{formations}

## Against Premier League clubs

{against}

## Style and conclusion

{style}
'''


def render(club):
    found = profile(club, load(club))
    if found is None:
        return page(NO_COACH, NO_COACH, NO_COACH, NO_COACH, NO_COACH, NO_COACH)
    notice = f' The profile belongs to another coach, {found.stranger}, so it is omitted.' if found.stranger else ''
    if not found.data:
        notice += f' Career not documented, only Premier League clubs since {season_name(SEASONS[0])}, listed by the source are shown. Other clubs are excluded.'
    dated = sum(one.is_dated for one in found.matches)
    dates = f' Matches attributed by employment dates because the coach was unnamed — {dated}.' if dated else ''
    unmet = ', '.join(rival.name for rival, matches in rivals(found) if not matches and rival.id != club.id)
    return page(
        f'**{found.coach.name}**, at the club since {display_date(found.coach.joined)}, born {display_date(found.coach.born)}.{notice}',
        f'{now_table(found)}\n\n“Above expectation” measures goal difference per Premier League game beyond team strength since {season_name(SEASONS[0])}, without the first rounds. If the sample differs from the row total, its size appears alongside the value. Differences below two standard errors may be random. Fewer than {LEAST_SURPLUS} matches yield no estimate.{dates}',
        career_table(found),
        f'Current team compared with the full career on record.{unnamed_text(found)}\n\n{formations_table(found)}\n\n### By club\n\n{clubs_table(found)}\n\n'
        f'### Against opposing formations\n\nFull career on record.\n\n{rival_formations_table(found)}',
        f'All competitions and all clubs managed by this coach. W-D-L and goals — from the perspective of the team, last meeting score — home : away.\n\n{rivals_table(found)}\n\nOn record, has not faced: {unmet or "none"}.',
        style_text(found))
