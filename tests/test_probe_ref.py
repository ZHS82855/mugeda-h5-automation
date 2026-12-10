import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_script(name):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProbeRefTests(unittest.TestCase):
    def setUp(self):
        self.module = load_script("probe_ref")

    def test_png_round_trip_preserves_dimensions_and_rgba_bytes(self):
        rgba = bytearray([
            0, 0, 0, 0,        # transparent
            255, 0, 0, 255,    # red
            0, 255, 0, 255,    # green
            0, 0, 255, 255,    # blue
            255, 255, 255, 255,# white
            0, 0, 0, 255,      # black
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "round-trip.png"
            self.module.save_png(str(path), 3, 2, rgba)
            width, height, actual = self.module.load_png(str(path))

        self.assertEqual((width, height), (3, 2))
        self.assertEqual(bytes(actual), bytes(rgba))