#!/usr/bin/env python3
"""
Import the latest lab-starter-skills release into this repository.

Copies the skills to `.claude/skills/`. Existing skill directories are kept as is, so local edits survive re-runs.
`example_CLAUDE.md` is not copied: it holds user-level preferences, see docs/agents/README.md.

Run it with `make import-skills`.

Only uses the standard library, so it runs before the project environment is installed.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SKILLS_REPO_URL = "https://github.com/RolnickLab/lab-starter-skills"
SKILLS_DIR = PROJECT_ROOT / ".claude" / "skills"

# Fail instead of hanging on a credentials prompt when the repository is unreachable.
GIT_ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}


def get_latest_tag(repo_url: str) -> str:
    """
    Returns the most recent release tag of a remote repository.

    Args:
        repo_url: URL of the remote git repository.

    Returns:
        The tag name, e.g. "0.1.1".

    Raises:
        RuntimeError: If the repository has no tags.
        subprocess.CalledProcessError: If the repository cannot be reached.
    """
    result = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", "--sort=-version:refname", repo_url],
        check=True,
        capture_output=True,
        text=True,
        env=GIT_ENV,
    )
    lines = result.stdout.splitlines()
    if not lines:
        raise RuntimeError(f"No release tags found in {repo_url}")
    return lines[0].split("\t")[1].removeprefix("refs/tags/")


def copy_release(release_dir: Path) -> None:
    """
    Copies the skills of a release checkout into the project, skipping existing ones.

    Args:
        release_dir: Root of the lab-starter-skills checkout.
    """
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    for skill in sorted((release_dir / "skills").iterdir()):
        if not skill.is_dir():
            continue
        target = SKILLS_DIR / skill.name
        if target.exists():
            print(f"Warning: {target} already exists, skipped.")
            continue
        shutil.copytree(src=skill, dst=target)
        print(f"Imported skill: {skill.name}")


def import_lab_skills(dry_run: bool) -> bool:
    """
    Imports the latest lab-starter-skills release into the project.

    Failures are reported as warnings instead of exceptions, so the init script can continue without the skills.

    Args:
        dry_run: If True, prints the planned actions without network access or writes.

    Returns:
        True if the release was imported (even if some files were skipped), False otherwise.
    """
    if dry_run:
        print(
            f"[Dry Run] Would import the skills of the latest release of {SKILLS_REPO_URL} into {SKILLS_DIR}, "
            "keeping existing ones."
        )
        return True

    try:
        tag = get_latest_tag(repo_url=SKILLS_REPO_URL)
        print(f"Importing lab-starter-skills {tag}...")
        with tempfile.TemporaryDirectory() as tmp_dir:
            release_dir = Path(tmp_dir) / "lab-starter-skills"
            subprocess.run(
                ["git", "clone", "--quiet", "--depth", "1", "--branch", tag, SKILLS_REPO_URL, str(release_dir)],
                check=True,
                capture_output=True,
                text=True,
                env=GIT_ENV,
            )
            copy_release(release_dir=release_dir)
    except subprocess.CalledProcessError as e:
        print(f"Warning: git failed, lab-starter-skills not imported: {e.stderr.strip()}")
    except (OSError, RuntimeError) as e:
        # OSError covers a missing git executable and copy failures.
        print(f"Warning: lab-starter-skills not imported: {e}")
    else:
        print(f"Done with lab-starter-skills {tag}. Review any changes and commit them.")
        return True

    print(f"See {SKILLS_REPO_URL} for manual installation instructions.")
    return False


def main() -> None:
    """Parses arguments and runs the import."""
    parser = argparse.ArgumentParser(description=f"Import the latest release of {SKILLS_REPO_URL}.")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without network access or writes")
    args = parser.parse_args()

    if not import_lab_skills(dry_run=args.dry_run):
        sys.exit(1)


if __name__ == "__main__":
    main()
