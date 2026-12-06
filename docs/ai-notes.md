# AI assistance and model notes

Development assistance was material. ChatGPT helped turn the course baseline
into the prototype slice, draft code and tests, generate synthetic examples,
and draft the validation narrative and report. The runnable test and demo
outputs in `evidence/` are actual executions. No interview, deployment
result, or student evaluation is inferred from them.

## Decisions

- A generic LLM/chat workflow was considered and left out. This slice needs a
  consistent, reviewable category and should run without credentials or external
  case data. A small TF-IDF similarity classifier provides actual local model
  behavior without autonomous actions. Rules alone would be simpler to audit but
  would require maintaining phrase lists. The current examples are also small
  and imperfect, so classification is advisory.
- Candidate similarity is **not** a calibrated probability. The strongest
  example must score at least 0.40, lead by at least 0.12, and share at least
  two non-stopword terms. Otherwise the output is uncertain.
- The closure design was refined to require a reviewed received category and a
  same-matter evidence selection. A free-text note by itself is not enough.
- Staff must read the actual source. The classifier cannot reliably reason over
  multiple sources, unfamiliar language, or mixed intent. It never calculates
  legal dates or gives advice. The user may correct or reject any suggestion.

Training is 18 synthetic English notes, six per class. The challenge set has
nine distinct synthetic notes and includes unsupported and mixed cases. They
were designed for a smoke evaluation, not randomly sampled or independently
annotated. The tests are not an estimate of live performance or bias. Future
evaluation needs authorized, redacted examples representing real formats,
language variation, conflicting versions and mixed-intent messages.

Three additional stress probes in `data/stress.json` exposed two directionally
important errors. The model suggested **received** for a mixed note whose
first phrase mentioned the full chart but whose final phrase said a medication
log was absent. It suggested **missing** for an unrelated inventory note
because of vocabulary overlap. These misses were documented rather than tuning
thresholds on the evaluation probes. Both suggestions remain unreviewed and
cannot assign or close work. A broader test corpus is a higher priority than
improving the smoke-test score.
