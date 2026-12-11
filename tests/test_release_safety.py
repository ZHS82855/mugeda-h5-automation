"""Release-plan and byte-for-byte asset safety regressions."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "superpowers" / "plans" / "2026-12-10-mugeda-h5-automation.md"
STAR_SHA256 = "c69a6f1bf1ff10faa12d350d240e169ac9f92e521eb2810058ea37ed5507d802"
STAR_CASES = (
    ("assets/asset-manifest.example.json", "assets/example-assets/star.svg"),
    ("examples/interactive-card/assets.json", "examples/interactive-card/assets/star.svg"),
)


def run_auditor(manifest):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "audit_assets.py"), str(ROOT / manifest), "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def checkout_status():
    return subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout


class ReleaseSafetyTests(unittest.TestCase):
    def test_public_release_uses_regenerated_root_and_explicit_refspec(self):
        """Publishing internal history or comparing the wrong HEAD must fail."""
        text = PLAN.read_text(encoding="utf-8")
        self.assertIn(
            "git push -u origin codex/mugeda-h5-public:main",
            text,
        )
        self.assertNotIn("git push -u origin " + "main", text)
        self.assertIn("9c64bff49c95c682aa04fea110b85d4c232fa67a", text)
        self.assertIn("git rev-parse codex/mugeda-h5-public", text)
        self.assertNotIn("git rev-parse HEAD", text)

    def test_shipped_svg_manifest_hashes_match_lf_bytes(self):
        """CRLF conversion or a stale declared hash must fail on the real bytes."""
        for manifest_name, svg_name in STAR_CASES:
            with self.subTest(manifest=manifest_name):
                svg_bytes = (ROOT / svg_name).read_bytes()
                self.assertNotIn(b"\r", svg_bytes, "SVG must contain LF-only bytes")
                self.assertTrue(svg_bytes.endswith(b"\n"), "SVG must end with LF")
                actual_hash = hashlib.sha256(svg_bytes).hexdigest()
                self.assertEqual(STAR_SHA256, actual_hash)
                manifest = json.loads((ROOT / manifest_name).read_text(encoding="utf-8"))
                self.assertEqual(STAR_SHA256, manifest["assets"][0]["sha256"])

    def test_svg_policy_prevents_crlf_and_ci_fixture_rewrites(self):
        """Removing EOL policy or adding a CI fixture writer must fail release checks."""
        attributes = ROOT / ".gitattributes"
        self.assertTrue(attributes.is_file(), ".gitattributes must pin SVG line endings")
        self.assertIn("*.svg text eol=lf", attributes.read_text(encoding="utf-8"))
        workflow = (ROOT / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
        self.assertNotIn("Reproduce legacy SVG fixture bytes", workflow)
        self.assertNotIn("write_bytes(", workflow)
        self.assertNotIn("write_text(", workflow)

    def test_asset_auditors_do_not_change_checkout(self):
        """Both real auditors must pass without normalizing or rewriting the checkout."""
        before = checkout_status()
        results = [(name, run_auditor(name)) for name, _ in STAR_CASES]
        after = checkout_status()
        self.assertEqual(before, after, "asset auditors changed git status")
        for name, result in results:
            with self.subTest(manifest=name):
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertIs(json.loads(result.stdout)["ok"], True)


if __name__ == "__main__":
    unittest.main()
