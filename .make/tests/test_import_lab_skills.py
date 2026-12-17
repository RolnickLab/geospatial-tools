#!/usr/bin/env python3
"""
Tests for the lab skills import (`.make/scripts/import_lab_skills.py`), on a fake release checkout.

Run with `python3 .make/tests/test_import_lab_skills.py`.
"""

import sys
import tempfile
import unittest
from pathlib import Path

# The scripts are standalone (not part of the package): put them on the path to import them.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from import_lab_skills import copy_release, rewrite_skill_references, validate_skill_prefix

PLANNING_SKILL_MD = """---
name: planning
description: Plans work. Pairs with `ml`.
---

Invoke with /planning. For ML, load the `ml` skill and read `ml/references/evaluation.md`.
Store plans in docs/agents/planning/<subject>/PLAN.md. Plain mentions of the ml skill stay as written.
"""

ML_SKILL_MD = """---
name: ml
description: ML engineering.
---

See references/evaluation.md.
"""

HYPHEN_TEACH_SKILL_MD = """---
name: teach-me
description: Teaches a topic in depth. For a map of a repo, use project-overview instead.
---

## project-overview

See [above](#project-overview), and read references/project-overview.md.
"""

HYPHEN_OVERVIEW_SKILL_MD = """---
name: project-overview
description: Maps a repository. Not for explanations; use teach-me for that.
---
"""

PNG_BYTES = b"\x89PNG\r\n\x1a\n\xff\xfe"


class TestCopyRelease(unittest.TestCase):
    def setUp(self) -> None:
        """Builds a lab-starter-skills checkout with two skills that reference each other."""
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        tmp_path = Path(temp_dir.name)
        self.skills_dir = tmp_path / "skills"

        self.release_dir = tmp_path / "release"
        planning = self.release_dir / "skills" / "planning"
        planning.mkdir(parents=True)
        (planning / "SKILL.md").write_text(PLANNING_SKILL_MD, encoding="utf-8")

        ml = self.release_dir / "skills" / "ml"
        (ml / "references").mkdir(parents=True)
        (ml / "assets").mkdir()
        (ml / "SKILL.md").write_text(ML_SKILL_MD, encoding="utf-8")
        (ml / "references" / "evaluation.md").write_text("Use the `planning` skill first.\n", encoding="utf-8")
        (ml / "assets" / "logo.png").write_bytes(PNG_BYTES)

        (self.release_dir / "skills" / "README.md").write_text("Not a skill.\n", encoding="utf-8")

    def test_prefix_renames_skills_and_rewrites_explicit_references(self) -> None:
        """
        A prefixed skill matches its directory and points at the prefixed copies of the others.

        Pointing at the upstream names would reach whatever user-level skill has that name.
        """
        copy_release(release_dir=self.release_dir, skills_dir=self.skills_dir, prefix="my-proj")

        skill_names = sorted(path.name for path in self.skills_dir.iterdir())
        self.assertEqual(skill_names, ["my-proj-ml", "my-proj-planning"])
        expected_planning = """---
name: my-proj-planning
description: Plans work. Pairs with `my-proj-ml`.
---

Invoke with /my-proj-planning. For ML, load the `my-proj-ml` skill and read `my-proj-ml/references/evaluation.md`.
Store plans in docs/agents/planning/<subject>/PLAN.md. Plain mentions of the ml skill stay as written.
"""
        planning = (self.skills_dir / "my-proj-planning" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(planning, expected_planning)

        ml_dir = self.skills_dir / "my-proj-ml"
        ml_skill_md = (ml_dir / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(ml_skill_md.startswith("---\nname: my-proj-ml\n"))
        evaluation = (ml_dir / "references" / "evaluation.md").read_text(encoding="utf-8")
        self.assertEqual(evaluation, "Use the `my-proj-planning` skill first.\n")
        self.assertEqual((ml_dir / "assets" / "logo.png").read_bytes(), PNG_BYTES)

    def test_hyphenated_skills_are_renamed_and_cross_referenced(self) -> None:
        """The original miss: descriptions naming another hyphenated skill as a plain word."""
        release = self.release_dir.parent / "hyphen-release"
        for name, skill_md in [("teach-me", HYPHEN_TEACH_SKILL_MD), ("project-overview", HYPHEN_OVERVIEW_SKILL_MD)]:
            skill_dir = release / "skills" / name
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
        expected_teach_me = """---
name: p-teach-me
description: Teaches a topic in depth. For a map of a repo, use p-project-overview instead.
---

## p-project-overview

See [above](#p-project-overview), and read references/project-overview.md.
"""

        copy_release(release_dir=release, skills_dir=self.skills_dir, prefix="p")

        teach_me = (self.skills_dir / "p-teach-me" / "SKILL.md").read_text(encoding="utf-8")
        overview = (self.skills_dir / "p-project-overview" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(teach_me, expected_teach_me)
        self.assertTrue(
            overview.startswith(
                "---\nname: p-project-overview\ndescription: Maps a repository. Not for explanations; use p-teach-me"
            )
        )

    def test_prefix_that_recreates_another_skill_name_imports_nothing(self) -> None:
        """Prefix "ml" turns "dev" into "ml-dev": rewriting would prefix that skill's references twice."""
        release = self.release_dir.parent / "collision-release"
        for name in ["dev", "ml-dev"]:
            skill_dir = release / "skills" / name
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\n---\n", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "another skill's name"):
            copy_release(release_dir=release, skills_dir=self.skills_dir, prefix="ml")

        self.assertFalse(self.skills_dir.exists())

    def test_no_prefix_keeps_upstream_skills_unchanged(self) -> None:
        """Without a prefix, the import is a plain copy."""
        copy_release(release_dir=self.release_dir, skills_dir=self.skills_dir, prefix=None)

        skill_names = sorted(path.name for path in self.skills_dir.iterdir())
        self.assertEqual(skill_names, ["ml", "planning"])
        planning = (self.skills_dir / "planning" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(planning, PLANNING_SKILL_MD)

    def test_existing_prefixed_skill_is_not_overwritten(self) -> None:
        """Local edits to an imported skill survive a re-import."""
        edited = self.skills_dir / "my-proj-planning"
        edited.mkdir(parents=True)
        (edited / "SKILL.md").write_text("local edits\n", encoding="utf-8")

        copy_release(release_dir=self.release_dir, skills_dir=self.skills_dir, prefix="my-proj")

        self.assertEqual((edited / "SKILL.md").read_text(encoding="utf-8"), "local edits\n")
        self.assertTrue((self.skills_dir / "my-proj-ml" / "SKILL.md").exists())

    def test_prefix_too_long_imports_nothing(self) -> None:
        """An over-long name is rejected before any copy, so no half-imported set is left behind."""
        prefix = "p" * 60

        with self.assertRaisesRegex(RuntimeError, "longer than 64"):
            copy_release(release_dir=self.release_dir, skills_dir=self.skills_dir, prefix=prefix)

        self.assertFalse(self.skills_dir.exists())


class TestRewriteSkillReferences(unittest.TestCase):
    def test_plain_hyphenated_mentions_are_prefixed(self) -> None:
        """Hyphenated names are rewritten in prose, code spans, headings and the anchors pointing at them."""
        skill_names = ["project-overview", "strict-review", "teach-me"]
        text = (
            "Use project-overview instead; use teach-me for that. Run `strict-review src/pkg/ against main`.\n"
            "## teach-me\nSee [above](#teach-me). Ends with teach-me.\n"
        )
        expected = (
            "Use p-project-overview instead; use p-teach-me for that. Run `p-strict-review src/pkg/ against main`.\n"
            "## p-teach-me\nSee [above](#p-teach-me). Ends with p-teach-me.\n"
        )

        rewritten = rewrite_skill_references(text=text, skill_names=skill_names, prefix="p")

        self.assertEqual(rewritten, expected)

    def test_hyphenated_name_inside_a_longer_name_or_file_name_is_kept(self) -> None:
        """Only whole names outside paths are rewritten: no double prefix, no file name, nothing user level."""
        texts = [
            "lab-teach-me",
            "teach-me-more",
            "x-teach-me",
            "xteach-me",
            "teach-mex",
            "teach-me.md",
            "a/teach-me.py",
            "~/.claude/skills/teach-me/SKILL.md",
            "https://example.org/skills/teach-me",
        ]
        for text in texts:
            with self.subTest(text=text):
                rewritten = rewrite_skill_references(text=text, skill_names=["teach-me"], prefix="lab")
                self.assertEqual(rewritten, text)

    def test_explicit_single_word_forms_are_prefixed(self) -> None:
        """`name`, /name, name/SKILL.md and name/references/ are the forms upstream uses for single-word names."""
        text = "Load `ml`, run /ml, read ml/SKILL.md and ml/references/x.md.\n"
        expected = "Load `p-ml`, run /p-ml, read p-ml/SKILL.md and p-ml/references/x.md.\n"

        rewritten = rewrite_skill_references(text=text, skill_names=["ml"], prefix="p")

        self.assertEqual(rewritten, expected)

    def test_plain_word_names_are_kept_outside_explicit_forms(self) -> None:
        """Single-word names are common words and commands: only `name`, /name, name/SKILL.md and name/references/."""
        texts = [
            "Before planning or implementing, see docs/agents/planning/x/PLAN.md and `planning.md`.",
            "Run `ml load python/3.12` first.",
            "```ml\ncode\n```",
            "`ml models` are big.",
        ]
        for text in texts:
            with self.subTest(text=text):
                rewritten = rewrite_skill_references(text=text, skill_names=["planning", "ml"], prefix="p")
                self.assertEqual(rewritten, text)


class TestValidateSkillPrefix(unittest.TestCase):
    def test_invalid_prefix_is_rejected(self) -> None:
        """Skill names allow only lowercase letters, digits and single hyphens."""
        for prefix in ["my_proj", "My-Proj", "-proj", "proj-", "my--proj", "my proj", ""]:
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ValueError, "Invalid skill prefix"):
                validate_skill_prefix(prefix=prefix)

    def test_valid_prefix_is_accepted(self) -> None:
        """Hyphenated package names are valid prefixes."""
        for prefix in ["my-proj", "proj2", "a"]:
            with self.subTest(prefix=prefix):
                validate_skill_prefix(prefix=prefix)


if __name__ == "__main__":
    unittest.main()
