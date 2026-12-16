"""Tests of the ratchet in scripts/validate_changed.py.

A stub validator stands in for the real one: it reports an error for every
`BAD:<field>:<message>` line of a file, so the tests control exactly which
errors a file has before and after a change.
"""

import io
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import validate_changed as vc  # noqa: E402

STUB = textwrap.dedent(
    '''
    import sys
    args = sys.argv[1:]
    paths = [a for a in args if a.endswith((".yaml", ".yml"))]
    failed = False
    for p in paths:
        for line in open(p).read().splitlines():
            if line.startswith("BAD:"):
                _, field, message = line.split(":", 2)
                print(f"ERROR {p} [{field}]: {message}")
                failed = True
    sys.exit(1 if failed else 0)
    '''
)


def run(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class RatchetTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name) / "repo"
        self.repo.mkdir()
        self.validator = Path(self._tmp.name) / "stub_validator.py"
        self.validator.write_text(STUB)
        self.schemas = Path(self._tmp.name) / "schemas"
        self.schemas.mkdir()
        run("init", "-q", "-b", "main", cwd=self.repo)
        run("config", "user.email", "t@example.com", cwd=self.repo)
        run("config", "user.name", "t", cwd=self.repo)

    def write(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message):
        run("add", "-A", cwd=self.repo)
        run("commit", "-q", "-m", message, cwd=self.repo)

    def branch(self):
        run("checkout", "-q", "-b", "pr", cwd=self.repo)

    def check(self, ignore=None):
        return vc.find_new_errors(
            "main", self.validator, self.schemas, ignore or [], cwd=self.repo
        )

    # -- modified files -------------------------------------------------
    def test_no_changes_checks_nothing(self):
        self.write("features/a/feature.yaml", "x: 1\n")
        self.commit("base")
        self.branch()
        self.assertEqual(self.check(), ([], 0, 0))

    def test_changes_outside_features_are_ignored(self):
        self.write("features/a/feature.yaml", "BAD:f:old\n")
        self.commit("base")
        self.branch()
        self.write("README.md", "hi\n")
        self.commit("docs")
        self.assertEqual(self.check()[1], 0)

    def test_preexisting_errors_in_a_modified_file_are_tolerated(self):
        self.write("features/a/changes/v1/change.yaml", "status: planned\nBAD:target_date:ausente\n")
        self.commit("base")
        self.branch()
        self.write("features/a/changes/v1/change.yaml", "status: completed\nBAD:target_date:ausente\n")
        self.commit("close")
        new, checked, tolerated = self.check()
        self.assertEqual((new, checked, tolerated), ([], 1, 1))

    def test_a_new_error_in_a_modified_file_fails(self):
        self.write("features/a/changes/v1/change.yaml", "BAD:target_date:ausente\n")
        self.commit("base")
        self.branch()
        self.write("features/a/changes/v1/change.yaml", "BAD:target_date:ausente\nBAD:status:invalido\n")
        self.commit("break")
        new, _, tolerated = self.check()
        self.assertEqual([e[1:] for e in new], [("status", "invalido")])
        self.assertEqual(tolerated, 1)

    def test_a_repeated_error_counts_even_if_indexes_differ(self):
        msg = "se esperaba un objeto"
        self.write("features/a/changes/v1/tasks/001-x.yaml", f"BAD:files_to_modify[0]:{msg}\n")
        self.commit("base")
        self.branch()
        self.write(
            "features/a/changes/v1/tasks/001-x.yaml",
            f"BAD:files_to_modify[0]:{msg}\nBAD:files_to_modify[1]:{msg}\n",
        )
        self.commit("more")
        new, _, tolerated = self.check()
        self.assertEqual(len(new), 1)
        self.assertEqual(tolerated, 1)

    def test_fixing_errors_passes(self):
        self.write("features/a/feature.yaml", "BAD:status:invalido\n")
        self.commit("base")
        self.branch()
        self.write("features/a/feature.yaml", "status: planned\n")
        self.commit("fix")
        self.assertEqual(self.check()[0], [])

    # -- added files ----------------------------------------------------
    def test_every_error_in_a_new_file_fails(self):
        self.write("features/a/feature.yaml", "x: 1\n")
        self.commit("base")
        self.branch()
        self.write("features/b/feature.yaml", "BAD:status:invalido\nBAD:title:falta\n")
        self.commit("new")
        new, checked, _ = self.check()
        self.assertEqual((len(new), checked), (2, 1))

    def test_ignore_patterns_only_apply_to_new_files(self):
        ignore = [re.compile(r"^nombre de archivo: '\d{3}-")]
        self.write("features/a/changes/v1/tasks/001-x.yaml", "BAD:nombre de archivo:'001-x.yaml' no cumple\n")
        self.commit("base")
        self.branch()
        # New file with the tolerated convention passes...
        self.write("features/a/changes/v1/tasks/002-y.yaml", "BAD:nombre de archivo:'002-y.yaml' no cumple\n")
        # ...but a new error of another kind in the same PR does not.
        self.write("features/a/changes/v1/tasks/003-z.yaml", "BAD:status:invalido\n")
        self.commit("tasks")
        new, _, tolerated = self.check(ignore)
        self.assertEqual([e[1:] for e in new], [("status", "invalido")])
        self.assertEqual(tolerated, 1)

    def test_a_renamed_file_keeps_its_old_errors_tolerated(self):
        self.write("features/a/changes/v1/tasks/001-x.yaml", "BAD:phase:legado\nline: 1\n")
        self.commit("base")
        self.branch()
        run("mv", "features/a/changes/v1/tasks/001-x.yaml", "features/a/changes/v1/tasks/001-renamed.yaml", cwd=self.repo)
        self.commit("rename")
        new, checked, tolerated = self.check()
        self.assertEqual((new, checked, tolerated), ([], 1, 1))

    def test_deleted_files_are_not_checked(self):
        self.write("features/a/feature.yaml", "BAD:status:invalido\n")
        self.commit("base")
        self.branch()
        run("rm", "-q", "features/a/feature.yaml", cwd=self.repo)
        self.commit("delete")
        self.assertEqual(self.check()[1], 0)

    def test_a_crashed_validator_is_not_taken_as_valid(self):
        self.write("README.md", "x\n")
        self.commit("base")
        self.branch()
        self.write("features/a/feature.yaml", "x: 1\n")
        self.commit("new")
        self.validator.write_text("raise RuntimeError('boom')\n")
        with self.assertRaisesRegex(vc.UsageError, "boom"):
            self.check()


class CliTest(unittest.TestCase):
    def test_missing_validator_is_an_environment_error(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = vc.main(["--validator", "/nonexistent.py", "--schemas", tempfile.gettempdir()])
        self.assertEqual(code, 2)
        self.assertIn("No se encontro el validador", out.getvalue())

    def test_ignore_file_skips_comments_and_blank_lines(self):
        with tempfile.NamedTemporaryFile("w", suffix=".ignore", delete=False) as f:
            f.write("# comment\n\n^foo: bar\n")
        self.addCleanup(os.unlink, f.name)
        patterns = vc.load_ignore(Path(f.name))
        self.assertEqual([p.pattern for p in patterns], ["^foo: bar"])

    def test_shipped_ignore_file_tolerates_only_the_documented_conventions(self):
        patterns = vc.load_ignore(vc.DEFAULT_IGNORE_FILE)
        tolerated = ("nombre de archivo", "'001-create-x' no cumple NN-accion-componente.yaml (NN de 2 digitos)")
        self.assertTrue(vc.is_tolerated(("p", *tolerated), patterns))
        files = ("files_to_modify[N]", "se esperaba un objeto y se encontro un string")
        self.assertTrue(vc.is_tolerated(("p", *files), patterns))
        for field, message in (
            ("nombre de archivo", "'01_Create_X' no cumple NN-accion-componente.yaml (NN de 2 digitos)"),
            ("status", "valor 'DONE' no permitido"),
            ("layer", "valor 'script' no permitido"),
        ):
            self.assertFalse(vc.is_tolerated(("p", field, message), patterns), field)


class RealValidatorTest(unittest.TestCase):
    """The ratchet parses the text output of validate_specs.py: this pins the format."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve() / "registry"
        self.task = self.repo / "features" / "f" / "changes" / "v1" / "tasks" / "001-x.yaml"
        self.task.parent.mkdir(parents=True)
        self.write_task("PENDING")
        run("init", "-q", "-b", "main", cwd=self.repo)
        run("config", "user.email", "t@example.com", cwd=self.repo)
        run("config", "user.name", "t", cwd=self.repo)
        run("add", "-A", cwd=self.repo)
        run("commit", "-q", "-m", "base", cwd=self.repo)
        run("checkout", "-q", "-b", "pr", cwd=self.repo)

    def write_task(self, status):
        self.task.write_text(
            f"task: x\nid: TASK-001\nlevel: L1\nparent: technical.yaml\nstatus: {status}\n"
        )

    def main(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = vc.main(["--base", "main", "--repo", str(self.repo)])
        return code, out.getvalue()

    def test_defaults_report_only_the_new_error(self):
        self.write_task("DONE")
        run("commit", "-qam", "break", cwd=self.repo)
        code, out = self.main()
        self.assertEqual(code, 1, out)
        self.assertIn("errores nuevos: 1", out)
        self.assertIn("[status]: valor 'DONE' no permitido", out)

    def test_defaults_pass_when_the_change_adds_no_errors(self):
        self.write_task("COMPLETED")
        run("commit", "-qam", "close", cwd=self.repo)
        code, out = self.main()
        self.assertEqual(code, 0, out)
        self.assertIn("Specs cambiadas: 1", out)


if __name__ == "__main__":
    unittest.main()
