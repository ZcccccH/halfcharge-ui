#!/usr/bin/env python3
"""Build a portable preview from standalone HTML candidates."""
import argparse
from hashlib import sha256
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from optimize_media import MAX_PACKAGE_BYTES, Images

ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
BRAND = re.compile(r'<header>.*?(<svg class="brand-mark"[^>]*>.*?</svg>)HalfCharge UI', re.S)
# Fingerprint of the original half-filled battery artwork in the lightweight template.
BATTERY_MARK_SHA256 = "b16a26ee95cf4e0bb4fbe899f16bafc948a012183b2deed694ce883563e112b5"
TEMPLATE = Path(__file__).with_name("compare.html")


def get_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} 需要填写文字")
    return value.strip()


def read_screens(entries):
    if not isinstance(entries, list) or not entries:
        raise ValueError("screens 至少需要一个界面")
    screens = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("screens 中每项需要是对象")
        screen_id = get_text(entry.get("id"), "界面 id")
        if not ID.fullmatch(screen_id) or screen_id in seen:
            raise ValueError(f"界面 id 必须唯一，使用小写字母、数字或连字符：{screen_id}")
        seen.add(screen_id)
        screens.append({"id": screen_id, "name": get_text(entry.get("name"), "界面 name")})
    return screens


def read_ideas(manifest, images=None):
    raw = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("ideas.json 顶层需要是对象")
    title = get_text(raw.get("title"), "title")
    entries = raw.get("ideas")
    if not isinstance(entries, list) or not entries:
        raise ValueError("ideas 至少需要一个候选")
    root = manifest.parent.resolve()
    used = set()
    ideas = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"第 {index} 版需要是对象")
        candidate_id = get_text(entry.get("id"), f"第 {index} 版 id")
        if not ID.fullmatch(candidate_id) or candidate_id in used:
            raise ValueError(f"id 必须唯一，使用小写字母、数字或连字符：{candidate_id}")
        used.add(candidate_id)
        relative = Path(get_text(entry.get("file"), f"第 {index} 版 file"))
        candidate = (root / relative).resolve()
        if relative.is_absolute() or root not in candidate.parents or candidate.suffix.lower() != ".html":
            raise ValueError(f"候选必须是清单目录内的 HTML 文件：{relative}")
        body = get_text(candidate.read_text(encoding="utf-8"), str(relative))
        if images is not None:
            body = images.rewrite(body, candidate.parent)
        moment = entry.get("moment")
        item = {
            "id": candidate_id,
            "name": get_text(entry.get("name"), f"第 {index} 版 name"),
            "approach": get_text(entry.get("approach"), f"第 {index} 版 approach"),
            "html": body,
        }
        if isinstance(moment, str) and moment.strip():
            item["moment"] = moment.strip()
        ideas.append(item)
    viewport = raw.get("viewport")
    if viewport not in ("mobile", "desktop"):
        viewport = "mobile"
    result = {"title": title, "viewport": viewport, "ideas": ideas}
    if "screens" in raw:
        if len(ideas) != 1:
            raise ValueError("按界面预览时，ideas 必须只有一个 App 原型")
        result["screens"] = read_screens(raw["screens"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("输出路径需要以 .html 结尾")
        images = Images(args.manifest.parent)
        data = read_ideas(args.manifest, images)
        template = TEMPLATE.read_text(encoding="utf-8")
        brand = BRAND.search(template)
        brand_ok = brand and sha256(brand[1].encode("utf-8")).hexdigest() == BATTERY_MARK_SHA256
        if not brand_ok or template.count("{{IDEAS}}") != 1:
            raise ValueError("对比页模板必须保留 HalfCharge UI 电池品牌头和候选清单")

        def render():
            # Keep candidate markup inside the JSON script, even with embedded closing tags.
            payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
            return template.replace("{{IDEAS}}", payload, 1).encode("utf-8")

        if images.originals:
            data["media"] = {}
            data["media"] = images.encode(MAX_PACKAGE_BYTES - len(render()))
        output = render()
        if len(output) > MAX_PACKAGE_BYTES:
            raise ValueError(f"对比页 {len(output):,} 字节，超过 4,000,000 字节，请精简候选资源")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=args.output.parent, delete=False) as handle:
            temp = Path(handle.name)
            try:
                handle.write(output)
                handle.close()
                temp.replace(args.output)
            finally:
                temp.unlink(missing_ok=True)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
