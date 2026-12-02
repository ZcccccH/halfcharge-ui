#!/usr/bin/env python3
"""Build a portable preview from standalone HTML candidates."""
import argparse
import json
import re
from pathlib import Path

ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TEMPLATE = Path(__file__).with_name("compare.html")


def get_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} 需要填写文字")
    return value.strip()


def read_ideas(manifest):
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
    return {"title": title, "viewport": viewport, "ideas": ideas}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("输出路径需要以 .html 结尾")
        data = read_ideas(args.manifest)
        # JSON stays intact inside the script element, including HTML that contains script tags.
        payload = json.dumps(data).replace("<", r"\u003c")
        output = TEMPLATE.read_text(encoding="utf-8").replace("{{IDEAS}}", payload, 1)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
