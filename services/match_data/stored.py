"""Facts of finished matches and completed seasons kept in docs/seasons/<season>.json. facts.py writes them.

Readers ask here first, then in .cache. A missing file or part is normal: it means the fact was not stored yet.
"""
import json

from services.match_data.memory import remembered
from services.match_data.source import ROOT

FOLDER = ROOT / 'docs' / 'seasons'
STATS = (
    'expectedGoals', 'expectedGoalsOnTarget', 'expectedGoalsOnTargetConceded', 'totalScoringAtt', 'ontargetScoringAtt', 'attemptsIbox',
    'bigChanceCreated', 'bigChanceScored', 'bigChanceMissed', 'touchesInOppBox', 'penAreaEntries', 'finalThirdEntries', 'saves',
    'possessionPercentage', 'possWonDef3rd', 'possWonMid3rd', 'possWonAtt3rd', 'totalPass', 'totalLongBalls', 'totalCrossNocorner',
    'totalFastbreak', 'attSetpiece', 'attCorner', 'attPenGoal', 'attFreekickGoal', 'penaltyWon', 'wonCorners', 'cornerTaken',
    'totalYelCard', 'totalRedCard')


def season_file(season):
    return FOLDER / f'{season}.json'


@remembered
def season_facts(season):
    """Return everything stored about a season, empty when nothing is or when it was stored with fewer statistics than readers need."""
    file = season_file(season)
    found = json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}
    return found if set(STATS) <= set(found.get('statistics', ())) else {}


@remembered
def stored_matches():
    """Return {match id: facts} of every stored match."""
    seasons = sorted(int(file.stem) for file in FOLDER.glob('*.json') if file.stem.isdigit())
    return {match['id']: match for season in seasons for match in season_facts(season).get('matches', ())}


def part(match_id, name):
    """Return one part of a stored match, None when it is not stored."""
    return stored_matches().get(match_id, {}).get(name)
