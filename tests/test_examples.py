import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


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
