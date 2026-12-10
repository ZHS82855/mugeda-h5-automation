import importlib.util, tempfile, unittest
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
    def test_nonpositive_dimensions_are_rejected(self):
        data = {"stage":{"w":100,"h":80},"elements":[{"name":"bad","type":"rect","w":0,"h":20}]}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "width|宽|w"):
                self.module.build(data, tmp)