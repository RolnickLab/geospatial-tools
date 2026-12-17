#!/usr/bin/env python3
import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

PROJECT_ROOT_ACTUAL = Path(__file__).resolve().parent.parent.parent
SCRIPT_REL_PATH = Path(".make/scripts/auto_init_script.py")
MAKE_FOLDER = ".make"

# The scripts are standalone (not part of the package): put them on the path to import them.
sys.path.insert(0, str(PROJECT_ROOT_ACTUAL / SCRIPT_REL_PATH.parent))

from auto_init_script import (  # noqa: E402
    MAKEFILE_DEFAULT_SKILLS_PREFIX,
    generate_args_and_parser,
    get_skills_prefix,
    update_makefile_variables,
)


def answer_deletion_confirmation(prompt: str) -> str:
    """
    Answers the one question the scenario flags leave open, asked when experiment configs are declined.

    Raises:
        AssertionError: For any other question, which means the script ignored a flag.
    """
    if "Do you wish to proceed?" not in prompt:
        raise AssertionError(f"Unexpected question: {prompt}")
    return "yes"


class TestAutoInit(unittest.TestCase):
    @staticmethod
    def _setup_test_env(temp_dir_path):
        """Copies essential project files to the temp directory."""
        temp_root = Path(temp_dir_path)

        items_to_copy = [
            "pyproject.toml",
            "Makefile.variables",
            "README.md",
            ".markdown-link-check.json",
            MAKE_FOLDER,
            "src",
            "CHANGES.md",
            "configs",
            "tests",
        ]

        for item in items_to_copy:
            src = PROJECT_ROOT_ACTUAL / item
            dst = temp_root / item
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif src.exists():
                shutil.copy2(src, dst)

        # Dummy file covering each reference form the rename must rewrite (and one it must not).
        dummy_file = temp_root / "src" / "dummy_script.py"
        dummy_file.write_text(
            'import core\nfrom core.utils import create_logger\nTARGET = "core.utils.LOGGER"\nimport corelib\n',
            encoding="utf-8",
        )

        # Initialize dummy git repo to test git detection
        try:
            subprocess.run(["git", "init"], cwd=temp_root, check=True, capture_output=True)
            subprocess.run(
                [
                    "git",
                    "remote",
                    "add",
                    "origin",
                    "https://githubbogusexample.com/testuser/testrepo.git",
                ],
                cwd=temp_root,
                check=True,
                capture_output=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("Warning: Failed to initialize git repo in temp dir. Git tests might fail.")

        return temp_root

    @staticmethod
    def _load_module_from_path(name, path):
        """Loads a module dynamically from a file path."""
        # The script imports its sibling import_lab_skills: load it from the same copy, not a cached one.
        sys.path.insert(0, str(path.parent))
        sys.modules.pop("import_lab_skills", None)
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load script from {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    def _verify_markdown_link_check(self, temp_root: Path):
        link_check = (temp_root / ".markdown-link-check.json").read_text()
        self.assertIn("https://githubbogusexample.com/testuser/testrepo", link_check)

    def _verify_self_update(self, python_version, script_path: Path, test_package_name: str):
        script_content = script_path.read_text()
        self.assertIn(f'PLACEHOLDER_PACKAGE_NAME = "{test_package_name}"', script_content)
        self.assertIn(
            'PLACEHOLDER_REPO_URL = "https://githubbogusexample.com/testuser/testrepo"',
            script_content,
        )
        self.assertIn(f'PLACEHOLDER_PYTHON_VERSION = "{python_version}"', script_content)

    def _verify_package_imports(self, temp_root: Path, test_package_name: str):
        dummy_file_after = temp_root / "src" / "dummy_script.py"
        dummy_content = dummy_file_after.read_text()
        self.assertIn(f"import {test_package_name}", dummy_content)
        self.assertIn(f"from {test_package_name}.utils import create_logger", dummy_content)
        self.assertIn(f'TARGET = "{test_package_name}.utils.LOGGER"', dummy_content)
        self.assertIn("import corelib", dummy_content)

        # Its dummy imports and assertions name the placeholder package on purpose.
        verify_init_after = (temp_root / MAKE_FOLDER / "tests" / "verify_init.py").read_text()
        self.assertEqual(verify_init_after, Path(__file__).read_text())

        docs = [
            temp_root / "README.md",
            temp_root / "configs" / "experiment" / "README.md",
        ]
        for doc in [d for d in docs if d.exists()]:
            doc_content = doc.read_text()
            self.assertNotIn("src/core/", doc_content)
            self.assertNotIn("from core", doc_content)
            self.assertNotIn("`core.", doc_content)
            self.assertIn(f"src/{test_package_name}/", doc_content)

    def _verify_experiment_layer(self, temp_root: Path, test_package_name: str, kept: bool):
        experiment_files = [
            temp_root / "src" / test_package_name / "cli.py",
            temp_root / "src" / test_package_name / "experiment.py",
            temp_root / "src" / test_package_name / "experiment_config.py",
            temp_root / "tests" / "test_experiment.py",
            temp_root / "tests" / "test_experiment_config.py",
            temp_root / "configs" / "experiment" / "README.md",
        ]
        for path in experiment_files:
            self.assertEqual(path.exists(), kept, f"{path} exists={path.exists()}, expected {kept}")

        pyproject = (temp_root / "pyproject.toml").read_text()
        readme = (temp_root / "README.md").read_text()
        for leftover in ['run-experiment = "', '"typer', "\nml = ", "\nhydra = "]:
            self.assertEqual(leftover in pyproject, kept, f"{leftover!r} in pyproject.toml")
        for leftover in [
            "#### Experiment configs",
            "**Run outputs.**",
            "make install-ml",
            "configs/experiment/",
        ]:
            self.assertEqual(leftover in readme, kept, f"{leftover!r} in README.md")

    def _verify_changes(self, temp_root: Path):
        changes = (temp_root / "CHANGES.md").read_text()
        self.assertIn("https://githubbogusexample.com/testuser/testrepo", changes)

    def _verify_readme(self, python_version, temp_root: Path, test_project_name: str):
        readme = (temp_root / "README.md").read_text()
        self.assertIn(f"# {test_project_name}", readme)
        self.assertNotIn("## 🚀 Template Initialization", readme)
        self.assertIn(f"This project uses **Python {python_version}**", readme)

    def _verify_makefile_variables(self, build_tool, install_env: str, python_version, temp_root: Path):
        makefile_vars = (temp_root / "Makefile.variables").read_text()
        self.assertIn(f"DEFAULT_INSTALL_ENV := {install_env}", makefile_vars)

        expected_build_tool = build_tool
        if install_env == "conda" and build_tool == "uv":
            expected_build_tool = "poetry"
        self.assertIn(f"DEFAULT_BUILD_TOOL := {expected_build_tool}", makefile_vars)
        self.assertIn(f"PYTHON_VERSION := {python_version}", makefile_vars)

    def _verify_pyprojecttoml(
        self,
        build_tool,
        install_env: str,
        python_version,
        temp_root: Path,
        test_package_name: str,
    ):
        pyproject = (temp_root / "pyproject.toml").read_text()
        self.assertIn(f'name = "{test_package_name}"', pyproject)
        self.assertIn("https://githubbogusexample.com/testuser/testrepo", pyproject)

        # Build System Assertions
        if build_tool == "uv" and install_env != "conda":
            self.assertRegex(pyproject, r'(?m)^build-backend = "hatchling\.build"')
            self.assertNotRegex(pyproject, r'(?m)^build-backend = "poetry\.core\.masonry\.api"')
        elif build_tool == "poetry" or install_env == "conda":
            self.assertRegex(pyproject, r'(?m)^build-backend = "poetry\.core\.masonry\.api"')
            self.assertNotRegex(pyproject, r'(?m)^build-backend = "hatchling\.build"')

        # Python Version Assertion
        major, minor = python_version.split(".")
        next_minor = int(minor) + 1
        expected_requires = f'requires-python = ">={major}.{minor},<{major}.{next_minor}"'
        self.assertIn(expected_requires, pyproject)

        expected_python_version = f'python_version = "{major}.{minor}"'
        self.assertIn(expected_python_version, pyproject)

    def _verify_directory_structure(self, temp_root: Path, test_package_name: str):
        expected_src = temp_root / "src" / test_package_name
        self.assertTrue(expected_src.exists(), f"Source directory {expected_src} should exist")
        self.assertFalse(
            (temp_root / "src" / "core").exists(),
            "Old source directory 'core' should be gone",
        )

    def _verify_skills(self, temp_root: Path, import_mock: mock.MagicMock, skills_prefix: str | None):
        """Checks the import call and the saved prefix, for no import or a custom prefix."""
        makefile_vars = (temp_root / "Makefile.variables").read_text()
        if skills_prefix is None:
            import_mock.assert_not_called()
            self.assertIn(f"SKILLS_PREFIX := {MAKEFILE_DEFAULT_SKILLS_PREFIX}\n", makefile_vars)
            return
        import_mock.assert_called_once_with(dry_run=False, prefix=skills_prefix)
        self.assertIn(f"SKILLS_PREFIX := {skills_prefix}\n", makefile_vars)

    def _verify_dry_run(self, temp_root: Path, test_package_name: str, output: str, skills_prefix: str | None):
        if skills_prefix:
            self.assertIn(f"naming them '{skills_prefix}-<name>'", output)
        self.assertFalse((temp_root / ".claude").exists())
        # In dry run, 'core' should still exist
        self.assertTrue((temp_root / "src" / "core").exists())
        self.assertFalse((temp_root / "src" / test_package_name).exists())
        self.assertFalse((temp_root / MAKE_FOLDER / ".init_completed").exists())

    @staticmethod
    def _skills_args(import_skills: str | None, skills_prefix: str | None) -> list[str]:
        args = []
        if import_skills is not None:
            args.extend(["--import-skills", import_skills])
        if skills_prefix:
            args.extend(["--skills-prefix", skills_prefix])
        return args

    @staticmethod
    def _import_mock(script_module, dry_run: bool) -> mock.MagicMock:
        # A full run would clone lab-starter-skills: stub it there. A dry run makes no network access.
        import_mock = mock.MagicMock(wraps=script_module.import_lab_skills)
        if not dry_run:
            import_mock = mock.MagicMock(return_value=True)
        return import_mock

    def run_init_scenario(
        self,
        install_env,
        build_tool,
        python_version,
        dry_run=False,
        use_experiment_config="yes",
        import_skills="no",
        skills_prefix=None,
    ):
        """Runs a single initialization scenario in a fresh temporary directory."""

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = self._setup_test_env(temp_dir)
            script_path = temp_root / SCRIPT_REL_PATH

            module_name = (
                f"auto_init_{install_env}_{build_tool}_{python_version.replace('.', '')}_{'dry' if dry_run else 'full'}"
            )

            try:
                script_module = self._load_module_from_path(module_name, script_path)
            finally:
                sys.path.remove(str(script_path.parent))

            # Mock sys.argv
            test_package_name = f"test_pkg_{install_env}_{build_tool}"
            test_project_name = "Test Project"
            args = [
                str(script_path),
                "--project-name",
                test_project_name,
                "--package-name",
                test_package_name,
                "--description",
                "Test Description",
                "--author",
                "Test Author",
                "--email",
                "test@example.com",
                "--python-version",
                python_version,
                "--install-env",
                install_env,
                "--use-experiment-config",
                use_experiment_config,
            ]

            args.extend(self._skills_args(import_skills=import_skills, skills_prefix=skills_prefix))

            if install_env == "conda":
                args.extend(["--conda-env-name", "test-conda-env", "--conda-tool", "mamba"])

            args.extend(["--build-tool", build_tool])

            if dry_run:
                args.append("--dry")

            original_argv = sys.argv
            sys.argv = args

            import_mock = self._import_mock(script_module=script_module, dry_run=dry_run)

            f = io.StringIO()
            try:
                with (
                    redirect_stdout(f),
                    mock.patch("builtins.input", side_effect=answer_deletion_confirmation),
                    mock.patch.object(script_module, "import_lab_skills", import_mock),
                ):
                    script_module.main()
            except SystemExit as e:
                if e.code != 0:
                    self.fail(f"Script exited with code {e.code}. Output:\n{f.getvalue()}")
            except Exception as e:
                self.fail(f"Script crashed: {e}. Output:\n{f.getvalue()}")
            finally:
                sys.argv = original_argv

            # --- Assertions ---
            if dry_run:
                self._verify_dry_run(temp_root, test_package_name, f.getvalue(), skills_prefix)
                return

            # 1. Check Directory Structure
            self._verify_directory_structure(temp_root, test_package_name)

            # 2. Check pyproject.toml
            self._verify_pyprojecttoml(build_tool, install_env, python_version, temp_root, test_package_name)

            # 3. Check Makefile.variables
            self._verify_makefile_variables(build_tool, install_env, python_version, temp_root)

            # 4. Check README.md
            self._verify_readme(python_version, temp_root, test_project_name)

            # 5. Check CHANGES.md (repo URL only)
            self._verify_changes(temp_root)

            # 6. Check Import Updates
            self._verify_package_imports(temp_root, test_package_name)

            # 7. Check Experiment Layer (kept or fully removed)
            self._verify_experiment_layer(temp_root, test_package_name, kept=use_experiment_config == "yes")

            # 8. Check Marker File
            self.assertTrue(
                (temp_root / MAKE_FOLDER / ".init_completed").exists(),
                "Init marker should exist",
            )

            # 9. Check Script Self-Update
            self._verify_self_update(python_version, script_path, test_package_name)

            # 10. Check .markdown-link-check.json
            self._verify_markdown_link_check(temp_root)

            # 11. Check the skills import and the saved prefix
            self._verify_skills(temp_root, import_mock, skills_prefix)

    def test_matrix(self):
        """Iterate through all valid combinations."""
        combinations = [
            ("uv", "uv", "3.12"),
            ("poetry", "poetry", "3.13"),
            ("conda", "poetry", "3.12"),
            ("venv", "uv", "3.12"),
        ]
        print("")  # Spacing
        for install_env, build_tool, py_ver in combinations:
            with self.subTest(install_env=install_env, build_tool=build_tool, python_version=py_ver):
                print(
                    f"Testing combination: Env={install_env}, Build={build_tool}, Py={py_ver} ...",
                    end="",
                    flush=True,
                )
                self.run_init_scenario(install_env, build_tool, py_ver)
                print(" OK")

    def test_without_experiment_config(self):
        """Declining experiment configs removes the experiment layer and everything that only exists for it."""
        print("Testing without experiment config ...", end="", flush=True)
        self.run_init_scenario("uv", "uv", "3.12", use_experiment_config="no")
        print(" OK")

    def test_dry_run(self):
        """Tests that dry-run does not modify files."""
        print("Testing Dry Run ...", end="", flush=True)
        self.run_init_scenario("uv", "uv", "3.12", dry_run=True)
        print(" OK")

    def test_dry_run_with_skills(self):
        """The skills answers reach import_lab_skills, which writes nothing in a dry run."""
        print("Testing Dry Run with skills ...", end="", flush=True)
        self.run_init_scenario("uv", "uv", "3.12", dry_run=True, import_skills="yes", skills_prefix="my-proj")
        print(" OK")

    def test_skills_prefix_alone_imports_and_saves_it(self):
        """--skills-prefix without --import-skills imports, and the prefix lands in Makefile.variables."""
        print("Testing skills prefix ...", end="", flush=True)
        self.run_init_scenario("uv", "uv", "3.12", import_skills=None, skills_prefix="my-proj")
        print(" OK")

    def test_skills_prefix_with_import_skills_no_is_rejected(self):
        """The two flags contradict each other."""
        argv = ["auto_init_script.py", "--import-skills", "no", "--skills-prefix", "my-proj"]
        with mock.patch.object(sys, "argv", argv), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            generate_args_and_parser()
        self.assertEqual(cm.exception.code, 2)


class TestUpdateMakefileVariablesSkillsPrefix(unittest.TestCase):
    def saved_prefix(self, skills_prefix: str) -> str:
        """
        Runs update_makefile_variables on a copy of the template's Makefile.variables.

        Args:
            skills_prefix: The answer to the prefix question.

        Returns:
            The SKILLS_PREFIX line written.
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            filepath = Path(temp_dir) / "Makefile.variables"
            shutil.copy2(PROJECT_ROOT_ACTUAL / "Makefile.variables", filepath)
            with redirect_stdout(io.StringIO()):
                update_makefile_variables(
                    filepath=filepath,
                    install_env="uv",
                    build_tool="uv",
                    python_version="3.12",
                    app_name="my_proj",
                    conda_env=None,
                    conda_tool=None,
                    skills_prefix=skills_prefix,
                    dry_run=False,
                )
            lines = filepath.read_text().splitlines()
        prefix_lines = [line for line in lines if line.startswith("SKILLS_PREFIX :=")]
        return prefix_lines[0]

    def test_default_answer_keeps_the_application_name_reference(self) -> None:
        """The default prefix stays tied to APPLICATION_NAME instead of a copy of its value."""
        self.assertEqual(
            self.saved_prefix(skills_prefix="my-proj"), f"SKILLS_PREFIX := {MAKEFILE_DEFAULT_SKILLS_PREFIX}"
        )

    def test_other_answers_are_saved_as_is(self) -> None:
        """A later 'make import-skills' must reuse the prefix chosen at init, 'none' included."""
        for answer in ["other-prefix", "none"]:
            with self.subTest(answer=answer):
                self.assertEqual(self.saved_prefix(skills_prefix=answer), f"SKILLS_PREFIX := {answer}")


class TestGetSkillsPrefix(unittest.TestCase):
    def answer_prompts(self, answers: list[str]) -> mock.MagicMock:
        """
        Feeds answers to `input()` in order for the rest of the test.

        Args:
            answers: What the user types, one entry per prompt.

        Returns:
            The `input` mock, to count the prompts shown.
        """
        patcher = mock.patch("builtins.input", side_effect=answers)
        fake_input = patcher.start()
        self.addCleanup(patcher.stop)
        return fake_input

    def test_enter_accepts_the_hyphenated_package_name(self) -> None:
        """The default must be a valid skill prefix, or pressing Enter would loop forever."""
        fake_input = self.answer_prompts(answers=[""])

        prefix = get_skills_prefix(cli_value=None, package_name="My_Proj")

        self.assertEqual(prefix, "my-proj")
        self.assertEqual(fake_input.call_count, 1)

    def test_none_is_accepted(self) -> None:
        """'none' is not a valid prefix, but it is a valid answer: it keeps the upstream names."""
        self.answer_prompts(answers=["none"])

        prefix = get_skills_prefix(cli_value=None, package_name="my_proj")

        self.assertEqual(prefix, "none")

    def test_invalid_answer_is_asked_again(self) -> None:
        """An invalid prefix is never passed on: the user is asked until the answer is valid."""
        answers = ["Bad_Prefix", "good-prefix"]
        fake_input = self.answer_prompts(answers=answers)

        with mock.patch("builtins.print"):
            prefix = get_skills_prefix(cli_value=None, package_name="my_proj")

        self.assertEqual(prefix, "good-prefix")
        self.assertEqual(fake_input.call_count, len(answers))

    def test_cli_value_skips_the_question(self) -> None:
        """--skills-prefix makes the script non-interactive for this question."""
        for cli_value in ["cli-prefix", "none"]:
            with self.subTest(cli_value=cli_value):
                fake_input = self.answer_prompts(answers=[])

                prefix = get_skills_prefix(cli_value=cli_value, package_name="my_proj")

                self.assertEqual(prefix, cli_value)
                fake_input.assert_not_called()


if __name__ == "__main__":
    unittest.main()
