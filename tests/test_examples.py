import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from scripts.project_model import normalize_project


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
EXAMPLE_NAMES = ("interactive-card", "two-car-collision")


def run_command(*args):
    return subprocess.run(
        list(map(str, args)),
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def generated_svgs(output_dir):
    paths = sorted(output_dir.rglob("*.svg"))
    for path in paths:
        ET.parse(path)
    return {
        path.relative_to(output_dir).as_posix(): path.read_bytes()
        for path in paths
    }


def remap_legacy_references(value, element_ids):
    if isinstance(value, list):
        return [remap_legacy_references(item, element_ids) for item in value]
    if isinstance(value, dict):
        remapped = {}
        for key, item in value.items():
            if key in {"elementId", "triggerElementId"} and isinstance(item, str):
                try:
                    remapped[key] = element_ids[item]
                except KeyError as exc:
                    raise ValueError(
                        f"Unknown legacy element reference {item!r}; "
                        "expected an element-N ID from the canonical element order"
                    ) from exc
            else:
                remapped[key] = remap_legacy_references(item, element_ids)
        return remapped
    return value


class ExampleIntegrationTests(unittest.TestCase):
    def test_canonical_projects_validate(self):
        """Removing either reusable project contract must fail real validation."""
        for name in EXAMPLE_NAMES:
            with self.subTest(example=name):
                result = run_command(
                    sys.executable,
                    ROOT / "scripts" / "validate_project.py",
                    EXAMPLES / name / "project.json",
                    "--json",
                )
                report = json.loads(result.stdout)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIs(report["ok"], True, report)

    def test_two_car_legacy_project_validates(self):
        """The real validator must independently accept the shipped legacy input."""
        result = run_command(
            sys.executable,
            ROOT / "scripts" / "validate_project.py",
            EXAMPLES / "two-car-collision" / "spec.legacy.json",
            "--json",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertIs(report["ok"], True, report)
        self.assertEqual(report["summary"]["acceptance"], 6, report)

    def test_existing_asset_manifests_audit(self):
        """A missing or unauditable shipped asset must fail the manifest audit."""
        manifests = sorted(EXAMPLES.glob("*/assets.json"))
        self.assertTrue(manifests, "No example asset manifests were found")
        for manifest in manifests:
            with self.subTest(manifest=manifest.parent.name):
                result = run_command(
                    sys.executable,
                    ROOT / "scripts" / "audit_assets.py",
                    manifest,
                    "--json",
                )
                report = json.loads(result.stdout)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIs(report["ok"], True, report)

    def test_canonical_and_legacy_inputs_generate_parseable_svg(self):
        """Breaking either input adapter or emitting malformed SVG must fail."""
        inputs = (
            ("interactive-card-canonical", EXAMPLES / "interactive-card" / "project.json"),
            ("two-car-canonical", EXAMPLES / "two-car-collision" / "project.json"),
            ("two-car-legacy", EXAMPLES / "two-car-collision" / "spec.legacy.json"),
        )
        outputs = {}
        for label, spec in inputs:
            with self.subTest(input=label), tempfile.TemporaryDirectory() as temporary:
                output_dir = Path(temporary) / "output"
                result = run_command(
                    sys.executable,
                    ROOT / "scripts" / "make_h5.py",
                    spec,
                    "--out",
                    output_dir,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                outputs[label] = generated_svgs(output_dir)
                self.assertTrue(outputs[label], "Generator emitted no SVG files")

        if "two-car-canonical" in outputs and "two-car-legacy" in outputs:
            self.assertEqual(outputs["two-car-canonical"], outputs["two-car-legacy"])

    def test_two_car_legacy_preserves_canonical_semantics(self):
        """Dropping warning/layout acceptance or remapping targets must fail."""
        example_dir = EXAMPLES / "two-car-collision"
        canonical = json.loads((example_dir / "project.json").read_text(encoding="utf-8"))
        legacy = normalize_project(
            json.loads((example_dir / "spec.legacy.json").read_text(encoding="utf-8"))
        )
        element_ids = {
            f"element-{index}": element["id"]
            for index, element in enumerate(canonical["elements"], 1)
        }
        legacy = remap_legacy_references(legacy, element_ids)

        def element_contract(element):
            # pageId/pages are optional adapter differences, not generator semantics.
            return {key: value for key, value in element.items() if key != "pageId"}

        legacy_elements = []
        for index, element in enumerate(legacy["elements"], 1):
            mapped = dict(element)
            mapped["id"] = element_ids[f"element-{index}"]
            legacy_elements.append(element_contract(mapped))

        self.assertEqual(canonical["stage"], legacy["stage"])
        self.assertEqual(canonical["assets"], legacy["assets"])
        self.assertEqual(
            list(map(element_contract, canonical["elements"])),
            legacy_elements,
        )
        self.assertEqual(canonical.get("animations", []), legacy.get("animations", []))
        self.assertEqual(canonical["interactions"], legacy["interactions"])
        self.assertEqual(
            canonical["acceptance"],
            legacy["acceptance"],
            "Legacy acceptance must retain warning existence and initial layout checks",
        )

    def test_two_car_semantic_mapping_rejects_non_legacy_ids(self):
        """Canonical or unknown IDs in normalized legacy references must be rejected."""
        example_dir = EXAMPLES / "two-car-collision"
        canonical = json.loads((example_dir / "project.json").read_text(encoding="utf-8"))
        normalized = normalize_project(
            json.loads((example_dir / "spec.legacy.json").read_text(encoding="utf-8"))
        )
        element_ids = {
            f"element-{index}": element["id"]
            for index, element in enumerate(canonical["elements"], 1)
        }
        cases = (
            ("interaction canonical ID", "interactions", "car-a"),
            ("interaction unknown ID", "interactions", "missing-element"),
            ("acceptance canonical ID", "acceptance", "car-a"),
            ("acceptance unknown ID", "acceptance", "missing-element"),
        )
        for label, collection, target in cases:
            with self.subTest(case=label):
                mutated = copy.deepcopy(normalized)
                mutated[collection][0]["elementId"] = target
                with self.assertRaises(ValueError) as raised:
                    remap_legacy_references(mutated, element_ids)
                message = str(raised.exception)
                self.assertIn(repr(target), message)
                self.assertIn("expected an element-N ID", message)

    def test_example_scripts_pass_node_syntax_check(self):
        """A missing or syntactically invalid example script must fail CI locally."""
        for name in EXAMPLE_NAMES:
            with self.subTest(example=name):
                result = run_command(
                    "node", "--check", EXAMPLES / name / "stage-script.js"
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
