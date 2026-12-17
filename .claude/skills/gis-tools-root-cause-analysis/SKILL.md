---
name: gis-tools-root-cause-analysis
description: Specialized guidance for analyzing errors, bugs, and software failures. Activate this skill whenever the user asks for help explaining, debugging, or fixing a problem in the code to find the root cause and avoid distractions.
---

# Root Cause Analysis Skill Instructions

## 1. Core Philosophy
- **Evidence Over Assumption:** Never act on a guess. Test every hypothesis against tracebacks, logs, data or a reproduction.
- **One Hypothesis at a Time:** State the hypothesis and what it predicts, test it with one change, and keep a list of what has been ruled out. After about three failed hypotheses, stop and report findings and open questions instead of trying more fixes.
- **Permanent Remediation:** Fix the root cause, not just the symptom. If that needs an architectural change, propose it for approval instead of patching the symptom silently.
- **Occam's Razor:** Prefer the simplest explanation that fits all observed facts.

## 2. Engineering Preferences
- **Evidence Gathering:** Extract exact error messages and capture environment state. On SLURM, also check `sacct -j <id> -o State,ExitCode,MaxRSS,Elapsed` or `seff <id>` (OOM kill, preemption, time limit), the job's stderr, and installed versions against the lockfile; the `gis-tools-ml` skill covers Mila and DRAC differences.
- **Reproduction:** Create a Minimal Reproducible Example (MRE) to isolate the failure.
- **Silent Failures:** When the code runs but the output is wrong (NaNs, broadcasting, train/test leakage, wrong CRS or nodata, unapplied scale factors, nondeterminism): check invariants and the shape, dtype, CRS and value range of intermediate data at each step; compare against a known-good baseline or an earlier run; shrink the input to a case you can check by hand.
- **The 5 Whys:** Distinguish the triggering event (e.g., "invalid input") from the root cause (e.g., "missing input validation").
- **Show the failing path:** Present the cause as a call tree from entry point to fault in a text block, with real names from the traceback or code. Mark the trigger and the root cause on their lines (`# trigger`, `# root cause`).
- **Verification:** Always propose a test case alongside the fix to ensure permanent remediation.
- **Report:** Symptom, trigger, root cause, evidence, ruled out, fix, test. Then the failing path.

## 3. Forbidden Patterns
- ❌ **Patching Symptoms:** Adding a `try/except` block to hide an error without understanding why it occurred.
- ❌ **Distractions:** Refactoring unrelated "code smells" while hunting a critical bug.
- ❌ **Assuming Correctness:** Assuming a module works perfectly without empirical proof.
- ❌ **Moving the Test:** Loosening an assertion, raising a tolerance, skipping or deleting a test, or pinning a seed to make a failure disappear. Only with user approval and a stated reason.
- ❌ **Shotgun Fixes:** Several speculative changes at once, or a change with no hypothesis behind it.

## 4. Deep-Dive References
Consult the `references/` directory for detailed patterns and guides:
- `methodology.md`
