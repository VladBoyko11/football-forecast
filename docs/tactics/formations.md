# Comparing formations

Generated 28.12.2026 00:32 Kyiv time using `python3 -m services.tactics_docs`. Do not edit manually. Descriptions and navigation — in [tactics](README.md), forecast use — in [rules](../rules/forecast.md#formations).

Premier League, seasons 2024/25, 2025/26, 2026/27, 930 matches. “Above expectation” — goal difference per match above the prediction based on team strength. This controls for the strength of teams using each formation. Points per match lack this adjustment. “Appearances” — the number of times teams used a formation, so games between equal formations count twice. In “Above expectation” these games are excluded.

## Formation overview

| Formation | Appearances | Points per match | Goals per game | Above expectation | Reliable difference |
| --- | --- | --- | --- | --- | --- |
| [4-4-2](schemes/4-4-2.md) | 39 | 1.41 | 1.5 : 1.3 | +0.35 ± 0.27 | no, may be random |
| [3-5-2](schemes/3-5-2.md) | 35 | 0.97 | 1.2 : 1.4 | +0.32 ± 0.29 | no, may be random |
| [4-2-3-1](schemes/4-2-3-1.md) | 1056 | 1.49 | 1.5 : 1.3 | +0.18 ± 0.07 | yes |
| [5-4-1](schemes/5-4-1.md) | 46 | 0.85 | 1.0 : 1.8 | +0.11 ± 0.23 | no, may be random |
| [4-3-3](schemes/4-3-3.md) | 227 | 1.48 | 1.6 : 1.3 | -0.07 ± 0.11 | no, may be random |
| [3-4-2-1](schemes/3-4-2-1.md) | 273 | 1.11 | 1.2 : 1.6 | -0.13 ± 0.11 | no, may be random |
| [5-3-2](schemes/5-3-2.md) | 20 | 0.65 | 0.7 : 1.8 | -0.40 ± 0.36 | no, may be random |
| [4-1-4-1](schemes/4-1-4-1.md) | 54 | 1.30 | 1.3 : 1.5 | -0.47 ± 0.22 | yes |
| [3-4-3](schemes/3-4-3.md) | 27 | 0.52 | 0.7 : 2.0 | -1.00 ± 0.29 | yes |

## Formation matchups

Pairings seen at least 15 times. “Forecast adjustment” — how much goal difference the model adds: few games — closer to zero.

| Stronger | Against | Matches | Above expectation | Forecast adjustment, goals | Reliable difference |
| --- | --- | --- | --- | --- | --- |
| [4-2-3-1](schemes/4-2-3-1.md) | [4-3-3](schemes/4-3-3.md) | 132 | +0.35 ± 0.14 | +0.18 | yes |
| [4-2-3-1](schemes/4-2-3-1.md) | [4-1-4-1](schemes/4-1-4-1.md) | 31 | +0.37 ± 0.23 | +0.08 | no, may be random |
| [4-4-2](schemes/4-4-2.md) | [4-2-3-1](schemes/4-2-3-1.md) | 23 | +0.41 ± 0.38 | +0.07 | no, may be random |
| [4-3-3](schemes/4-3-3.md) | [3-4-2-1](schemes/3-4-2-1.md) | 32 | +0.27 ± 0.28 | +0.06 | no, may be random |
| [5-4-1](schemes/5-4-1.md) | [4-2-3-1](schemes/4-2-3-1.md) | 29 | +0.27 ± 0.31 | +0.05 | no, may be random |
| [4-2-3-1](schemes/4-2-3-1.md) | [3-4-2-1](schemes/3-4-2-1.md) | 167 | +0.07 ± 0.12 | +0.04 | no, may be random |
| [3-5-2](schemes/3-5-2.md) | [4-2-3-1](schemes/4-2-3-1.md) | 21 | +0.10 ± 0.32 | +0.02 | no, may be random |

A difference is flagged as reliable when it exceeds two standard errors. With many pairings, one or two such differences may occur by chance. Coaches adapt formations to opponents and personnel, so this is an association with no proven causal effect.
