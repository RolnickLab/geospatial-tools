---
name: gis-tools-appropriate-terminology
description: Check and choose names and terms against the conventions of the domains a project works in (software and Python conventions, ML and deep learning, geospatial and remote sensing, climate and weather, biodiversity and ecology, library APIs such as xarray, PyTorch, rasterio, STAC, CF conventions), verifying against sources instead of guessing, and keep a project glossary in docs/GLOSSARY.md. Use when asked to audit or review naming or terminology in a repo, PR, module, docs or paper draft; for "is this the right word for X?", "what should I call this?" or renaming discussions; and as a quick pass during a project's review or validation steps (a plan task's validate step, a code review, before a commit or PR) on the names the change created. Not on every edit, and not when only reading, explaining or debugging code.
---

# Appropriate Terminology

A name is a claim about what a thing is. In mixed-domain code (ML on satellite imagery, climate
emulators, species models) the same word often means different things to different readers:
"feature", "band", "bias", "ensemble", "resolution", "validation". The goal is names that a
practitioner of the relevant domain reads correctly on first sight, and that stay consistent
across the project.

## Modes

- **Audit:** the user names a scope (repo, PR, branch, module, files, docs). Run the full workflow
  and produce the report below. For a paper draft or docs, terms must also match the code and the
  glossary, and metric names must be exact (`macro F1`, not "accuracy").
- **Quick pass:** during a review or validation step (a plan task's validate step, a code review,
  before a commit or PR). Check every name the change created: functions, classes, variables, modules, config keys, CLI flags, data
  columns, doc headings. Keep it light:
  - Generic names (loop indices, `config`, `logger`): software conventions only, no lookups.
  - Names with a domain meaning: run steps 1 to 4 for them. Read `collisions.md` plus only the
    one domain reference each term belongs to; skip `software.md` and the glossary template
    unless you are creating the glossary.
  - Fix names you created in this session directly; they are not yet anyone's API. Names in
    someone else's change are findings. Report only what was not
    obvious (one line: chosen term, rejected alternative, source) and any **Unclear** term as a
    question. Nothing to report: say nothing.
  - Do not review names you did not create; mention a clearly wrong one nearby in one line.

## Workflow

1. **Load the glossary.** Look for an existing one first: `docs/GLOSSARY.md`, then
   `GLOSSARY.md`, `docs/agents/GLOSSARY.md`, `docs/glossary*`, a "Terminology"/"Glossary"
   section in README or docs. A project glossary wins over general conventions: the project may
   have deliberately chosen a term. Flag a
   glossary entry only when it contradicts a strong domain norm, and say so as a question.
2. **Identify the domains.** From imports, dependencies, data formats, file names and docs, list
   the domains in play and the evidence for each (e.g. "geospatial: rasterio, `.tif`, EPSG codes").
   Read only the matching reference files:
   - `references/software.md`: Python/PEP 8 naming, API and CLI conventions, docs wording. Always
     in audit mode.
   - `references/ml.md`: ML, deep learning, evaluation, PyTorch/Lightning/sklearn/HF vocabulary.
   - `references/geospatial.md`: GIS, remote sensing, CRS, raster/vector, STAC/OGC, rasterio/geopandas.
   - `references/earth-science.md`: climate, weather, hydrology, CF conventions, xarray dims,
     biodiversity, ecology, SDM, bioacoustics, taxonomy.
   - `references/collisions.md`: terms that mean different things across these domains. Read it
     whenever two or more domains are in play.
   For a domain not covered (e.g. medical imaging, finance), apply its well-known standards and
   say that no reference file backed the check.
3. **Check each name** against, in order: project glossary, domain norm, library convention, then
   internal consistency (one concept, one name; one name, one concept). Common defects:
   - Wrong term: the name says something the thing is not (`accuracy` holding an F1 score,
     `resolution` holding a pixel count, `projection` for a CRS transform).
   - Ambiguous across domains: valid in one domain, misread in another present in the project.
   - Inconsistent: two names for one concept (`chip`/`tile`/`patch` used interchangeably), or
     one name for two concepts.
   - Vague: `data`, `info`, `process`, `handle`, `utils`, `result` where a domain term exists.
   - Missing units or reference frame where the domain expects them (`distance` vs `distance_m`,
     `lat`/`lon` without CRS when not WGS84).
   - Off-convention for the library: diverges from names users of that library expect
     (`xarray` dims, `torch` `forward`, sklearn `fit`/`predict`/`transform`).
4. **Grade confidence.** Every finding is one of:
   - **Wrong:** contradicts a clear domain or library norm. Suggest the replacement.
   - **Unclear:** defensible but a better or more standard term may exist, or the right term
     depends on intent you cannot see (e.g. "is this a forecast or a projection?"). Ask; do not
     rename on a guess.
   - **Inconsistent:** pick one term, preferring the glossary, then the domain norm, then the
     most frequent usage in the code.
   Every **Wrong** finding and every suggested replacement cites a source you checked (see
   "Verify, don't guess").
5. **Update the glossary** (see below; in audit mode, propose entries first).

## Verify, don't guess

When unsure whether a term is right, or what the norm is, check before answering. A confident
wrong suggestion is worse than a question, and an invented term or citation is worse than both.

- Check, in this order: the project's own docs and glossary; the installed library at the version
  the project pins (source, docstrings, `help()`, its docs for that version); the governing
  standard (PEP 8, CF standard name table, CMIP variable tables, STAC spec and extensions, OGC,
  Darwin Core, EPSG registry); papers or agency docs that define the term; web search when you
  have it.
- The reference files here are starting points, not authority. Each states when its facts were
  last checked against sources; trust it less the older or vaguer that line is. Re-check version-specific facts
  (library APIs, spec field names, product levels) against the project's version before flagging.
- Never invent a term, standard name, variable name, field name or citation. If a term you want
  to suggest cannot be traced to a source, do not suggest it as a norm.
- If you cannot verify, the finding is **Unclear**: say what you checked, what you could not
  confirm, and ask.
- A source is something a reader can open and check: a named spec or standard (with section or
  version), a library's docs or API at the pinned version, a paper (author, year, venue), an
  agency product document, or "user decision". "Standard usage", "common convention" or "best
  practice" are not sources. A citation recalled from memory but not checked this session is
  marked "(unverified)".

Renames of names you did not create in this task are suggestions. Do not make them unless the
user asks: renames ripple into public APIs, configs, saved checkpoints and data files. When
suggesting one that touches a public API, config key or serialized name, say so.

## Glossary

Path: the existing glossary if there is one; otherwise create `docs/GLOSSARY.md` from
`references/glossary-template.md`.

- Audit mode: the audit itself writes nothing. Propose the glossary entries in the report; create
  or update the file only after the user agrees.
- Docs site: when the project builds docs (`mkdocs.yml`, `properdocs.yml`, Sphinx `conf.py`) and
  you create the glossary, add it to the site navigation too, under Reference.
- Quick pass: add an entry when you settle a domain term or the user confirms one. Do not
  create the file just to record generic software names (`load_config`, `UserRepository`).
- Record decisions, not guesses: an **Unclear** term goes in only after the user answers, or in
  the "Open questions" section.
- Keep entries short: term, definition in this project, domain, terms to avoid, and source (as
  defined under "Verify, don't guess"). A term without a checkable source goes under "Open
  questions", not the table. Alphabetical within the table.

## Audit report

```
## Terminology audit: <scope>
Domains: <domain> (<evidence>), ...
Glossary: <path> (<found | missing>, <n> entries proposed)

### Wrong
- `path:line` `old_name` -> `new_name`: <one-line reason, citing the norm>
### Inconsistent
- <concept>: `a` (n uses), `b` (m uses) -> `a`: <reason>
### Unclear (needs your call)
- `path:line` `name`: <the two readings> ; options: `x` (if ...), `y` (if ...)
### Fine but notable
- <optional: good choices worth recording in the glossary>
```

Group repeated issues instead of listing every occurrence. Order sections by impact: names in
public APIs, configs and docs before local variables.
