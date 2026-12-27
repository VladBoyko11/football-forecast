# Language

Everything stored in the project is written in English: documentation, team texts, news, match characters, forecasts, plans, agent roles, database text, code and tests. One language keeps search, links and checks reliable.

- Reply to the user in the user's language. Only the stored text is in English.
- Translate the meaning of a foreign source, do not copy the original wording. Keep the link.
- Player, coach and club names use the usual English spelling, as in the command output.
- Numbers use a decimal point, dates in text are `27 December 2026` or `27.12.2026`, dates in JSON are `YYYY-MM-DD`.
- The only exceptions are labels that code must match on a foreign page: `services/match_data/betking.py`, `services/forecast/read_line.js` and their test.

The database rejects Cyrillic text on import and on saving. Before finishing work run `python3 -B -m services.checks.language`: it lists every stored file with Cyrillic letters.
