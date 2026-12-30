"""Frozen forecast runs: forecasts/runs/<number>.json. A run is written once and never changed."""
import json

from services.context.files import create, encode
from services.match_data.source import ROOT

RUNS = ROOT / 'forecasts' / 'runs'


def run_file(run_id):
    return RUNS / f'{run_id}.json'


def run_ids():
    return sorted(int(file.stem) for file in RUNS.glob('*.json') if file.stem.isdigit())


def save_run(match_id, observed_at, kickoff, evidence, report):
    """Store a run under the next free number and return it. A number taken meanwhile by another run is skipped."""
    run_id = max(run_ids(), default=0) + 1
    while True:
        run = dict(id=run_id, match_id=match_id, observed_at=observed_at, kickoff=kickoff, evidence=evidence, report=report)
        try:
            create(run_file(run_id), encode(run))
            return run_id
        except FileExistsError:
            run_id += 1


def load_run(run_id):
    file = run_file(run_id)
    if not file.is_file():
        raise ValueError(f'No saved forecast run {run_id}')
    return json.loads(file.read_text(encoding='utf-8'))


def last_runs():
    """Return the last saved run of every match, which is the one the user acted on, ordered by kickoff."""
    latest = {run['match_id']: run for run in map(load_run, run_ids())}
    return sorted(latest.values(), key=lambda run: run['kickoff'])
