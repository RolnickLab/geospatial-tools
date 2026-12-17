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

from import_lab_skills import copy_release, validate_skill_prefix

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
