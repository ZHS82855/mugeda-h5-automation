import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from scripts.project_model import normalize_project, to_generator_spec, validate_project

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
VALID_PATH = FIXTURES / "project-valid.json"
LEGACY_PATH = FIXTURES / "project-legacy.json"


def load_json(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts" / "validate_project.py"), *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


class ProjectModelTests(unittest.TestCase):
    def setUp(self):
        self.valid = load_json(VALID_PATH)
        self.legacy = load_json(LEGACY_PATH)

    def test_valid_project_and_required_reference_errors(self):
        self.assertEqual(validate_project(self.valid), [])

        no_stage = copy.deepcopy(self.valid)
        del no_stage["stage"]
        self.assertTrue(any("width" in e or "宽" in e for e in validate_project(no_stage)))

        duplicate_names = copy.deepcopy(self.valid)
        duplicate = copy.deepcopy(duplicate_names["elements"][0])
        duplicate["id"] = "another-id"
        duplicate_names["elements"].append(duplicate)
        self.assertTrue(any(
            "unique" in e or "唯一" in e or "重复" in e
            for e in validate_project(duplicate_names)
        ))

        missing_asset_ref = copy.deepcopy(self.valid)
        missing_asset_ref["elements"][0]["assetId"] = "missing"
        self.assertTrue(any(
            "assetId" in e or "资产" in e for e in validate_project(missing_asset_ref)
        ))

        missing_interaction_target = copy.deepcopy(self.valid)
        missing_interaction_target["interactions"] = [{
            "elementId": "missing",
            "event": "click",
            "actions": [{"type": "show", "elementId": "star-element"}],
        }]
        self.assertTrue(any(
            "elementId" in e or "元素" in e
            for e in validate_project(missing_interaction_target)
        ))

    def test_legacy_normalization_is_non_mutating_and_round_trips_drawing(self):
        original = copy.deepcopy(self.legacy)
        normalized = normalize_project(self.legacy)
        self.assertEqual(self.legacy, original)
        self.assertEqual(normalized["schemaVersion"], "1.0")
        self.assertEqual(normalized["project"], {
            "name": "Legacy fixture", "goal": "", "editUrl": None,
        })
        self.assertEqual(normalized["stage"]["width"], 520)
        self.assertEqual(normalized["stage"]["height"], 300)
        self.assertEqual(normalized["elements"][0]["id"], "element-1")
        self.assertEqual(normalized["elements"][0]["layout"]["left"], 7)
        self.assertEqual(normalized["elements"][0]["layout"]["top"], 9)
        self.assertEqual(normalized["acceptance"], [
            {"type": "objectExists", "elementId": "element-1"},
        ])
        self.assertEqual(validate_project(normalized), [])

        generated = to_generator_spec(normalized)
        element = generated["elements"][0]
        for key in ("shape", "type", "fill", "stroke", "strokeWidth", "opacity", "rx", "flip"):
            self.assertEqual(element[key], self.legacy["elements"][0][key])
        self.assertEqual((element["x"], element["y"], element["w"], element["h"], element["z"]),
                         (7, 9, 64, 60, 3))

    def test_canonical_conversion_restores_generator_fields_without_mutation(self):
        original = copy.deepcopy(self.valid)
        normalized = normalize_project(self.valid)
        self.assertIsNot(normalized, self.valid)
        self.assertEqual(normalized, original)
        generated = to_generator_spec(self.valid)
        self.assertEqual(self.valid, original)
        self.assertEqual(validate_project(self.valid), [])
        self.assertEqual(self.valid, original)
        self.assertEqual(generated["project"], "Canonical fixture")
        self.assertEqual(generated["stage"], {"w": 320, "h": 480, "bg": "#FFFFFF"})
        self.assertEqual(generated["fps"], 12)
        self.assertEqual(generated["elements"][0]["name"], "star-icon")
        self.assertEqual(generated["elements"][0]["shape"], "star")
        self.assertEqual(generated["elements"][0]["strokeWidth"], 2)
        self.assertEqual(generated["elements"][0]["opacity"], 0.9)

    def test_legacy_generator_retains_build_defaults(self):
        legacy = {"elements": [{"name": "box", "type": "rect"}]}
        generated = to_generator_spec(legacy)
        self.assertEqual(generated["stage"], {"w": 520, "h": 300, "bg": "#FFFFFF"})
        self.assertEqual(generated["elements"][0]["w"], 520)
        self.assertEqual(generated["elements"][0]["h"], 300)
        self.assertEqual(generated["elements"][0]["x"], 0)
        self.assertEqual(generated["elements"][0]["y"], 0)

    def test_boolean_non_finite_and_nonpositive_geometry_are_rejected(self):
        cases = [
            (("stage", "width"), True, "width"),
            (("stage", "height"), 0, "height"),
            (("elements", 0, "layout", "left"), False, "left"),
            (("elements", 0, "layout", "top"), math.inf, "top"),
            (("elements", 0, "layout", "width"), math.nan, "width"),
            (("elements", 0, "layout", "height"), -1, "height"),
            (("elements", 0, "layout", "rotate"), math.inf, "rotate"),
        ]
        for path, value, label in cases:
            with self.subTest(path=path, value=value):
                data = copy.deepcopy(self.valid)
                target = data
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                errors = validate_project(data)
                self.assertTrue(any(label in error for error in errors), errors)

    def test_schema_major_and_structural_errors_are_deterministic(self):
        unsupported = copy.deepcopy(self.valid)
        unsupported["schemaVersion"] = "2.0"
        first = validate_project(unsupported)
        self.assertTrue(any("schemaVersion" in error for error in first))
        self.assertEqual(first, validate_project(unsupported))

        malformed = {
            "schemaVersion": "1.0",
            "stage": [],
            "assets": {},
            "elements": [None],
            "interactions": {},
            "acceptance": [None],
        }
        self.assertEqual(validate_project(malformed), validate_project(malformed))
        self.assertGreaterEqual(len(validate_project(malformed)), 5)

    def test_external_assets_resolve_references(self):
        data = copy.deepcopy(self.valid)
        data["assets"] = []
        data["assetManifest"] = "assets.json"
        self.assertEqual(validate_project(data, [{"id": "star"}]), [])
        self.assertTrue(any(
            "assetId" in error for error in validate_project(data, [])
        ))

    def test_all_declared_actions_and_acceptance_types(self):
        actions = (
            "setProperty", "move", "gotoAndPlay", "gotoAndPause", "gotoPage",
            "nextPage", "prevPage", "show", "hide", "toggle", "playMedia",
            "pauseMedia", "customScript",
        )
        for action_type in actions:
            with self.subTest(action=action_type):
                data = copy.deepcopy(self.valid)
                action = {"type": action_type, "elementId": "star-element"}
                if action_type == "customScript":
                    action["path"] = "scripts/reviewed.js"
                data["interactions"] = [{
                    "elementId": "star-element", "event": "click", "actions": [action],
                }]
                self.assertEqual(validate_project(data), [])

        data = copy.deepcopy(self.valid)
        data["interactions"] = [{
            "elementId": "star-element", "event": "click",
            "actions": [{"type": "unknownAction"}],
        }]
        self.assertTrue(any("action" in e or "动作" in e for e in validate_project(data)))

        acceptance_types = (
            "objectExists", "propertyEquals", "layoutEquals",
            "interactionChangesProperty", "persistedAfterReload",
        )
        for acceptance_type in acceptance_types:
            with self.subTest(acceptance=acceptance_type):
                data = copy.deepcopy(self.valid)
                data["acceptance"] = [{"type": acceptance_type, "elementId": "star-element"}]
                self.assertEqual(validate_project(data), [])
        data = copy.deepcopy(self.valid)
        data["acceptance"] = [{"type": "unknownCheck", "elementId": "star-element"}]
        self.assertTrue(any("acceptance" in e or "验收" in e for e in validate_project(data)))

    def test_nested_json_type_errors_and_huge_integers_are_deterministic(self):
        cases = []
        for value in ([], {}, 7):
            for field in ("type", "elementId", "name"):
                data = copy.deepcopy(self.valid)
                data["acceptance"][0][field] = value
                cases.append((f"acceptance.{field}", data))

            data = copy.deepcopy(self.valid)
            data["elements"][0]["type"] = value
            cases.append(("element.type", data))

            data = copy.deepcopy(self.valid)
            data["interactions"] = [{
                "elementId": "star-element", "event": "click",
                "actions": [{"type": value, "elementId": "star-element"}],
            }]
            cases.append(("action.type", data))

            legacy = {
                "stage": {"w": 10, "h": 10},
                "elements": [{"name": "bad", "type": value, "w": 2, "h": 2}],
            }
            with self.subTest(case="legacy element.type", value=type(value).__name__):
                errors = validate_project(legacy)
                self.assertIsInstance(errors, list)
                self.assertTrue(all(isinstance(error, str) for error in errors))
                self.assertEqual(errors, validate_project(legacy))

        for field_path in (
            ("stage", "width"),
            ("elements", 0, "layout", "left"),
            ("elements", 0, "layout", "width"),
            ("elements", 0, "zIndex"),
        ):
            data = copy.deepcopy(self.valid)
            target = data
            for key in field_path[:-1]:
                target = target[key]
            target[field_path[-1]] = 10 ** 1000
            cases.append(("huge " + ".".join(map(str, field_path)), data))

        for label, data in cases:
            with self.subTest(case=label):
                errors = validate_project(data)
                self.assertIsInstance(errors, list)
                self.assertTrue(errors)
                self.assertTrue(all(isinstance(error, str) for error in errors))
                self.assertEqual(errors, validate_project(data))

    def test_custom_script_requires_a_safe_relative_path(self):
        for path in (
            None, "", "/absolute/script.js", "../outside.js",
            "\\outside\\script.js", "/outside/script.js",
            "C:\\outside\\script.js", "C:outside\\script.js",
            "\\\\server\\share\\script.js",
        ):
            with self.subTest(path=path):
                data = copy.deepcopy(self.valid)
                action = {"type": "customScript"}
                if path is not None:
                    action["path"] = path
                data["interactions"] = [{
                    "elementId": "star-element", "event": "click", "actions": [action],
                }]
                self.assertTrue(any(
                    "customScript" in e or "path" in e for e in validate_project(data)
                ))


class ValidateProjectCliTests(unittest.TestCase):
    def test_json_report_and_text_success(self):
        result = run_cli(VALID_PATH, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["summary"], {
            "elements": 1, "assets": 1, "interactions": 0, "acceptance": 1,
        })
        self.assertEqual(report["path"], str(VALID_PATH))
        self.assertEqual(result.stderr, "")

        text = run_cli(VALID_PATH)
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertEqual(text.stdout.strip(), "项目描述有效")

    def test_external_manifest_is_relative_to_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = load_json(VALID_PATH)
            project["assets"] = []
            project["assetManifest"] = "manifest.json"
            project_path = root / "project.json"
            project_path.write_text(json.dumps(project), encoding="utf-8")
            (root / "manifest.json").write_text(json.dumps({
                "schemaVersion": "1.0", "assets": [{"id": "star"}],
            }), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "validate_project.py"),
                 str(project_path), "--json"],
                cwd=FIXTURES,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["summary"]["assets"], 1)

    def test_asset_manifest_rejects_parent_segments_without_reading_outside(self):
        """POSIX/Windows parent segments must fail before a valid outside manifest is used."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project_root = root / "project"
            (project_root / "nested").mkdir(parents=True)
            outside = root / "shared.json"
            outside.write_text(json.dumps({
                "schemaVersion": "1.0", "assets": [{"id": "star"}],
            }), encoding="utf-8")
            for index, manifest_name in enumerate((
                "../shared.json",
                "..\\shared.json",
                "nested/../../shared.json",
                "nested\\..\\..\\shared.json",
            )):
                with self.subTest(manifest=manifest_name):
                    data = load_json(VALID_PATH)
                    data["assets"] = []
                    data["assetManifest"] = manifest_name
                    project_path = project_root / f"project-{index}.json"
                    project_path.write_text(json.dumps(data), encoding="utf-8")
                    report = self.assert_json_error_report(project_path)
                    self.assertTrue(any("assetManifest" in error for error in report["errors"]))

    def test_asset_manifest_symlink_escape_uses_resolved_containment(self):
        """A lexical in-root symlink resolving outside must fail closed on every platform."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project_root = root / "project"
            project_root.mkdir()
            outside = root / "shared.json"
            outside.write_text(json.dumps({
                "schemaVersion": "1.0", "assets": [{"id": "star"}],
            }), encoding="utf-8")
            data = load_json(VALID_PATH)
            data["assets"] = []
            data["assetManifest"] = "linked.json"
            project_path = project_root / "project.json"
            project_path.write_text(json.dumps(data), encoding="utf-8")
            link = project_root / "linked.json"
            try:
                link.symlink_to(outside)
            except (OSError, NotImplementedError):
                # Windows may deny symlink creation. Simulate only the resolved boundary.
                from scripts.validate_project import _manifest_path
                original_resolve = Path.resolve

                def resolved_link(path, strict=False):
                    if path == link:
                        return outside
                    return original_resolve(path, strict=strict)

                with mock.patch("scripts.validate_project.Path.resolve", new=resolved_link):
                    with self.assertRaisesRegex(ValueError, "assetManifest"):
                        _manifest_path(project_path, "linked.json")
            else:
                report = self.assert_json_error_report(project_path)
                self.assertTrue(any("assetManifest" in error for error in report["errors"]))

    def test_asset_manifest_allows_a_legal_subdirectory(self):
        """Containment checks must not reject an ordinary manifest below the project root."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manifests").mkdir()
            data = load_json(VALID_PATH)
            data["assets"] = []
            data["assetManifest"] = "manifests/assets.json"
            project_path = root / "project.json"
            project_path.write_text(json.dumps(data), encoding="utf-8")
            (root / "manifests" / "assets.json").write_text(json.dumps({
                "schemaVersion": "1.0", "assets": [{"id": "star"}],
            }), encoding="utf-8")
            result = run_cli(project_path, "--json")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIs(json.loads(result.stdout)["ok"], True)

    def test_validation_io_and_usage_exit_codes_always_emit_json_when_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            invalid = root / "invalid.json"
            data = load_json(VALID_PATH)
            del data["stage"]
            invalid.write_text(json.dumps(data), encoding="utf-8")
            malformed = root / "malformed.json"
            malformed.write_text("{not json", encoding="utf-8")
            empty = root / "empty.json"
            empty.write_text("{}", encoding="utf-8")
            missing_manifest_project = root / "missing-manifest-project.json"
            data = load_json(VALID_PATH)
            data["assetManifest"] = "missing.json"
            missing_manifest_project.write_text(json.dumps(data), encoding="utf-8")
            bad_manifest_project = root / "bad-manifest-project.json"
            data["assetManifest"] = "bad.json"
            bad_manifest_project.write_text(json.dumps(data), encoding="utf-8")
            (root / "bad.json").write_text("{bad", encoding="utf-8")

            cases = [
                invalid,
                malformed,
                empty,
                root / "does-not-exist.json",
                missing_manifest_project,
                bad_manifest_project,
            ]
            for path in cases:
                with self.subTest(path=path.name):
                    result = run_cli(path, "--json")
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    report = json.loads(result.stdout)
                    self.assertFalse(report["ok"])
                    self.assertTrue(report["errors"])
                    self.assertEqual(report["path"], str(path))

        usage = run_cli()
        self.assertEqual(usage.returncode, 2)

    def test_json_usage_errors_are_single_json_reports(self):
        """Argparse usage failures must not bypass an explicitly requested JSON contract."""
        cases = (
            ("missing project", ("--json",)),
            ("unknown after JSON", ("--json", "--unknown")),
            ("unknown before JSON", ("--unknown", "--json")),
            ("unknown after project", (str(VALID_PATH), "--json", "--unknown")),
            ("unknown before project", ("--unknown", str(VALID_PATH), "--json")),
        )
        for label, arguments in cases:
            with self.subTest(case=label):
                result = run_cli(*arguments)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertNotIn("Traceback", result.stdout)
                try:
                    report = json.loads(result.stdout)
                except json.JSONDecodeError as exc:
                    self.fail(f"usage stdout is not exactly one JSON report: {exc}")
                self.assertIs(report["ok"], False)
                self.assertTrue(report["errors"])
                self.assertTrue(all(isinstance(error, str) and error for error in report["errors"]))
                self.assertTrue(any("usage:" in error for error in report["errors"]), report)

    def test_text_usage_and_help_behavior_is_preserved(self):
        """The JSON usage fix must not hide normal help or text-mode diagnostics."""
        for arguments in ((), ("--unknown",)):
            with self.subTest(arguments=arguments):
                result = run_cli(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("usage:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        help_result = run_cli("--help")
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("usage:", help_result.stdout)
        self.assertIn("--json", help_result.stdout)
        self.assertEqual(help_result.stderr, "")

    def assert_json_error_report(self, path, require_relative=False):
        result = run_cli(path, "--json")
        try:
            report = json.loads(result.stdout)
        except (TypeError, json.JSONDecodeError) as exc:
            self.fail(
                f"CLI stdout is not one JSON report: {exc}; "
                f"stdout={result.stdout!r}; stderr={result.stderr!r}"
            )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertFalse(report["ok"])
        self.assertTrue(report["errors"])
        self.assertEqual(report["path"], str(path))
        if require_relative:
            self.assertTrue(any("相对" in error for error in report["errors"]), report)
        return report

    def test_invalid_json_values_always_emit_json_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = []

            data = load_json(VALID_PATH)
            data["elements"][0]["type"] = []
            cases.append(("element-type-list", data))

            data = load_json(VALID_PATH)
            data["interactions"] = [{
                "elementId": "star-element", "event": "click",
                "actions": [{"type": {}, "elementId": "star-element"}],
            }]
            cases.append(("action-type-dict", data))

            data = load_json(VALID_PATH)
            data["acceptance"][0]["elementId"] = []
            cases.append(("acceptance-target-list", data))

            data = load_json(VALID_PATH)
            data["stage"]["width"] = 10 ** 1000
            cases.append(("huge-integer", data))

            for name, data in cases:
                with self.subTest(case=name):
                    path = root / f"{name}.json"
                    path.write_text(json.dumps(data), encoding="utf-8")
                    self.assert_json_error_report(path)

    def test_windows_rooted_paths_emit_json_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = []
            for index, script_path in enumerate(("\\outside\\script.js", "/outside/script.js")):
                data = load_json(VALID_PATH)
                data["interactions"] = [{
                    "elementId": "star-element", "event": "click",
                    "actions": [{"type": "customScript", "path": script_path}],
                }]
                cases.append((f"custom-rooted-{index}", data))
            for index, manifest_path in enumerate((
                "\\outside.json", "/outside.json", "C:\\outside.json",
                "C:outside.json", "\\\\server\\share\\outside.json",
            )):
                data = load_json(VALID_PATH)
                data["assetManifest"] = manifest_path
                cases.append((f"manifest-rooted-{index}", data))

            for name, data in cases:
                with self.subTest(case=name):
                    path = root / f"{name}.json"
                    path.write_text(json.dumps(data), encoding="utf-8")
                    self.assert_json_error_report(path, require_relative=True)

    def test_shipped_example_and_audited_manifest_validate(self):
        result = run_cli(ROOT / "assets" / "project.example.json", "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(json.loads(result.stdout)["ok"])
        manifest = load_json(ROOT / "assets" / "asset-manifest.example.json")
        self.assertEqual(manifest["schemaVersion"], "1.0")
        self.assertEqual(len(manifest["assets"]), 1)
        self.assertEqual(manifest["assets"][0]["id"], "star")

    def test_make_h5_canonical_cli_emits_parseable_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "make_h5.py"),
                 str(VALID_PATH), "-o", tmp],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            svg_paths = list(Path(tmp).rglob("*.svg"))
            self.assertTrue(svg_paths)
            for path in svg_paths:
                ET.parse(path)


if __name__ == "__main__":
    unittest.main()
