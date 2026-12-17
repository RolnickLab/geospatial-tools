#!/usr/bin/env python3
"""
Import the latest lab-starter-skills release into this repository.

Copies the skills to `.claude/skills/`. Existing skill directories are kept as is, so local edits survive re-runs. With
`--prefix`, each skill is renamed `<prefix>-<name>` so that a user-level skill with the same name cannot hide it.
`example_CLAUDE.md` is not copied: it holds user-level preferences, see docs/agents/README.md.

Run it with `make import-skills`, which passes the package name as prefix by default (see `SKILLS_PREFIX`).

Only uses the standard library, so it runs before the project environment is installed.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SKILLS_REPO_URL = "https://github.com/RolnickLab/lab-starter-skills"
SKILLS_DIR = PROJECT_ROOT / ".claude" / "skills"

# Agent Skills spec: lowercase letters, digits and single hyphens, at most 64 characters, equal to the directory name.
SKILL_NAME_MAX_LENGTH = 64
SKILL_PREFIX_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Skill subfolders other skills point into, e.g. `ml/references/evaluation.md`.
SKILL_SUBFOLDERS = "references|scripts|assets"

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


def validate_skill_prefix(prefix: str) -> None:
    """
    Checks that a prefix gives valid skill names.

    Args:
        prefix: Prefix to put before each skill name, e.g. "my-project".

    Raises:
        ValueError: If the prefix contains anything but lowercase letters, digits and single hyphens.
    """
    if SKILL_PREFIX_PATTERN.fullmatch(prefix) is None:
        raise ValueError(
            f"Invalid skill prefix {prefix!r}: use lowercase letters, digits and single hyphens, e.g. 'my-project'."
        )


def rewrite_skill_references(text: str, skill_names: list[str], prefix: str) -> str:
    """
    Prefixes references to the imported skills.

    Hyphenated names like "teach-me" are too specific to appear by accident, so every whole-word mention is rewritten,
    headings and `#teach-me` anchors included, except after a `/` (user-level paths, URLs) and in file names such as
    `teach-me.md`, which point outside the imported copy. A bare `/teach-me` invocation is rewritten. A longer anchor
    (`#when-to-use-teach-me`) is not, though its heading is. Names that are plain words like "planning" or "ml" are rewritten only in explicit forms: `name` in
    backticks, a `/name` invocation, or a `name/SKILL.md` or `name/references/` style path. lab-starter-skills'
    scripts/check_skills.py flags single-word names written as plain words before "skill".

    Args:
        text: Content of a skill file.
        skill_names: Upstream names of all the imported skills.
        prefix: Prefix to put before each skill name.

    Returns:
        The content with the references prefixed.
    """
    for name in skill_names:
        new_name = f"{prefix}-{name}"
        escaped_name = re.escape(name)
        if "-" in name:
            # Not after "/": `~/.claude/skills/teach-me` is user level. The /name rule below handles invocations.
            text = re.sub(pattern=rf"(?<![\w/-]){escaped_name}(?![\w-]|\.\w)", repl=new_name, string=text)
        text = text.replace(f"`{name}`", f"`{new_name}`")
        text = re.sub(pattern=rf"(?<![\w./-])/{escaped_name}(?![\w/-])", repl=f"/{new_name}", string=text)
        text = re.sub(
            pattern=rf"(?<![\w./-]){escaped_name}/(?=(?:{SKILL_SUBFOLDERS})/|SKILL\.md)",
            repl=f"{new_name}/",
            string=text,
        )
    return text


def prefix_skill(skill_dir: Path, skill_name: str, skill_names: list[str], prefix: str) -> None:
    """
    Renames a copied skill in its frontmatter and prefixes its references to the other imported skills.

    Args:
        skill_dir: The copied skill directory, already named `<prefix>-<skill_name>`.
        skill_name: Upstream name of this skill.
        skill_names: Upstream names of all the imported skills.
        prefix: Prefix to put before each skill name.
    """
    skill_md = skill_dir / "SKILL.md"
    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            # Binary assets hold no references.
            continue

        new_text = rewrite_skill_references(text=text, skill_names=skill_names, prefix=prefix)
        if path == skill_md:
            new_text = re.sub(
                pattern=rf"^name:[ \t]*{re.escape(skill_name)}[ \t]*$",
                repl=f"name: {prefix}-{skill_name}",
                string=new_text,
                count=1,
                flags=re.MULTILINE,
            )
        if new_text != text:
            path.write_text(data=new_text, encoding="utf-8")


def copy_release(release_dir: Path, skills_dir: Path, prefix: str | None) -> None:
    """
    Copies the skills of a release checkout into the project, skipping existing ones.

    Args:
        release_dir: Root of the lab-starter-skills checkout.
        skills_dir: Directory to copy the skills into.
        prefix: If set, each skill is installed as `<prefix>-<name>` and its references to the others are prefixed.

    Raises:
        RuntimeError: If the prefix makes a skill name longer than the spec allows, or equal to another skill's name.
            Nothing is copied then.
    """
    skills = [path for path in sorted((release_dir / "skills").iterdir()) if path.is_dir()]
    skill_names = [skill.name for skill in skills]

    if prefix is not None and skill_names:
        longest_name = max(skill_names, key=len)
        prefixed_length = len(prefix) + 1 + len(longest_name)
        if prefixed_length > SKILL_NAME_MAX_LENGTH:
            raise RuntimeError(
                f"Prefix {prefix!r} makes '{prefix}-{longest_name}' longer than {SKILL_NAME_MAX_LENGTH} characters."
            )
        # A prefixed name equal to another skill's name would be prefixed twice by rewrite_skill_references.
        for name in skill_names:
            prefixed_name = f"{prefix}-{name}"
            if prefixed_name in skill_names:
                raise RuntimeError(f"Prefix {prefix!r} turns '{name}' into '{prefixed_name}', another skill's name.")

    skills_dir.mkdir(parents=True, exist_ok=True)
    for skill in skills:
        target_name = skill.name
        if prefix is not None:
            target_name = f"{prefix}-{skill.name}"
        target = skills_dir / target_name
        if target.exists():
            print(f"Warning: {target} already exists, skipped.")
            continue
        shutil.copytree(src=skill, dst=target)
        if prefix is not None:
            prefix_skill(skill_dir=target, skill_name=skill.name, skill_names=skill_names, prefix=prefix)
        print(f"Imported skill: {target_name}")


def import_lab_skills(dry_run: bool, prefix: str | None = None) -> bool:
    """
    Imports the latest lab-starter-skills release into the project.

    Failures are reported as warnings instead of exceptions, so the init script can continue without the skills.

    Args:
        dry_run: If True, prints the planned actions without network access or writes.
        prefix: If set, each skill is installed as `<prefix>-<name>`. None keeps the upstream names.

    Returns:
        True if the release was imported (even if some files were skipped), False otherwise.

    Raises:
        ValueError: If the prefix is invalid, see `validate_skill_prefix`.
    """
    naming = "keeping the upstream skill names"
    if prefix is not None:
        validate_skill_prefix(prefix=prefix)
        naming = f"naming them '{prefix}-<name>'"

    if dry_run:
        print(
            f"[Dry Run] Would import the skills of the latest release of {SKILLS_REPO_URL} into {SKILLS_DIR}, "
            f"{naming} and keeping existing ones."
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
            copy_release(release_dir=release_dir, skills_dir=SKILLS_DIR, prefix=prefix)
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
    parser.add_argument(
        "--dry", dest="dry_run", action="store_true", help="Preview changes without network access or writes"
    )
    parser.add_argument("--prefix", help="Install each skill as <prefix>-<name>, e.g. the package name with hyphens")
    args = parser.parse_args()

    if args.prefix is not None:
        try:
            validate_skill_prefix(prefix=args.prefix)
        except ValueError as e:
            parser.error(str(e))

    if not import_lab_skills(dry_run=args.dry_run, prefix=args.prefix):
        sys.exit(1)


if __name__ == "__main__":
    main()
