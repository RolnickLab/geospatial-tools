# PLAN: Replace mypy with ty

## 1. Problem & Why

mypy runs with most checks off (`check_untyped_defs = false`, `ignore_missing_imports`, `attr-defined`/`union-attr`/`no-any-return` disabled) and reports nothing. ty 1.5.0 with defaults reports 19 errors, several of them real bugs, and runs in 0.2 s instead of about 8 s.

## 2. Outcome & Success Criteria

- [ ] `make ty` passes locally; a `ty` workflow passes on Python 3.13, 3.14 and 3.15
- [ ] Real findings fixed: `raster.py:311`, `stac/utils.py:54`, `stac/core.py:246,249`, abstract class instantiation in two tests
- [ ] Every remaining suppression has a rule code and a reason
- [ ] mypy removed: dependency, `[tool.mypy]`, nox session, `mypy.yml`, docs (`AGENTS.md`, `README.md`, `CONTRIBUTING.md`)
- [ ] `make test` and `make precommit` still pass

## 3. Constraints

- Pin ty to `ty>=1.5,<1.6`: releases are frequent
- `.make/` is overwritten on template updates: no edits there
- Builds on the `python-3.14` PR (#34, merged): its test matrix and `mypy.yml`

## 4. Non-goals

- No stricter ty rules than defaults
- No fixes in notebooks beyond excluding or suppressing them
- No ty baseline (preview feature)

## 5. Stages

- 01 `fix-findings` (active): fix the real ty findings with mypy still in place. Done when ty only reports accepted false positives.
- 02 `swap-tooling` (later): add ty (dependency, config, nox session, `Makefile.targets` target, workflow) and remove mypy. Done when the criteria in section 2 hold.

## 6. Stage Contracts

- 01 → 02: 01 leaves the code passing ty apart from a listed set of false positives (`rasterio.crs` import, `vector.py:298` geopandas stub, notebooks); 02 suppresses or excludes exactly those.

## 8. Open Questions

- [ ] Is `noxfile.py` template-managed? If so, where does the ty session go? (owner: user, blocks: 02)
- [ ] Notebooks: exclude from ty, or fix the `None` handling? (owner: user, blocks: 02)
- [ ] Should `make check-lint` (nox `check` session) call ty in place of mypy? (owner: user, blocks: 02)

## 9. Decisions & Learnings

- 2026-12-18: replace mypy outright rather than run both; lax mypy config adds no signal (to confirm)
- 2026-12-18: ty infers the Python version from the environment, so the per-version matrix carries over
