# Software and Python Naming

Last checked against sources: not yet (written from memory, reviewed 2026-12-16).

## Python (PEP 8 and common practice)
- `snake_case` functions, variables, modules; `PascalCase` classes; `UPPER_SNAKE` module constants;
  leading `_` for private. Packages short, lowercase, no underscores if avoidable.
- Exceptions end in `Error` (`InvalidCRSError`), not `Exception` or `Fail`.
- Booleans read as predicates: `is_valid`, `has_nodata`, `should_resample`, `use_amp` (for flags).
- Functions are verbs (`load_scene`, `compute_ndvi`); classes and values are nouns (`SceneLoader`,
  `ndvi`). A function named as a noun (`ndvi(x)`) is acceptable only for pure math functions.
- Getter-style `get_` only for cheap access; use `load_`, `fetch_`, `compute_`, `build_`,
  `read_`/`write_` to signal I/O or cost. `fetch` implies network; `load` implies disk or cache.
- Collections plural (`scenes`), single items singular; mappings `x_by_y` or `y_to_x`
  (`band_by_name`, `label_to_index`).
- Counts `n_samples` or `num_samples` (pick one per project; sklearn/numpy use `n_`). Indices `idx`
  or `_index`; avoid `i` outside short loops.
- Units in names when the type does not carry them: `timeout_s`, `distance_m`, `area_km2`,
  `temperature_k`. Prefer SI or the domain's standard unit.
- Avoid shadowing builtins (`id`, `type`, `input`, `filter`, `map`, `range`, `format`).

## Code structure vocabulary
Use these words only for what they mean; misused they mislead readers about design:
- `Manager`, `Handler`, `Processor`, `Helper`, `Utils`: vague. Name what it does.
- `Factory` creates objects; `Builder` builds stepwise; `Registry` maps names to things;
  `Adapter` converts one interface to another; `Wrapper` adds behaviour around one object.
- `Repository` (DDD) persists domain objects; `Service` holds operations not owned by one object;
  `Client` talks to a remote API; `Provider` supplies a dependency.
- `config` (static settings), `params`/`hparams` (tunable values), `options` (call-time choices),
  `context` (ambient state). Do not mix.
- `schema` (structure definition), `model` (pydantic/ORM data class or ML model: see
  `collisions.md`), `spec` (requested shape of something to build).
- `validate` (check, raise or report), `sanitize`/`clean` (modify to valid), `normalize`
  (bring to canonical form; in ML means rescaling: see `collisions.md`).
- `parse` (text -> structure), `serialize`/`deserialize` (object <-> bytes/text), `encode`/`decode`.
- `cache` (recomputable copy), `store` (source of truth), `buffer` (transient queue).

## APIs, CLIs, configs
- CLI flags kebab-case (`--max-epochs`); config keys and env vars match the project's
  existing style (YAML snake_case is common; env vars `UPPER_SNAKE` with app prefix).
- Same concept, same name across code, config, CLI and docs (`max_epochs` everywhere, not
  `epochs` in YAML and `num_epochs` in code).
- REST: plural nouns for collections (`/scenes/{scene_id}`), verbs only for actions that are not
  CRUD.
- Versioned or serialized names (config keys, checkpoint keys, column names, file formats) are
  part of a contract: renaming them needs migration or aliases.

## Documentation wording
- Diátaxis section names: Tutorials, How-to guides, Reference, Explanation.
- "Deprecated" (still works, will be removed) vs "removed" vs "unsupported".
- "Must"/"should"/"may" per RFC 2119 in specs and contracts.
- Keep one term per concept between docs and code; docs saying "tile" while code says `chip` is
  an inconsistency finding.
