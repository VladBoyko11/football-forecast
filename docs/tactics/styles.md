# Comparing styles

Generated 28.12.2026 00:32 Kyiv time using `python3 -m services.tactics_docs`. Do not edit manually. Descriptions and navigation — in [tactics](README.md), forecast use — in [rules](../rules/forecast.md#formations).

Premier League, seasons 2025/26, 2026/27. A team qualifies for a style if it ranks in the top 6 of 20 for that measure. “Above expectation” — goal difference per match beyond team strength.

## Style overview

| Style | Points per match | Above expectation | Reliable difference |
| --- | --- | --- | --- |
| [Possession](styles/possession.md) | 1.71 | +0.05 ± 0.09 | no, may be random |
| [High press](styles/high-press.md) | 1.68 | +0.15 ± 0.09 | no, may be random |
| [Direct play](styles/direct-play.md) | 1.05 | -0.14 ± 0.09 | no, may be random |
| [Low block](styles/low-block.md) | 1.07 | -0.01 ± 0.09 | no, may be random |
| [Counterattack](styles/counter-attack.md) | 1.48 | -0.01 ± 0.09 | no, may be random |
| [Set pieces](styles/set-pieces.md) | 1.34 | +0.02 ± 0.08 | no, may be random |

## Style matchups

Rows play against columns. Positive values — the row team performs better than predicted. Differences below two standard errors may be random, so styles inform the analysis without affecting the calculation.

| Style | Possession | High press | Direct play | Low block | Counterattack | Set pieces |
| --- | --- | --- | --- | --- | --- | --- |
| [Possession](styles/possession.md) | — | -0.08 ± 0.17 | +0.22 ± 0.15 | +0.15 ± 0.16 | +0.00 ± 0.17 | +0.16 ± 0.13 |
| [High press](styles/high-press.md) | +0.08 ± 0.17 | — | +0.23 ± 0.15 | +0.18 ± 0.15 | +0.12 ± 0.17 | +0.05 ± 0.14 |
| [Direct play](styles/direct-play.md) | -0.22 ± 0.15 | -0.23 ± 0.15 | — | -0.10 ± 0.19 | -0.04 ± 0.16 | -0.05 ± 0.15 |
| [Low block](styles/low-block.md) | -0.15 ± 0.16 | -0.18 ± 0.15 | +0.10 ± 0.19 | — | +0.08 ± 0.18 | +0.14 ± 0.15 |
| [Counterattack](styles/counter-attack.md) | +0.00 ± 0.17 | -0.12 ± 0.17 | +0.04 ± 0.16 | -0.08 ± 0.18 | — | +0.22 ± 0.14 |
| [Set pieces](styles/set-pieces.md) | -0.16 ± 0.13 | -0.05 ± 0.14 | +0.05 ± 0.15 | -0.14 ± 0.15 | -0.22 ± 0.14 | — |

## Premier League teams, 2026/27

Per-match averages, rank in parentheses. Teams sorted by points.

| Team | Possession, % | Final-third recoveries | Long passes, % of total | Defensive-third recoveries, % of total | Set-piece shots, % of total | Fast breaks | Open-play crosses | Shots | xG | xG against |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Arsenal | 58.7 (4) | 3.8 (7) | 9.0 (18) | 45.6 (13) | 23.6 (6) | 1.06 (14) | 11.7 (17) | 13.2 (12) | 1.75 (6) | 1.07 (1) |
| Manchester City | 61.7 (1) | 3.9 (6) | 8.1 (19) | 41.6 (17) | 26.1 (2) | 1.76 (3) | 12.3 (16) | 15.3 (6) | 1.99 (2) | 1.24 (4) |
| Brighton | 59.4 (3) | 6.5 (1) | 11.9 (12) | 36.2 (20) | 21.0 (13) | 1.71 (4) | 17.9 (1) | 18.0 (2) | 2.05 (1) | 1.28 (5) |
| Liverpool | 55.2 (5) | 4.8 (3) | 10.9 (14) | 41.2 (19) | 20.3 (17) | 1.82 (2) | 16.1 (4) | 17.9 (3) | 1.89 (3) | 1.30 (6) |
| Aston Villa | 50.3 (10) | 2.5 (19) | 11.2 (13) | 51.0 (3) | 24.0 (5) | 1.35 (10) | 8.6 (20) | 14.1 (9) | 1.59 (9) | 1.49 (9) |
| Leeds United | 48.2 (12) | 4.0 (5) | 13.0 (10) | 43.2 (15) | 22.5 (9) | 0.94 (16) | 15.8 (5) | 12.8 (13) | 1.54 (10) | 1.15 (3) |
| Brentford | 47.5 (13) | 4.2 (4) | 14.1 (7) | 51.0 (4) | 21.3 (12) | 1.12 (13) | 15.8 (6) | 13.6 (10) | 1.61 (8) | 1.62 (15) |
| Chelsea | 54.1 (7) | 3.7 (9) | 10.3 (15) | 46.6 (12) | 22.8 (8) | 1.53 (6) | 13.4 (11) | 14.4 (8) | 1.49 (11) | 1.58 (10) |
| Hull City | 31.5 (20) | 3.3 (14) | 24.8 (1) | 50.0 (6) | 22.1 (10) | 1.41 (8) | 12.7 (13) | 10.4 (19) | 1.10 (20) | 1.60 (13) |
| Newcastle United | 49.4 (11) | 3.5 (13) | 14.5 (5) | 43.1 (16) | 22.0 (11) | 1.47 (7) | 14.2 (7) | 12.6 (14) | 1.25 (17) | 1.58 (11) |
| Tottenham Hotspur | 61.5 (2) | 3.7 (8) | 7.2 (20) | 41.3 (18) | 24.6 (4) | 0.53 (20) | 16.6 (2) | 15.3 (5) | 1.34 (13) | 1.12 (2) |
| Bournemouth | 50.8 (9) | 4.8 (2) | 13.9 (8) | 44.8 (14) | 18.8 (18) | 1.41 (9) | 13.8 (9) | 15.3 (7) | 1.77 (5) | 1.36 (8) |
| Everton | 46.9 (14) | 3.6 (10) | 12.5 (11) | 48.9 (7) | 28.8 (1) | 0.59 (19) | 16.4 (3) | 13.6 (11) | 1.31 (14) | 1.61 (14) |
| Nottingham Forest | 46.0 (15) | 2.8 (18) | 16.4 (4) | 47.6 (9) | 20.5 (15) | 1.88 (1) | 13.2 (12) | 15.4 (4) | 1.62 (7) | 1.31 (7) |
| Sunderland | 42.6 (18) | 2.8 (17) | 18.0 (3) | 52.0 (1) | 26.0 (3) | 0.76 (18) | 13.4 (10) | 11.2 (17) | 1.34 (12) | 1.60 (12) |
| Coventry City | 39.9 (19) | 2.9 (16) | 18.6 (2) | 46.8 (11) | 21.0 (14) | 1.12 (12) | 12.3 (15) | 11.4 (16) | 1.11 (19) | 1.77 (17) |
| Manchester United | 54.9 (6) | 3.5 (12) | 9.4 (17) | 47.7 (8) | 23.3 (7) | 1.59 (5) | 13.9 (8) | 19.0 (1) | 1.79 (4) | 1.87 (18) |
| Crystal Palace | 43.1 (17) | 3.3 (15) | 14.4 (6) | 51.9 (2) | 18.7 (19) | 1.24 (11) | 9.8 (19) | 9.9 (20) | 1.27 (16) | 2.03 (20) |
| Ipswich Town | 44.7 (16) | 3.6 (11) | 13.6 (9) | 47.6 (10) | 18.1 (20) | 0.94 (15) | 10.7 (18) | 10.8 (18) | 1.15 (18) | 1.94 (19) |
| Fulham | 53.6 (8) | 2.5 (20) | 9.9 (16) | 50.8 (5) | 20.4 (16) | 0.94 (17) | 12.5 (14) | 12.2 (15) | 1.29 (15) | 1.74 (16) |
