"""Inline and resize candidate images without making the preview depend on source files."""
import base64
import hashlib
import re
import shutil
import subprocess
import tempfile
from html import unescape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

MAX_EDGE = 1200
MAX_IMAGE_BYTES = 120_000
MAX_PACKAGE_BYTES = 4_000_000
FORMATS = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp",
           ".gif": "gif", ".svg": "svg+xml", ".avif": "avif"}
DATA = re.compile(r"data:image/([\w.+-]+);base64,([A-Za-z0-9+/]+={0,2})", re.I)
CSS_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^\s)'"]+))\s*\)""", re.I)
HTML_TAG = re.compile(r"""<[a-z][\w:-]*\b(?:[^"'<>]|"[^"]*"|'[^']*')*>""", re.I)
ATTRIBUTE = re.compile(r"""(\s)([-\w:]+)(\s*=\s*)(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
SRCSET = re.compile(r"\s*([^\s]+?)(?:\s+([\d.]+[wx]))?\s*(?:,\s+|,$|$)")
STATIC_IMAGE = re.compile(r"""(?P<quote>["'`])(?P<path>(?:\./|\.\./)?[\w./%-]+\.(?:png|jpe?g|webp|gif|svg|avif))(?P=quote)""", re.I)
HTML_BLOCK = re.compile(
    r"(?P<comment><!--.*?-->)"
    r"|(?P<style><style\b[^>]*>)(?P<css>.*?)(?P<style_end></style\s*>)"
    r"|(?P<script><script\b[^>]*>)(?P<js>.*?)(?P<script_end></script\s*>)"
    r"|(?P<tag>" + HTML_TAG.pattern + ")",
    re.I | re.S,
)


class Images:
    def __init__(self, root):
        self.root = root.resolve()
        self.originals = {}
        self.references = {}

    def reference(self, mime, data):
        digest = hashlib.sha256(mime.encode() + b"\0" + data).hexdigest()
        self.originals.setdefault(digest, (mime, data))
        return f"halfcharge-media:{digest}"

    def local_path(self, url, directory):
        name = unquote(url.path)
        if not name or url.scheme not in {"", "file"} or url.netloc:
            return None
        path = (directory / name).resolve()
        if not url.scheme and name.startswith("/") and not path.exists():
            path = (self.root / name.lstrip("/")).resolve()
        if self.root not in path.parents:
            raise ValueError(f"候选资源需要位于清单目录内：{name}")
        if not path.is_file():
            raise ValueError(f"找不到候选资源：{path}")
        return path

    def image_url(self, value, directory):
        value = unescape(value.strip())
        if value.lower().startswith("data:image/"):
            data_url = re.fullmatch(r"data:image/([\w.+-]+);base64,(.*)", value, re.I | re.S)
            if data_url:
                mime, encoded = data_url.groups()
                try:
                    data = base64.b64decode("".join(encoded.split()), validate=True)
                except ValueError as error:
                    raise ValueError("候选包含无效的 Base64 图片") from error
                mime = {"jpg": "jpeg"}.get(mime.lower(), mime.lower())
                return self.reference(mime, data)
            return value
        url = urlsplit(value)
        mime = FORMATS.get(Path(unquote(url.path)).suffix.lower())
        if not mime or (path := self.local_path(url, directory)) is None:
            return value
        if path not in self.references:
            self.references[path] = self.reference(mime, path.read_bytes())
        result = self.references[path]
        return result + ("#" + url.fragment if url.fragment else "")

    def rewrite(self, html, directory):
        def replace_data(value, base):
            return DATA.sub(lambda match: self.image_url(match[0], base), value)

        def css(value, base):
            def css_url(match):
                raw = next(v for v in match.groups() if v is not None)
                changed = self.image_url(raw, base)
                return 'url("' + changed + '")' if changed != raw else match[0]
            return CSS_URL.sub(css_url, value)

        def javascript(value, base):
            return STATIC_IMAGE.sub(
                lambda img: img["quote"] + self.image_url(img["path"], base) + img["quote"], value
            )

        def inline_file(value, suffix, mime, transform):
            url = urlsplit(unescape(value).strip())
            if Path(unquote(url.path)).suffix.lower() != suffix:
                return value
            path = self.local_path(url, directory)
            if path is None:
                return value
            content = transform(path.read_text(encoding="utf-8"), path.parent)
            # Leave the image references legible so the comparison shell can expand them.
            return f"data:{mime};charset=utf-8," + quote(replace_data(content, path.parent), safe=":")

        def srcset(value):
            # A data URL's comma is part of its URL, not a candidate separator.
            if "data:" not in value.lower():
                parts = [part.split() for part in value.split(",") if part.strip()]
            else:
                matches = list(SRCSET.finditer(value))
                if not matches or "".join(match[0] for match in matches).strip() != value.strip():
                    raise ValueError("无法解析包含 data URL 的 srcset，请用逗号和空格分隔候选")
                parts = [[match[1], *([match[2]] if match[2] else [])] for match in matches]
            return ", ".join(" ".join([self.image_url(url, directory), *descriptors]) for url, *descriptors in parts)

        def attributes(tag):
            tag_name = re.match(r"<([\w:-]+)", tag)[1].lower()
            is_stylesheet = tag_name == "link" and any(
                match[2].lower() == "rel" and "stylesheet" in next(v for v in match.groups()[3:] if v is not None).lower().split()
                for match in ATTRIBUTE.finditer(tag)
            )

            def attr(item):
                space, name, equals, double, single, bare = item.groups()
                value = next(v for v in (double, single, bare) if v is not None)
                attr_name = name.lower()
                if attr_name == "style":
                    changed = css(unescape(value), directory)
                elif attr_name == "srcset" and tag_name in {"img", "source"}:
                    changed = srcset(value)
                elif attr_name in {"src", "poster", "href", "xlink:href"} and tag_name in {"img", "source", "video", "image"}:
                    changed = self.image_url(value, directory)
                elif attr_name == "href" and is_stylesheet:
                    changed = inline_file(value, ".css", "text/css", css)
                elif attr_name == "src" and tag_name == "script":
                    changed = inline_file(value, ".js", "text/javascript", javascript)
                else:
                    return item[0]
                if changed == value:
                    return item[0]
                escaped = changed.replace('"', "&quot;")
                return f'{space}{name}{equals}"{escaped}"'
            return ATTRIBUTE.sub(attr, tag)

        def rewrite_block(match):
            if match["style"]:
                return match["style"] + css(match["css"], directory) + match["style_end"]
            if match["script"]:
                return attributes(match["script"]) + javascript(match["js"], directory) + match["script_end"]
            if match["tag"]:
                return attributes(match["tag"])
            return match[0]

        return replace_data(HTML_BLOCK.sub(rewrite_block, html), directory)

    def encode(self, budget):
        if not self.originals:
            return {}
        # Budget for Base64 overhead, map keys and JSON punctuation before encoding.
        per_image = min(MAX_IMAGE_BYTES, (budget // len(self.originals) - 118) * 3 // 4)
        if per_image <= 0:
            raise ValueError("候选代码已用尽离线包的 4 MB 预算")
        encoded = {}
        with tempfile.TemporaryDirectory(prefix="halfcharge-media-") as directory:
            for digest, (mime, data) in self.originals.items():
                mime, data = resize(mime, data, per_image, Path(directory))
                encoded[digest] = f"data:image/{mime};base64," + base64.b64encode(data).decode("ascii")
        return encoded


def sips(*args):
    result = subprocess.run(["sips", *map(str, args)], capture_output=True, text=True)
    if result.returncode:
        raise ValueError("无法解码或转换图片：" + result.stderr.strip())
    return result.stdout


def resize(mime, data, budget, directory):
    if mime not in {"jpeg", "png", "webp"}:
        if len(data) > budget:
            raise ValueError(f"{mime} 图片超出单图预算，请使用静态 JPEG/WebP 或先精简文件")
        return mime, data
    # Preserve animation and enforce the size budget rather than silently dropping frames.
    if (mime == "png" and b"acTL" in data[:1000]) or (mime == "webp" and data[12:16] == b"VP8X" and data[20] & 2):
        if len(data) > budget:
            raise ValueError("动图超出单图预算，请先压缩或使用静态图")
        return mime, data
    if shutil.which("sips"):
        source = directory / f"source.{mime}"
        source.write_bytes(data)
        info = sips("-g", "pixelWidth", "-g", "pixelHeight", "-g", "hasAlpha", source)
        dimensions = [int(x) for x in re.findall(r"pixel(?:Width|Height):\s*(\d+)", info)]
        if len(dimensions) != 2 or min(dimensions) < 1:
            raise ValueError("无法读取图片尺寸")
        alpha = bool(re.search(r"hasAlpha:\s*yes", info))
        target = "png" if alpha else "jpeg"
        if mime in {"jpeg", "webp"} and len(data) <= budget and max(dimensions) <= MAX_EDGE:
            return mime, data

        def convert(edge, quality):
            output = directory / f"optimized.{target}"
            args = ["-Z", edge, "-s", "format", target]
            if not alpha:
                args.extend(("-s", "formatOptions", quality))
            sips(*args, source, "--out", output)
            return output.read_bytes()
    else:
        try:
            from PIL import Image, ImageOps
        except ImportError as error:
            raise ValueError("图片压缩需要本机 sips 或 Pillow") from error
        from io import BytesIO
        with Image.open(BytesIO(data)) as opened:
            image = ImageOps.exif_transpose(opened).copy()
        dimensions = image.size
        target = "webp"
        if mime in {"jpeg", "webp"} and len(data) <= budget and max(dimensions) <= MAX_EDGE:
            return mime, data

        def convert(edge, quality):
            candidate = image.copy()
            candidate.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            output = BytesIO()
            candidate.save(output, "WEBP", quality=quality)
            return output.getvalue()

    edge = min(MAX_EDGE, max(dimensions))
    for quality in (82, 80, 78):
        optimized = convert(edge, quality)
        if len(optimized) <= budget:
            return target, optimized
        if target == "png":
            break
    while edge > 200:
        edge = max(200, int(edge * 0.82))
        optimized = convert(edge, 78)
        if len(optimized) <= budget:
            return target, optimized
    raise ValueError("图片无法压到离线预算内，请减少图片或预先优化透明素材")
