---
title: 'Five years of European competitions in documentation and analysis'
type: feature
ticket: ''
created: '2026-12-26'
status: built
baseline_revision: 'NO_VCS'
route: 'oneshot'
route_source: 'auto'
risk: 'low'
review: ''
review_source: ''
lenses_ran: []
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the documentation and the forecast rest almost entirely on the Premier League, while European campaigns show up as a single line without the stages.

**Approach:** a separate European competitions file in each team's folder covering five seasons and the current one, with the stage reached, and a section in the forecast. Whether Europe changes the forecast numbers is for the data to decide.

</frozen-after-approval>

## Implementation Notes

- A short change in one direction, so the plan is brief.
- Tested on all Premier League clubs since 2022/23: European results, a match four days before the game and a short rest do not predict Premier League goals beyond team strength. So Europe goes into the analysis, not the calculation.

## Verification

**Commands:**
- `python3 -B -m unittest services.test_match_data services.test_model services.test_forecast` -- expected: OK
- `python3 -m services.model.checks` -- expected: a line about European competitions
- `python3 -B -m services.checks.links` -- expected: links are working
