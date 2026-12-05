import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from capture import read_ideas_manifest


class ManifestTests(unittest.TestCase):
    def test_identity_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.html").write_text("<p>demo</p>")
            for field, value, valid in [("id", "a", True), ("id", 1, False),
                                        ("name", None, False), ("name", [], False)]:
                with self.subTest(field=field, value=value):
                    idea = {"id": "a", "name": "A", "file": "a.html", field: value}
                    path = root / "ideas.json"
                    path.write_text(json.dumps({"title": "demo", "ideas": [idea]}))
                    if valid:
                        self.assertEqual(read_ideas_manifest(path)["ideas"][0]["name"], "A")
                    else:
                        with self.assertRaises(ValueError):
                            read_ideas_manifest(path)

    def test_incomplete_comparison_creates_no_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.html").write_text("<p>A</p>")
            idea = {"id": "a", "name": "A", "approach": "Focus", "file": "a.html"}
            manifest = root / "ideas.json"
            output = root / "preview.html"
            runner = Path(__file__).with_name("compare.py")
            for payload in ({"ideas": [idea]}, {"title": "Demo", "ideas": [{**idea, "id": ""}]}):
                manifest.write_text(json.dumps(payload))
                result = subprocess.run([sys.executable, str(runner), str(manifest), str(output)],
                                        capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(output.exists())
            manifest.write_text(json.dumps({"title": "Demo", "ideas": [idea]}))
            subprocess.run([sys.executable, str(runner), str(manifest), str(output)],
                           capture_output=True, check=True)
            self.assertTrue(output.is_file())


if __name__ == "__main__":
    unittest.main()
