import base64
import json
import random
import re
import shutil
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from subprocess import run
import sys
from urllib.parse import unquote

from optimize_media import MAX_PACKAGE_BYTES


def png_chunk(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def textured_png(width, height):
    rng = random.Random(258)
    rows = []
    for row in range(height):
        values = bytearray(rng.randbytes(width * 3))
        for index, value in enumerate(values):
            values[index] = (value >> 1) + ((row + index // 13) % 128)
        rows.append(b"\0" + values)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(b"".join(rows)))
    )


class CompareTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.runner = Path(__file__).with_name("compare.py")
        self.result = self.root / "compare.html"

    def pack(self, pages):
        entries = []
        for i, page in enumerate(pages):
            name = f"idea-{i}.html"
            (self.root / name).write_text(page, encoding="utf-8")
            entries.append(dict(id=f"idea-{i}", name=name, file=name, approach="查看"))
        manifest = self.root / "ideas.json"
        manifest.write_text(json.dumps(dict(title="测试", viewport="desktop", ideas=entries)), encoding="utf-8")
        return run([sys.executable, self.runner, manifest, self.result], capture_output=True, text=True)

    def read_package(self):
        text = self.result.read_text(encoding="utf-8")
        self.assertIn('<svg class="brand-mark"', text)
        self.assertIn('</svg>HalfCharge UI', text)
        return json.loads(re.search(r'id="manifest">(.+?)</script>', text, re.S)[1])

    @unittest.skipUnless(shutil.which("sips"), "需要 macOS sips 验证压缩尺寸")
    def test_local_and_inline_images_deduplicate_and_resize(self):
        original = textured_png(1512, 980) + png_chunk(b"IEND", b"")
        (self.root / "cover photo.png").write_bytes(original)
        data = "data:image/png;base64," + base64.b64encode(original).decode()
        html = f'''<img src="cover%20photo.png" srcset="{data} 1x, cover%20photo.png 2x">
        <div style="background-image:url('cover%20photo.png')"></div>
        <script>const jpg = "cover%20photo.png"; const inline = "{data}";</script>'''
        result = self.pack([html, html])
        self.assertEqual(result.returncode, 0, result.stderr)
        package = self.read_package()
        self.assertEqual(len(package["media"]), 1)
        item = next(iter(package["media"].values()))
        self.assertTrue(item.startswith("data:image/jpeg;base64,"))
        self.assertEqual(package["ideas"][0]["html"].count("halfcharge-media:"), 6)
        decoded = base64.b64decode(item.split(",")[1])
        self.assertLessEqual(len(decoded), 120_000)
        image = self.root / "optimized.jpg"
        image.write_bytes(decoded)
        size = run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", image], capture_output=True, text=True, check=True)
        edges = [int(n) for n in re.findall(r"pixel\w+:\s+(\d+)", size.stdout)]
        self.assertEqual(len(edges), 2)
        self.assertLessEqual(max(edges), 1200)

    @unittest.skipUnless(shutil.which("sips"), "需要 macOS sips 验证 36 张预算")
    def test_36_distinct_photos_stay_under_four_megabytes(self):
        image = textured_png(1240, 790)
        pages = []
        for i in range(3):
            tags = []
            for j in range(12):
                name = f"photo-{i}-{j}.png"
                unique = png_chunk(b"tEXt", b"Title\0" + name.encode())
                (self.root / name).write_bytes(image + unique + png_chunk(b"IEND", b""))
                tags.append(f'<img src="{name}">')
            pages.append("".join(tags))
        result = self.pack(pages)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.read_package()["media"]), 36)
        self.assertLessEqual(self.result.stat().st_size, MAX_PACKAGE_BYTES)

    def test_classic_stylesheet_and_script_keep_their_image_paths_offline(self):
        assets = self.root / "assets"
        assets.mkdir()
        (self.root / "photo.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
        (assets / "style.css").write_text('main {background-image: url("../photo.svg")}')
        (assets / "shared.js").write_text('window.photo = "../photo.svg";')
        result = self.pack(['<link rel="stylesheet" href="assets/style.css"><script defer src="assets/shared.js"></script>'])
        self.assertEqual(result.returncode, 0, result.stderr)
        package = self.read_package()
        self.assertEqual(len(package["media"]), 1)
        candidate = unquote(package["ideas"][0]["html"])
        self.assertIn("data:text/css;", candidate)
        self.assertIn("data:text/javascript;", candidate)
        self.assertEqual(candidate.count("halfcharge-media:"), 2)

    def test_over_budget_preserves_previous_preview(self):
        self.result.write_bytes(b"last successful preview")
        result = self.pack(["A" * MAX_PACKAGE_BYTES])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("超过 4,000,000", result.stderr)
        self.assertEqual(self.result.read_bytes(), b"last successful preview")

    def test_missing_photo_reports_candidate_path(self):
        result = self.pack(['<img src="missing.png">'])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing.png", result.stderr)
        self.assertFalse(self.result.exists())


if __name__ == "__main__":
    unittest.main()
