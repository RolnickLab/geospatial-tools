# PLAN: Replace mypy with ty

## 1. Problem & Why

mypy runs with most checks off (`check_untyped_defs = false`, `ignore_missing_imports`, `attr-defined`/`union-attr`/`no-any-return` disabled) and reports nothing. ty 1.5.0 with defaults reports 19 errors on `src`, `tests` and `scripts`, several of them real bugs, and runs in 0.2 s instead of about 8 s.

## 2. Outcome & Success Criteria

- [x] `make ty` passes locally with the section 7 config
- [x] One `ty` CI job installs once and runs ty three times, with `--python-version` 3.13, 3.14 and 3.15
- [x] `make check-lint` (nox `check` session) no longer runs mypy and does not run ty
- [x] Real findings fixed: `raster.py:311`, `stac/utils.py:54`, `stac/core.py:246,249`, `utils.py:50`, `tests/test_planetary_computer_sentinel3.py:30`
- [x] `scripts/sentinel_2_search_and_process/product_search.py:142` triaged: `to_geopackage` already converts a `DataFrame`, so its signature now accepts one
- [x] `missing-type-argument` findings fixed (20, mechanical)
- [x] Every remaining suppression is `# ty: ignore[<rule>]` with a reason; no bare `# type: ignore` left
- [x] mypy removed: dependency, `[tool.mypy]`, nox `mypy` session and its call in `check`, `mypy.yml`, docs (`AGENTS.md` QA line, `README.md`, `CONTRIBUTING.md` per-version section, which becomes `ty check --python-version`)
- [x] `make test` and `make precommit` still pass

## 3. Constraints

- Pin ty to `ty>=1.5,<1.6`: releases are frequent
- `.make/` is overwritten on template updates: no edits there
- Builds on the `python-3.14` PR (#34, merged): its test matrix and `mypy.yml`
- ty takes the Python version from `requires-python` (3.13) before the environment: every non-3.13 check must pass `--python-version`
- Run with no paths, ty also checks `.make/` and `docs/`: the config must set `include`
- `noxfile.py` comes from the template only at project creation: edit it here freely
- `make mypy` lived in `.make/lint.make`: resolved by makefile 2.4.0, which replaces it with `make ty`

## 4. Non-goals

- No rules beyond section 7: `truthiness-test-of-none-union` (49 hits, idiomatic `if x:`), `missing-override-decorator` (flags `__str__`/`__repr__`), `redundant-condition-strict` (boundary guards) and `unsound-return`/`unsound-assignment` (`Unknown` from rasterio/iris, mypy's `no-any-return` equivalent) stay off
- No annotation enforcement here: ruff `ANN` on `src` is a separate PR
- Notebooks are excluded from ty, not fixed
- No ty baseline (preview feature)
- Porting to `lab-advanced-template` and `lab-uv-template` is a follow-up: section 7 config, nox `ty` session, `ty` make target replacing `mypy`, CI job

## 5. Stages

- 01 `fix-findings` (done): fix the real ty findings and `missing-type-argument` with mypy still in place, checking with `uvx ty` and the section 7 config. Also one manual pass over the 7 `truthiness-test-of-none-union` hits on `int | None` (e.g. `raster.py:156` ignores `num_of_workers=0`). Done when ty only reports the accepted list in section 6.
- 02 `swap-tooling` (done): add ty (dev dependency, section 7 config, nox `ty` session, `ty` target in `Makefile.targets` calling `nox -s ty`, `ty.yml` workflow looping over the three versions) and remove mypy. Done when the criteria in section 2 hold.

## 6. Stage Contracts

- 01 → 02: 01 leaves the code passing ty with the section 7 config apart from this accepted list: `tests/conftest.py:5` (`rasterio.crs` import), `vector.py:298` (geopandas stub), abstract class instantiation (plus `missing-argument`) in `tests/test_planetary_computer_sentinel1.py:31` and `tests/test_usgs_landsat.py:46` (deliberate `pytest.raises(TypeError)` tests), notebooks. 02 suppresses or excludes exactly those. Suppressions wait for 02 because mypy still reads the `# type: ignore` comments in 01.

## 7. Target ty Configuration

```toml
[tool.ty.src]
include = ["src", "tests", "scripts"]
exclude = ["notebooks/", "tests/test_notebooks/"]

[tool.ty.analysis]
respect-type-ignore-comments = false  # bare "# type: ignore" hides every rule

[tool.ty.terminal]
error-on-warning = true  # unused-ignore-comment and redundant-cast are warn by default

[tool.ty.rules]
blanket-ignore-comment = "error"
possibly-unresolved-reference = "error"
possibly-missing-attribute = "error"
possibly-missing-import = "error"
division-by-zero = "error"
missing-type-argument = "error"
```

mypy parity: `warn_unused_ignores` → `unused-ignore-comment`; `warn_redundant_casts` → `redundant-cast`; `no_implicit_optional` is ty's only behaviour. `ignore_missing_imports` and `check_untyped_defs = false` have no ty equivalent (ty is stricter).

## 8. Open Questions

None.

## 9. Decisions & Learnings

- 2026-12-18: replace mypy outright rather than run both; lax mypy config adds no signal (to confirm)
- 2026-12-18: corrected: ty does not take the Python version from the environment when `requires-python` is set, so the matrix needs `--python-version`
- 2026-12-18: strictness set by section 7 (bug catchers with no hits today plus one mechanical hygiene rule); section 4 lists the rules left off and why
- 2026-12-18: notebooks excluded from ty; `make check-lint` runs neither mypy nor ty; `make ty` replaces `make mypy`
- 2026-12-18: CI is one job, one install, ty run with `--python-version` 3.13, 3.14 and 3.15
- 2026-12-18: `noxfile.py` is edited here; template changes are ported later to `lab-advanced-template` and `lab-uv-template`
- 2026-12-18: the `rasterio.crs` import and `vector.py:298` are fixed in code (`from rasterio import CRS`, `Path(filename)`) instead of suppressed; only the two abstract-class tests carry `# ty: ignore`
- 2026-12-18: the nox `ty` session passes `--python sys.prefix`: nox activates an empty venv that ty would otherwise pick; `make ty TY_ARGS="--python-version 3.15"` checks another version
- 2026-12-18: imported makefile 2.4.0 (provides `make ty`); dropped the `Makefile.targets` copy; workflows call `uv-install-auto` since `uv-install-venv` was removed in 2.3.0
- 2026-12-18: `respect-type-ignore-comments = false` surfaced 2 findings hidden by mypy's bare ignores (`utils.py:50`, `test_planetary_computer_sentinel3.py:30`)
