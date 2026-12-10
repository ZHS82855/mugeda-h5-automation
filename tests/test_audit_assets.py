import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from scripts.audit_assets import audit_manifest, read_image_size
from scripts.probe_ref import save_png

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_assets.py"


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


class AuditAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.asset_counter = 0
        self.manifest_counter = 0

    def tearDown(self):
        self.temporary_directory.cleanup()

    def make_png(self, name="asset.png"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        save_png(str(path), 3, 2, bytearray(range(24)))
        return path

    def asset_for(self, path, **changes):
        self.asset_counter += 1
        asset = {
            "id": f"asset-{self.asset_counter}",
            "kind": "image",
            "localPath": path.relative_to(self.root).as_posix(),
            "origin": "generated",
            "creator": "audit-tests",
            "license": "CC0-1.0",
        }
        if path.is_file():
            asset["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        asset.update(changes)
        return asset

    def write_manifest(self, assets, **changes):
        self.manifest_counter += 1
        data = {"schemaVersion": "1.0", "assets": assets}
        data.update(changes)
        path = self.root / f"manifest-{self.manifest_counter}.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_valid_manifest_reports_actual_hash_and_accepts_uppercase_hash(self):
        image = self.make_png()
        expected_hash = hashlib.sha256(image.read_bytes()).hexdigest()
        asset = self.asset_for(image, sha256=expected_hash.upper())

        report = audit_manifest(self.write_manifest([asset]))

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["assets"][0]["sha256"], expected_hash)

    def test_missing_empty_wrong_extension_hash_and_unsafe_paths_are_errors(self):
        missing = self.asset_for(self.root / "missing.png")
        empty_path = self.root / "empty.png"
        empty_path.write_bytes(b"")
        empty = self.asset_for(empty_path)
        wrong_extension_path = self.root / "wrong.txt"
        wrong_extension_path.write_bytes(b"not an image")
        wrong_extension = self.asset_for(wrong_extension_path)
        mismatch_path = self.make_png("mismatch.png")
        hash_mismatch = self.asset_for(mismatch_path, sha256="0" * 64)
        absolute_image = self.make_png("absolute.png")
        absolute_path = self.asset_for(
            absolute_image, localPath=str(absolute_image.resolve())
        )
        escaping_path = self.asset_for(
            self.make_png("escaping.png"), localPath="../escaping.png"
        )

        cases = {
            "missing_file": missing,
            "empty_file": empty,
            "wrong_extension": wrong_extension,
            "hash_mismatch": hash_mismatch,
            "absolute_path": absolute_path,
            "escaping_relative_path": escaping_path,
        }
        for name, asset in cases.items():
            with self.subTest(case=name):
                report = audit_manifest(self.write_manifest([asset]))
                self.assertFalse(report["ok"], report)
                self.assertTrue(report["errors"], report)

    def test_windows_and_posix_rooted_and_escaping_paths_are_rejected(self):
        image = self.make_png()
        unsafe_paths = (
            "/outside.png",
            "\\outside.png",
            "C:\\outside.png",
            "C:outside.png",
            "\\\\server\\share\\outside.png",
            "//server/share/outside.png",
            "../outside.png",
            "..\\outside.png",
            "safe/../../outside.png",
            "bad\x00name.png",
        )
        for local_path in unsafe_paths:
            with self.subTest(local_path=local_path):
                asset = self.asset_for(image, localPath=local_path)
                report = audit_manifest(self.write_manifest([asset]))
                self.assertFalse(report["ok"], report)
                self.assertTrue(
                    any("localPath" in error for error in report["errors"]), report
                )

    def test_required_fields_unique_ids_and_supported_values_are_enforced(self):
        image = self.make_png()
        valid = self.asset_for(image)
        invalid_assets = []

        invalid_assets.append(self.asset_for(image, id=""))
        invalid_assets.append(self.asset_for(image, kind="document"))
        invalid_assets.append(self.asset_for(image, origin="downloaded"))
        invalid_assets.append(self.asset_for(image, license=None))
        invalid_assets.append(self.asset_for(image, localPath=""))
        missing_license = self.asset_for(image)
        del missing_license["license"]
        invalid_assets.append(missing_license)

        for index, asset in enumerate(invalid_assets):
            with self.subTest(case=index):
                report = audit_manifest(self.write_manifest([asset]))
                self.assertFalse(report["ok"], report)

        first = self.asset_for(image, id="duplicate-id")
        second = self.asset_for(image, id="duplicate-id")
        duplicate_report = audit_manifest(self.write_manifest([first, second]))
        self.assertFalse(duplicate_report["ok"], duplicate_report)
        self.assertTrue(
            any("unique" in error.lower() or "重复" in error
                for error in duplicate_report["errors"]),
            duplicate_report,
        )
        self.assertTrue(audit_manifest(self.write_manifest([valid]))["ok"])

    def test_web_and_generated_assets_require_provenance(self):
        image = self.make_png()
        web = self.asset_for(image, origin="web")
        web.pop("creator")
        web_report = audit_manifest(self.write_manifest([web]))
        self.assertFalse(web_report["ok"], web_report)
        self.assertTrue(any("sourceUrl" in error for error in web_report["errors"]))

        web["sourceUrl"] = "https://example.com/asset.png"
        self.assertTrue(audit_manifest(self.write_manifest([web]))["ok"])

        generated = self.asset_for(image)
        del generated["creator"]
        generated_report = audit_manifest(self.write_manifest([generated]))
        self.assertFalse(generated_report["ok"], generated_report)
        self.assertTrue(
            any("creator" in error or "tool" in error
                for error in generated_report["errors"]),
            generated_report,
        )
        generated["tool"] = "offline-test-generator"
        self.assertTrue(audit_manifest(self.write_manifest([generated]))["ok"])

    def test_unknown_license_is_a_warning_not_an_error(self):
        asset = self.asset_for(self.make_png(), license="unknown")
        report = audit_manifest(self.write_manifest([asset]))

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["errors"], [])
        self.assertTrue(any(
            "license" in warning.lower() or "许可" in warning
            for warning in report["warnings"]
        ), report)

    def test_duplicate_content_is_a_warning_not_an_error(self):
        first_path = self.make_png("first.png")
        second_path = self.root / "second.png"
        second_path.write_bytes(first_path.read_bytes())
        first = self.asset_for(first_path)
        second = self.asset_for(second_path)

        report = audit_manifest(self.write_manifest([first, second]))

        self.assertTrue(report["ok"], report)
        self.assertTrue(any(
            "duplicate" in warning.lower() or "重复" in warning
            for warning in report["warnings"]
        ), report)

    def test_png_dimensions_are_reported_and_declared_dimensions_are_checked(self):
        image = self.make_png()
        asset = self.asset_for(image, width=3, height=2)
        report = audit_manifest(self.write_manifest([asset]))

        self.assertTrue(report["ok"], report)
        self.assertEqual(report["assets"][0]["width"], 3)
        self.assertEqual(report["assets"][0]["height"], 2)

        mismatch = self.asset_for(image, width=4, height=3)
        mismatch_report = audit_manifest(self.write_manifest([mismatch]))
        self.assertFalse(mismatch_report["ok"], mismatch_report)
        self.assertTrue(any("width" in error for error in mismatch_report["errors"]))
        self.assertTrue(any("height" in error for error in mismatch_report["errors"]))

    def test_gif_and_jpeg_dimensions_and_unsupported_format(self):
        gif_path = self.root / "tiny.gif"
        gif_path.write_bytes(b"GIF89a" + struct.pack("<HH", 4, 5) + b";")
        jpeg_path = self.root / "tiny.jpg"
        jpeg_path.write_bytes(bytes.fromhex(
            "FFD8 FFC0 000B 08 0006 0007 01 01 11 00 FFD9"
        ))
        svg_path = self.root / "star.svg"
        svg_path.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")

        self.assertEqual(read_image_size(gif_path), (4, 5))
        self.assertEqual(read_image_size(jpeg_path), (7, 6))
        self.assertIsNone(read_image_size(svg_path))

        for path, dimensions in ((gif_path, (4, 5)), (jpeg_path, (7, 6))):
            with self.subTest(path=path.name):
                asset = self.asset_for(path)
                report = audit_manifest(self.write_manifest([asset]))
                self.assertTrue(report["ok"], report)
                self.assertEqual(
                    (report["assets"][0]["width"], report["assets"][0]["height"]),
                    dimensions,
                )

    def test_malformed_manifests_and_io_errors_return_reports(self):
        malformed = self.root / "malformed.json"
        malformed.write_text("{not json", encoding="utf-8")
        wrong_top_level = self.root / "list.json"
        wrong_top_level.write_text("[]", encoding="utf-8")
        wrong_assets = self.root / "wrong-assets.json"
        wrong_assets.write_text(
            json.dumps({"schemaVersion": "1.0", "assets": {}}), encoding="utf-8"
        )
        wrong_entry = self.root / "wrong-entry.json"
        wrong_entry.write_text(
            json.dumps({"schemaVersion": "1.0", "assets": ["not-an-object"]}),
            encoding="utf-8",
        )
        wrong_schema = self.root / "wrong-schema.json"
        wrong_schema.write_text(
            json.dumps({"schemaVersion": "2.0", "assets": []}), encoding="utf-8"
        )
        invalid_utf8 = self.root / "invalid-utf8.json"
        invalid_utf8.write_bytes(b"\xff")
        huge_integer = self.root / "huge-integer.json"
        huge_integer.write_text(
            '{"schemaVersion":"1.0","assets":[],"extra":' + "1" * 5000 + "}",
            encoding="utf-8",
        )

        for path in (
            self.root / "does-not-exist.json", malformed, wrong_top_level,
            wrong_assets, wrong_entry, wrong_schema, invalid_utf8, huge_integer,
            self.root,
        ):
            with self.subTest(path=path.name):
                report = audit_manifest(path)
                self.assertFalse(report["ok"], report)
                self.assertTrue(report["errors"], report)
                self.assertIsInstance(report["assets"], list)

    def test_api_lone_surrogate_id_and_local_path_do_not_raise(self):
        image = self.make_png()
        cases = (
            ("id", self.asset_for(image, id="asset-\ud800"), True),
            ("localPath", self.asset_for(image, localPath="bad-\ud800.png"), False),
        )

        for field, asset, expected_ok in cases:
            with self.subTest(field=field):
                report = audit_manifest(self.write_manifest([asset]))
                self.assertEqual(report["ok"], expected_ok, report)
                self.assertEqual(report["assets"][0][field], asset[field])
                self.assertEqual(bool(report["errors"]), not expected_ok)

    def test_cli_json_serializes_lone_surrogate_id_and_local_path(self):
        image = self.make_png()
        cases = (
            ("id", self.asset_for(image, id="asset-\ud800"), 0),
            ("localPath", self.asset_for(image, localPath="bad-\ud800.png"), 1),
        )

        for field, asset, expected_code in cases:
            with self.subTest(field=field):
                result = run_cli(self.write_manifest([asset]), "--json")
                try:
                    report = json.loads(result.stdout)
                except json.JSONDecodeError as exc:
                    self.fail(
                        f"CLI stdout is not one JSON report: {exc}; "
                        f"stdout={result.stdout!r}; stderr={result.stderr!r}"
                    )
                self.assertEqual(result.returncode, expected_code,
                                 result.stdout + result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(report["ok"], expected_code == 0)
                self.assertEqual(report["assets"][0][field], asset[field])

    def test_cli_json_exit_codes_and_usage(self):
        image = self.make_png()
        valid_path = self.write_manifest([self.asset_for(image)])
        invalid_path = self.write_manifest([
            self.asset_for(image, sha256="0" * 64)
        ])

        valid = run_cli(valid_path, "--json")
        self.assertEqual(valid.returncode, 0, valid.stdout + valid.stderr)
        self.assertTrue(json.loads(valid.stdout)["ok"])
        self.assertEqual(valid.stderr, "")

        for path in (invalid_path, self.root / "missing-manifest.json"):
            with self.subTest(path=path.name):
                invalid = run_cli(path, "--json")
                self.assertEqual(invalid.returncode, 1, invalid.stdout + invalid.stderr)
                self.assertFalse(json.loads(invalid.stdout)["ok"])
                self.assertEqual(invalid.stderr, "")

        usage = run_cli()
        self.assertEqual(usage.returncode, 2)
        json_usage = run_cli("--json")
        self.assertEqual(json_usage.returncode, 2)
        self.assertFalse(json.loads(json_usage.stdout)["ok"])
        self.assertEqual(json_usage.stderr, "")
        unknown_option = run_cli("--json", "--unknown")
        self.assertEqual(unknown_option.returncode, 2)
        self.assertFalse(json.loads(unknown_option.stdout)["ok"])

        text = run_cli(valid_path)
        self.assertEqual(text.returncode, 0, text.stdout + text.stderr)
        self.assertTrue(text.stdout.strip())

    def test_shipped_star_example_audits_cleanly(self):
        manifest_path = ROOT / "assets" / "asset-manifest.example.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["assets"]), 1)
        asset = manifest["assets"][0]
        self.assertEqual(asset["id"], "star")
        self.assertEqual(asset["kind"], "image")
        self.assertEqual(asset["localPath"], "example-assets/star.svg")
        self.assertEqual(asset["origin"], "generated")
        self.assertEqual(asset["creator"], "mugeda-h5-automation")
        self.assertEqual(asset["license"], "CC0-1.0")

        report = audit_manifest(manifest_path)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["warnings"], [])
        star_path = manifest_path.parent / asset["localPath"]
        self.assertEqual(
            report["assets"][0]["sha256"], hashlib.sha256(star_path.read_bytes()).hexdigest()
        )
        self.assertIsNone(report["assets"][0]["width"])
        self.assertIsNone(report["assets"][0]["height"])


if __name__ == "__main__":
    unittest.main()
