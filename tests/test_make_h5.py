import importlib.util, tempfile, unittest
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def load_script(name):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
class MakeH5Tests(unittest.TestCase):
    def setUp(self): self.module = load_script("make_h5")
    def test_rounded_rect_generates_parseable_svg(self):
        data = {"project":"test", "stage":{"w":100,"h":80,"bg":"#FFFFFF"},
          "elements":[{"name":"button","type":"rect","rx":8,"x":0,"y":0,"w":80,"h":40,"z":1}]}
        with tempfile.TemporaryDirectory() as tmp:
            self.module.build(data, tmp)
            for path in Path(tmp).glob("*.svg"): ET.parse(path)
            for path in (Path(tmp)/"assets").glob("*.svg"): ET.parse(path)
    def test_example_cli_generates_neutral_generic_spec(self):
        """The built-in example must not reintroduce the historical two-car project."""
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "make_h5.py"), "--example"],
                cwd=tmp, capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            spec_path = Path(tmp) / "spec.example.json"
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
            self.assertEqual(spec["project"], "Generic interactive card")
            self.assertEqual(spec["stage"], {"w": 320, "h": 480, "bg": "#F5F7FB"})
            self.assertEqual(
                [element["name"] for element in spec["elements"]],
                ["background", "title", "star", "button"],
            )
            self.assertEqual(spec["elements"][2]["shape"], "star")
            self.assertEqual(spec["elements"][3]["type"], "rect")
            serialized = json.dumps(spec, ensure_ascii=False)
            for term in ("粉车", "蓝车", "双车", "警示文字", "请注意安全驾驶"):
                self.assertNotIn(term, serialized)
            output = Path(tmp) / "output"
            self.module.build(spec, output)
            ET.parse(output / "preview.svg")

    def test_nonpositive_dimensions_are_rejected(self):
        data = {"stage":{"w":100,"h":80},"elements":[{"name":"bad","type":"rect","w":0,"h":20}]}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "width|宽|w"):
                self.module.build(data, tmp)