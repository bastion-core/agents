"""Tests del validador de specs SDD.

Ejecutar: python3 -m unittest discover -s scripts/tests -v
"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

SCRIPTS = Path(__file__).resolve().parent.parent
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import validate_specs as vs  # noqa: E402

SCHEMAS_DIR = REPO / "context" / "sdd-specs"

BLOCKED_BY = {
    "reason": "Falta el acceso de lectura al DWH de produccion",
    "since": "2026-12-20",
    "depends_on": [{"type": "external", "ref": "Acceso al DWH de produccion"}],
}


def load_example(name):
    return yaml.safe_load((SCHEMAS_DIR / f"{name}.example.yaml").read_text(encoding="utf-8"))


class SpecTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemas = vs.load_schemas(SCHEMAS_DIR)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def write(self, rel, data):
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return path

    def run_validator(self, rel, data, spec_type):
        path = self.write(rel, data)
        return vs.validate_file(path, spec_type, self.schemas)

    def task(self, **overrides):
        data = load_example("task")
        data.update(overrides)
        return data

    def errors(self, findings, field=None):
        return [f for f in findings if f.level == vs.ERROR and (field is None or f.field == field)]

    def warnings(self, findings, field=None):
        return [f for f in findings if f.level == vs.AVISO and (field is None or f.field == field)]


class TaskStatusTests(SpecTestCase):
    def test_all_five_task_statuses_are_valid(self):
        for status in ("PENDING", "IN_PROGRESS", "COMPLETED", "BLOCKED", "CANCELLED"):
            with self.subTest(status=status):
                extra = {"blocked_by": BLOCKED_BY} if status == "BLOCKED" else {}
                findings = self.run_validator("t/tasks/01-create-x.yaml", self.task(task="create_x", status=status, **extra), "task")
                self.assertEqual(self.errors(findings), [])

    def test_invalid_task_statuses_are_rejected(self):
        for status in ("DONE", "PLANNED", "TODO", "IN-PROGRESS", "CANCELED", "cancelled", "Completed", "pending", "planned", "VALIDATION", "blocked"):
            with self.subTest(status=status):
                findings = self.run_validator("t/tasks/01-create-x.yaml", self.task(task="create_x", status=status), "task")
                errs = self.errors(findings, "status")
                self.assertEqual(len(errs), 1)
                self.assertIn(repr(status), errs[0].message)
                self.assertIn("PENDING, IN_PROGRESS, COMPLETED, BLOCKED, CANCELLED", errs[0].message)

    def test_missing_status_is_error(self):
        data = self.task(task="create_x")
        del data["status"]
        findings = self.run_validator("t/tasks/01-create-x.yaml", data, "task")
        self.assertTrue(self.errors(findings, "status"))


class ChangeAndFeatureStatusTests(SpecTestCase):
    def test_change_lowercase_statuses_valid(self):
        for status in ("planned", "in-progress", "blocked", "validation", "completed", "cancelled"):
            with self.subTest(status=status):
                data = load_example("change")
                data["status"] = status
                if status == "blocked":
                    data["blocked_by"] = BLOCKED_BY
                self.assertEqual(self.errors(self.run_validator("c/change.yaml", data, "change")), [])

    def test_change_uppercase_status_invalid(self):
        for status in ("PLANNED", "COMPLETED", "in_progress", "Completed", "BLOCKED", "DONE", "VALIDATION", "in-validation", "validating"):
            with self.subTest(status=status):
                data = load_example("change")
                data["status"] = status
                self.assertEqual(len(self.errors(self.run_validator("c/change.yaml", data, "change"), "status")), 1)

    def test_casing_hint_mentions_exact_value(self):
        data = load_example("change")
        data["status"] = "in_progress"
        err = self.errors(self.run_validator("c/change.yaml", data, "change"), "status")[0]
        self.assertIn("'in-progress'", err.message)

    def test_feature_status_enum(self):
        data = load_example("feature")
        self.assertEqual(self.errors(self.run_validator("f/feature.yaml", data, "feature")), [])
        data["status"] = "PLANNED"
        self.assertEqual(len(self.errors(self.run_validator("f/feature.yaml", data, "feature"), "status")), 1)

    def test_feature_has_no_blocked_or_validation(self):
        for status in ("blocked", "validation"):
            with self.subTest(status=status):
                data = load_example("feature")
                data["status"] = status
                self.assertEqual(len(self.errors(self.run_validator("f/feature.yaml", data, "feature"), "status")), 1)

    def test_feature_without_status_is_valid(self):
        data = load_example("feature")
        data.pop("status", None)
        self.assertEqual(self.errors(self.run_validator("f/feature.yaml", data, "feature")), [])

    def test_dependency_feature_status_is_enum(self):
        data = load_example("change")
        data["dependencies"]["features"][0]["status"] = "done"
        errs = self.errors(self.run_validator("c/change.yaml", data, "change"))
        self.assertEqual([e.field for e in errs], ["dependencies.features[0].status"])
        data["dependencies"]["features"][0]["status"] = "in-progress"
        self.assertEqual(self.errors(self.run_validator("c/change.yaml", data, "change")), [])
        data["dependencies"]["features"][0]["status"] = "COMPLETED"
        self.assertEqual(len(self.errors(self.run_validator("c/change.yaml", data, "change"))), 1)

    def test_technical_with_status_warns(self):
        data = load_example("technical")
        data["status"] = "PENDING"
        findings = self.run_validator("f/technical.yaml", data, "technical")
        self.assertTrue(self.warnings(findings, "status"))


class SchemaVocabularyTests(SpecTestCase):
    """El schema es la fuente de verdad; el doc canonico debe coincidir con el."""

    def test_schema_status_values_match_canonical_vocabulary(self):
        expected = {
            "task": ["PENDING", "IN_PROGRESS", "COMPLETED", "BLOCKED", "CANCELLED"],
            "change": ["planned", "in-progress", "blocked", "validation", "completed", "cancelled"],
            "feature": ["planned", "in-progress", "completed", "cancelled"],
        }
        for spec_type, values in expected.items():
            with self.subTest(spec_type=spec_type):
                self.assertEqual(vs.allowed_values(self.schemas[spec_type]["status"]), values)
        self.assertNotIn("status", self.schemas["technical"])
        dep = self.schemas["change"]["dependencies"]["campos"]["features"]["campos_por_item"]["status"]
        self.assertEqual(vs.allowed_values(dep), expected["feature"])

    def test_doc_lists_every_value(self):
        doc = (SCHEMAS_DIR / "status-vocabulary.md").read_text(encoding="utf-8")
        for value in (
            "PENDING", "IN_PROGRESS", "COMPLETED", "BLOCKED", "CANCELLED",
            "planned", "in-progress", "blocked", "validation", "completed", "cancelled", "blocked_by",
        ):
            self.assertIn(f"`{value}`", doc)

    def test_blocked_by_dependency_types_match_in_both_schemas(self):
        for spec_type in ("change", "task"):
            with self.subTest(spec_type=spec_type):
                block = self.schemas[spec_type]["blocked_by"]
                item = block["campos"]["depends_on"]["campos_por_item"]
                self.assertEqual(vs.allowed_values(item["type"]), ["change", "feature", "task", "external"])
                self.assertFalse(vs.is_required(block))

    def test_level_enum_with_description_format(self):
        self.assertEqual(vs.allowed_values(self.schemas["task"]["level"]), ["L1", "L2", "L3", "L4", "L5"])
        findings = self.run_validator("t/tasks/01-create-x.yaml", self.task(task="create_x", level="L9"), "task")
        self.assertEqual(len(self.errors(findings, "level")), 1)


class BlockedByTests(SpecTestCase):
    """`blocked_by`: obligatorio con blocked/BLOCKED y prohibido con cualquier otro estado."""

    def change(self, status, **overrides):
        data = load_example("change")
        data["status"] = status
        data.update(overrides)
        return self.run_validator("c/change.yaml", data, "change")

    def blocked_task(self, **overrides):
        data = self.task(task="create_x", status="BLOCKED")
        data.update(overrides)
        return self.run_validator("t/tasks/01-create-x.yaml", data, "task")

    def test_blocked_change_with_blocked_by_passes(self):
        self.assertEqual(self.errors(self.change("blocked", blocked_by=BLOCKED_BY)), [])

    def test_blocked_change_without_blocked_by_fails(self):
        errs = self.errors(self.change("blocked"))
        self.assertEqual([e.field for e in errs], ["blocked_by"])
        self.assertIn("obligatorio cuando status es blocked", errs[0].message)

    def test_blocked_by_on_non_blocked_change_fails(self):
        for status in ("planned", "in-progress", "validation", "completed", "cancelled"):
            with self.subTest(status=status):
                errs = self.errors(self.change(status, blocked_by=BLOCKED_BY))
                self.assertEqual([e.field for e in errs], ["blocked_by"])
                self.assertIn("solo se permite con status blocked", errs[0].message)

    def test_validation_change_is_accepted(self):
        findings = self.change("validation")
        self.assertEqual(self.errors(findings), [])

    def test_blocked_task_without_blocked_by_fails(self):
        data = self.task(task="create_x", status="BLOCKED")
        data.pop("blocked_by", None)
        errs = self.errors(self.run_validator("t/tasks/01-create-x.yaml", data, "task"))
        self.assertEqual([e.field for e in errs], ["blocked_by"])
        self.assertIn("obligatorio cuando status es BLOCKED", errs[0].message)

    def test_blocked_task_with_blocked_by_passes(self):
        self.assertEqual(self.errors(self.blocked_task(blocked_by=BLOCKED_BY)), [])

    def test_blocked_by_on_non_blocked_task_fails(self):
        for status in ("PENDING", "IN_PROGRESS", "COMPLETED", "CANCELLED"):
            with self.subTest(status=status):
                data = self.task(task="create_x", status=status, blocked_by=BLOCKED_BY)
                errs = self.errors(self.run_validator("t/tasks/01-create-x.yaml", data, "task"))
                self.assertEqual([e.field for e in errs], ["blocked_by"])

    def test_invalid_depends_on_type_fails(self):
        block = dict(BLOCKED_BY, depends_on=[{"type": "team", "ref": "datos"}])
        for findings in (self.change("blocked", blocked_by=block), self.blocked_task(blocked_by=block)):
            errs = self.errors(findings)
            self.assertEqual([e.field for e in errs], ["blocked_by.depends_on[0].type"])
            self.assertIn("change, feature, task, external", errs[0].message)

    def test_all_dependency_types_pass(self):
        deps = [
            {"type": "change", "ref": "analytics_chat/v2-report-api"},
            {"type": "feature", "ref": "analytics_chat"},
            {"type": "task", "ref": "analytics_chat/v2-report-api/create_report_endpoint"},
            {"type": "external", "ref": "Acceso al DWH de produccion", "note": "Pedido al equipo de datos"},
        ]
        self.assertEqual(self.errors(self.change("blocked", blocked_by=dict(BLOCKED_BY, depends_on=deps))), [])

    def test_missing_or_empty_parts_fail(self):
        cases = {
            "blocked_by.reason": dict(BLOCKED_BY, reason="  "),
            "blocked_by.depends_on": dict(BLOCKED_BY, depends_on=[]),
            "blocked_by.since": {k: v for k, v in BLOCKED_BY.items() if k != "since"},
            "blocked_by.depends_on[0].ref": dict(BLOCKED_BY, depends_on=[{"type": "external"}]),
        }
        for field, block in cases.items():
            with self.subTest(field=field):
                errs = self.errors(self.change("blocked", blocked_by=block))
                self.assertEqual([e.field for e in errs], [field])

    def test_since_must_be_a_date(self):
        for since, expected in (("20-12-2026", 1), ("2026-13-01", 1), ("2026-12-20", 0)):
            with self.subTest(since=since):
                errs = self.errors(self.change("blocked", blocked_by=dict(BLOCKED_BY, since=since)), "blocked_by.since")
                self.assertEqual(len(errs), expected)

    def test_unquoted_yaml_date_is_accepted(self):
        path = self.tmp / "c" / "change.yaml"
        path.parent.mkdir(parents=True)
        data = load_example("change")
        data["status"] = "blocked"
        text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
        text += "blocked_by:\n  reason: Falta acceso\n  since: 2026-12-20\n  depends_on:\n    - type: external\n      ref: Acceso\n"
        path.write_text(text, encoding="utf-8")
        self.assertEqual(self.errors(vs.validate_file(path, "change", self.schemas)), [])

    def test_core_profile_reports_without_blocking(self):
        path = self.write("f/changes/v1/tasks/01-create-x.yaml", self.task(task="create_x", status="BLOCKED"))
        findings, _ = vs.validate_paths([str(path)], SCHEMAS_DIR, "core")
        self.assertEqual(self.errors(findings), [])
        self.assertTrue(any(f.field == "blocked_by" and f.message.startswith("(no bloquea)") for f in findings))
        full, _ = vs.validate_paths([str(path)], SCHEMAS_DIR)
        self.assertEqual([f.field for f in self.errors(full)], ["blocked_by"])


class TaskLengthTests(SpecTestCase):
    def task_findings(self, length):
        name = "a" * length
        return self.run_validator(f"t/tasks/01-{name}.yaml", self.task(task=name), "task")

    def test_47_chars_ok(self):
        findings = self.task_findings(47)
        self.assertEqual(self.errors(findings, "task"), [])
        self.assertEqual(self.warnings(findings, "task"), [])

    def test_48_chars_warns(self):
        findings = self.task_findings(48)
        self.assertEqual(self.errors(findings, "task"), [])
        self.assertEqual(len(self.warnings(findings, "task")), 1)
        self.assertIn("48", self.warnings(findings, "task")[0].message)

    def test_100_chars_warns_only(self):
        findings = self.task_findings(100)
        self.assertEqual(self.errors(findings, "task"), [])
        self.assertTrue(self.warnings(findings, "task"))

    def test_101_chars_error(self):
        findings = self.task_findings(101)
        self.assertEqual(len(self.errors(findings, "task")), 1)
        self.assertIn("101", self.errors(findings, "task")[0].message)

    def test_51_chars_is_not_error_anymore(self):
        # el caso que abortaba el sync con el limite antiguo de 50
        self.assertEqual(self.errors(self.task_findings(51), "task"), [])


class TaskFilenameTests(SpecTestCase):
    def names(self, filename, task="create_x"):
        return self.run_validator(f"t/tasks/{filename}", self.task(task=task), "task")

    def test_valid_filename(self):
        self.assertEqual(self.errors(self.names("01-create-x.yaml")), [])

    def test_bad_filenames_are_errors(self):
        for name in ("1-create-x.yaml", "001-create-x.yaml", "01_create_x.yaml", "01-Create-X.yaml", "create-x.yaml", "01-create-x.yml"):
            with self.subTest(name=name):
                self.assertTrue(self.errors(self.names(name), "nombre de archivo"))

    def test_filename_over_50_chars_error(self):
        name = "01-" + "a" * 48 + ".yaml"  # 51 sin extension
        self.assertTrue(self.errors(self.names(name), "nombre de archivo"))
        name = "01-" + "a" * 47 + ".yaml"  # 50 sin extension
        self.assertEqual(self.errors(self.names(name), "nombre de archivo"), [])

    def test_legacy_snake_filename_is_warning_under_docs_features(self):
        findings = self.run_validator("docs/features/x/tasks/01_create_x.yaml", self.task(task="create_x"), "task")
        self.assertEqual(self.errors(findings), [])
        self.assertTrue(self.warnings(findings, "nombre de archivo"))

    def test_legacy_free_phase_and_structure_do_not_error(self):
        data = self.task(task="create_x", phase=1)
        del data["acceptance"]
        findings = self.run_validator("docs/features/x/tasks/01_create_x.yaml", data, "task")
        self.assertEqual(self.errors(findings), [])

    def test_legacy_enum_violation_still_error(self):
        findings = self.run_validator("docs/features/x/tasks/01_create_x.yaml", self.task(task="create_x", status="DONE"), "task")
        self.assertEqual(len(self.errors(findings, "status")), 1)

    def test_depends_on_unknown_is_warning(self):
        path = self.write("t/tasks/01-create-x.yaml", self.task(task="create_x", depends_on=["ghost"]))
        findings = vs.validate_file(path, "task", self.schemas, sibling_tasks={"create_x"})
        self.assertTrue(self.warnings(findings, "depends_on"))


class PatternTests(SpecTestCase):
    def validate_task(self, **overrides):
        return self.run_validator("t/tasks/01-create-x.yaml", self.task(task="create_x", **overrides), "task")

    def test_schema_declares_patterns(self):
        task_schema = self.schemas["task"]
        self.assertEqual(task_schema["assigned_subagent"]["patron"], "^[a-z0-9-]+:[a-z0-9-]+$")
        self.assertEqual(task_schema["assigned_skills"]["items"]["patron"], "^[a-z0-9-]+:[a-z0-9-]+$")

    def test_valid_subagent_and_skills(self):
        findings = self.validate_task(
            assigned_subagent="python-development:backend-py",
            assigned_skills=["general:github-workflow", "python-development:backend-py-alembic"],
        )
        self.assertEqual(self.errors(findings), [])
        self.assertEqual(self.warnings(findings), [])

    def test_subagent_without_plugin_is_error(self):
        errors = self.errors(self.validate_task(assigned_subagent="backend-py"), "assigned_subagent")
        self.assertEqual(len(errors), 1)
        self.assertIn("'backend-py' no cumple el formato plugin:agent", errors[0].message)

    def test_invalid_subagent_values(self):
        for value in ("Python-Development:backend-py", "python-development:backend-py ", "a:b:c", "a :b", ":b", "a:"):
            with self.subTest(value=value):
                self.assertEqual(len(self.errors(self.validate_task(assigned_subagent=value), "assigned_subagent")), 1)

    def test_skill_without_plugin_is_error(self):
        findings = self.validate_task(assigned_skills=["general:github-workflow", "github-workflow"])
        errors = self.errors(findings)
        self.assertEqual([e.field for e in errors], ["assigned_skills[1]"])
        self.assertIn("'github-workflow' no cumple el formato plugin:skill", errors[0].message)

    def test_skill_item_max_length(self):
        long_skill = "p:" + "s" * 149
        errors = self.errors(self.validate_task(assigned_skills=[long_skill]), "assigned_skills[0]")
        self.assertEqual(len(errors), 1)
        self.assertIn("supera el maximo de 150", errors[0].message)

    def test_skills_must_be_list(self):
        self.assertTrue(self.errors(self.validate_task(assigned_skills="general:github-workflow"), "assigned_skills"))

    def test_task_without_subagent_or_skills_passes(self):
        data = self.task(task="create_x")
        data.pop("assigned_subagent", None)
        data.pop("assigned_skills", None)
        findings = self.run_validator("t/tasks/01-create-x.yaml", data, "task")
        self.assertEqual(self.errors(findings), [])

    def test_null_skills_passes(self):
        self.assertEqual(self.errors(self.validate_task(assigned_skills=None)), [])

    def test_pattern_is_read_from_schema(self):
        schema = {"tipo": "string", "patron": "^x+$", "formato": "solo x"}
        out = []
        vs.check_field("xy", schema, "f.yaml", "campo", out)
        self.assertEqual(len(out), 1)
        self.assertIn("'xy' no cumple el formato solo x", out[0].message)
        out = []
        vs.check_field(["xx", "y"], {"tipo": "lista de strings", "items": schema}, "f.yaml", "lista", out)
        self.assertEqual([f.field for f in out], ["lista[1]"])


class StructureTests(SpecTestCase):
    def test_examples_pass_without_errors(self):
        for spec_type in vs.SPEC_TYPES:
            with self.subTest(spec_type=spec_type):
                path = SCHEMAS_DIR / f"{spec_type}.example.yaml"
                findings = vs.validate_file(path, spec_type, self.schemas)
                self.assertEqual(self.errors(findings), [])

    def test_missing_required_field(self):
        data = load_example("change")
        del data["title"]
        self.assertTrue(self.errors(self.run_validator("c/change.yaml", data, "change"), "title"))

    def test_wrong_type(self):
        data = load_example("change")
        data["affected_repos"] = "warehouse-api"
        self.assertTrue(self.errors(self.run_validator("c/change.yaml", data, "change"), "affected_repos"))

    def test_max_length_title(self):
        data = load_example("change")
        data["title"] = "x" * 101
        self.assertTrue(self.errors(self.run_validator("c/change.yaml", data, "change"), "title"))

    def test_invalid_yaml(self):
        path = self.tmp / "c" / "change.yaml"
        path.parent.mkdir()
        path.write_text("a: [unclosed\n", encoding="utf-8")
        findings = vs.validate_file(path, "change", self.schemas)
        self.assertEqual(len(self.errors(findings)), 1)

    def test_detect_type(self):
        self.assertEqual(vs.detect_type(Path("x/feature.yaml")), "feature")
        self.assertEqual(vs.detect_type(Path("x/tasks/01-a.yaml")), "task")
        self.assertEqual(vs.detect_type(Path("x/task.example.yaml")), "task")
        self.assertIsNone(vs.detect_type(Path("x/task.schema.yaml")))
        self.assertIsNone(vs.detect_type(Path("x/product.yaml")))


class CliTests(SpecTestCase):
    def test_exit_code(self):
        self.write("ok/tasks/01-create-x.yaml", self.task(task="create_x"))
        self.write("bad/tasks/01-create-x.yaml", self.task(task="create_x", status="DONE"))
        self.assertEqual(vs.main([str(self.tmp / "ok")]), 0)
        self.assertEqual(vs.main([str(self.tmp / "bad")]), 1)
        self.assertEqual(vs.main([str(self.tmp / "missing")]), 1)

    def test_examples_dir_exit_zero(self):
        self.assertEqual(vs.main(["--quiet", str(SCHEMAS_DIR)]), 0)


class CoreProfileTests(SpecTestCase):
    """`core` es lo que un registro exige a todo su historico."""

    def run_core(self, rel, data):
        path = self.write(rel, data)
        findings, validated = vs.validate_paths([str(path)], SCHEMAS_DIR, "core")
        self.assertEqual(validated, 1)
        return findings

    def change(self, **overrides):
        data = load_example("change")
        data.update(overrides)
        return data

    def test_examples_pass(self):
        for name, rel in (
            ("feature", "f/feature.yaml"),
            ("change", "f/changes/v1/change.yaml"),
            ("technical", "f/changes/v1/technical.yaml"),
            ("task", "f/changes/v1/tasks/01-create-thing.yaml"),
        ):
            with self.subTest(spec=name):
                self.assertEqual(self.errors(self.run_core(rel, load_example(name))), [])

    def test_invalid_change_type_and_status_fail(self):
        data = self.change(type="refactor", status="in_progress")
        errors = self.errors(self.run_core("f/changes/v1/change.yaml", data))
        self.assertEqual(sorted(f.field for f in errors), ["status", "type"])

    def test_invalid_feature_and_task_status_fail(self):
        feature = load_example("feature")
        feature["status"] = "in_progress"
        self.assertEqual(len(self.errors(self.run_core("f/feature.yaml", feature), "status")), 1)
        task = self.task(status="DONE")
        self.assertEqual(len(self.errors(self.run_core("f/tasks/01-a.yaml", task), "status")), 1)

    def test_missing_wrong_type_and_undeclared_top_level_fields_fail(self):
        data = self.change(acceptance_criteria="texto", open_items=["x"])
        del data["affected_repos"]
        errors = self.errors(self.run_core("f/changes/v1/change.yaml", data))
        self.assertEqual(sorted(f.field for f in errors), ["acceptance_criteria", "affected_repos", "open_items"])

    def test_tracking_fields_are_tolerated(self):
        task = self.task(order=1, metadata={"a": 1})
        self.assertEqual(self.errors(self.run_core("f/tasks/01-a.yaml", task)), [])

    def test_other_errors_are_reported_without_blocking(self):
        data = self.change(title="x" * 300)
        del data["metadata"]["created_at"]
        rel = "f/changes/v1/change.yaml"
        findings = self.run_core(rel, data)
        self.assertEqual(self.errors(findings), [])
        notes = [f.field for f in findings if f.message.startswith("(no bloquea)")]
        self.assertEqual(sorted(notes), ["metadata.created_at", "title"])
        full, _ = vs.validate_paths([str(self.tmp / rel)], SCHEMAS_DIR)
        self.assertEqual(sorted(f.field for f in self.errors(full)), ["metadata.created_at", "title"])

    def test_unreadable_yaml_fails_except_in_technical(self):
        for rel, expected in (("f/changes/v1/change.yaml", 1), ("f/changes/v1/technical.yaml", 0)):
            with self.subTest(spec=rel):
                path = self.write(rel, {})
                path.write_text("a: [1\n", encoding="utf-8")
                findings, _ = vs.validate_paths([str(path)], SCHEMAS_DIR, "core")
                self.assertEqual(len(self.errors(findings)), expected)
                self.assertEqual(len(findings), 1)

    def test_a_missing_path_fails(self):
        findings, _ = vs.validate_paths([str(self.tmp / "nope")], SCHEMAS_DIR, "core")
        self.assertEqual(len(self.errors(findings)), 1)


if __name__ == "__main__":
    unittest.main()
