#!/usr/bin/env python3
"""Validate semantic design tokens (colors + spacing/radius/typography/motion) and generate platform adapters."""
import argparse
import json
import re
from pathlib import Path

REQUIRED_ROLES = ("background", "foreground", "surface", "surfaceText", "accent", "accentText")
OPTIONAL_ROLES = ("muted", "mutedText", "border", "danger", "dangerText", "success", "warning")
ALL_ROLES = REQUIRED_ROLES + OPTIONAL_ROLES
CONTRAST_PAIRS = (
    ("background", "foreground"),
    ("surface", "surfaceText"),
    ("accent", "accentText"),
    ("muted", "mutedText"),
    ("danger", "dangerText"),
)
ALLOWED_TOP_KEYS = {"light", "dark", "spacing", "radius", "typography", "motion"}
HEX = re.compile(r"#[0-9a-fA-F]{6}")
TOKEN_KEY = re.compile(r"[a-zA-Z][a-zA-Z0-9]*")
PACKAGE = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*")


def channels(color: str) -> tuple[int, int, int]:
    return tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))


def luminance(color: str) -> float:
    normalized = [channel / 255 for channel in channels(color)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in normalized]
    return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast_ratio(bg: str, fg: str) -> float:
    low, high = sorted((luminance(bg), luminance(fg)))
    return (high + 0.05) / (low + 0.05)


def to_kebab(name: str) -> str:
    return re.sub(r"[A-Z]", lambda match: "-" + match.group().lower(), name)


def validate_int_map(raw: object, section: str, minimum: int = 0) -> dict[str, int]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError(f"{section} 必须是键值对对象")
    result: dict[str, int] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not TOKEN_KEY.fullmatch(key):
            raise ValueError(f"{section}.{key} 键名必须是英文字母开头的标识符")
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ValueError(f"{section}.{key} 必须是大于等于 {minimum} 的整数")
        result[key] = value
    return result


def validate_typography(raw: object) -> dict:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("typography 必须是对象")
    out: dict = {}
    for font_key in ("fontSans", "fontMono"):
        if font_key in raw:
            val = raw[font_key]
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"typography.{font_key} 必须是非空字符串")
            out[font_key] = val.strip()
    scale_raw = raw.get("scale")
    if scale_raw is not None:
        if not isinstance(scale_raw, dict):
            raise ValueError("typography.scale 必须是对象")
        scale = {}
        for name, item in scale_raw.items():
            if not isinstance(name, str) or not TOKEN_KEY.fullmatch(name):
                raise ValueError(f"typography.scale.{name} 键名不合法")
            if not isinstance(item, dict):
                raise ValueError(f"typography.scale.{name} 必须是对象")
            size = item.get("size")
            line_height = item.get("lineHeight")
            weight = item.get("weight", 400)
            for field, val in (("size", size), ("lineHeight", line_height), ("weight", weight)):
                if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
                    raise ValueError(f"typography.scale.{name}.{field} 必须是正整数")
            scale[name] = {"size": size, "lineHeight": line_height, "weight": weight}
        out["scale"] = scale
    return out


def read_tokens(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "light" not in data:
        raise ValueError("tokens.json 至少需要 light 主题（dark 为可选项）")
    unknown_top = set(data.keys()) - ALLOWED_TOP_KEYS
    if unknown_top:
        raise ValueError(f"tokens.json 包含未支持的顶层字段：{', '.join(sorted(unknown_top))}")

    if not isinstance(data["light"], dict):
        raise ValueError("tokens.json 的 light 必须是对象")
    light_keys = set(data["light"].keys())
    themes = ["light"]
    if "dark" in data and data["dark"] is not None:
        if not isinstance(data["dark"], dict):
            raise ValueError("tokens.json 的 dark 必须是对象")
        dark_keys = set(data["dark"].keys())
        if light_keys != dark_keys:
            raise ValueError("light 和 dark 必须声明完全一致的颜色角色集合")
        themes.append("dark")

    roles = [role for role in ALL_ROLES if role in light_keys]
    missing = [role for role in REQUIRED_ROLES if role not in light_keys]
    unknown_roles = light_keys - set(ALL_ROLES)
    if missing:
        raise ValueError(f"缺少必填颜色角色：{', '.join(missing)}")
    if unknown_roles:
        raise ValueError(f"不支持的颜色角色：{', '.join(sorted(unknown_roles))}")

    colors: dict[str, dict[str, str]] = {}
    for theme in themes:
        palette = data[theme]
        for role in roles:
            color = palette[role]
            if not isinstance(color, str) or not HEX.fullmatch(color):
                raise ValueError(f"{theme}.{role} 必须是 #RRGGBB")
        for bg, fg in CONTRAST_PAIRS:
            if bg in palette and fg in palette:
                ratio = contrast_ratio(palette[bg], palette[fg])
                if ratio < 4.5:
                    raise ValueError(f"{theme}.{fg} 对 {bg} 的对比度为 {ratio:.2f}:1，需要至少 4.5:1")
        colors[theme] = {role: palette[role] for role in roles}

    return {
        "themes": themes,
        "roles": roles,
        "colors": colors,
        "spacing": validate_int_map(data.get("spacing"), "spacing", minimum=0),
        "radius": validate_int_map(data.get("radius"), "radius", minimum=0),
        "typography": validate_typography(data.get("typography")),
        "motion": validate_int_map(data.get("motion"), "motion", minimum=0),
    }


def css_color_lines(roles: list[str], palette: dict[str, str], indent: str = "  ") -> str:
    return "\n".join(f"{indent}--hc-{to_kebab(role)}: {palette[role]};" for role in roles)


def generate_css(tokens: dict) -> str:
    roles = tokens["roles"]
    colors = tokens["colors"]
    extra_lines: list[str] = []

    for key, val in tokens["spacing"].items():
        extra_lines.append(f"  --hc-space-{to_kebab(key)}: {val}px;")
    for key, val in tokens["radius"].items():
        extra_lines.append(f"  --hc-radius-{to_kebab(key)}: {val}px;")
    typo = tokens["typography"]
    if "fontSans" in typo:
        extra_lines.append(f"  --hc-font-sans: {typo['fontSans']};")
    if "fontMono" in typo:
        extra_lines.append(f"  --hc-font-mono: {typo['fontMono']};")
    for name, item in typo.get("scale", {}).items():
        k = to_kebab(name)
        extra_lines.append(f"  --hc-text-{k}-size: {item['size']}px;")
        extra_lines.append(f"  --hc-text-{k}-line: {item['lineHeight']}px;")
        extra_lines.append(f"  --hc-text-{k}-weight: {item['weight']};")
    for key, val in tokens["motion"].items():
        extra_lines.append(f"  --hc-motion-{to_kebab(key)}: {val}ms;")

    extra_block = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
    css = (
        ":root {\n"
        "  color-scheme: light;\n"
        f"{css_color_lines(roles, colors['light'])}{extra_block}\n"
        "}\n"
    )
    if "dark" in colors:
        dark_lines = css_color_lines(roles, colors["dark"], indent="  ")
        dark_media = css_color_lines(roles, colors["dark"], indent="    ")
        css += (
            "@media (prefers-color-scheme: dark) {\n"
            "  :root:not([data-theme]) {\n"
            "    color-scheme: dark;\n"
            f"{dark_media}\n"
            "  }\n"
            "}\n"
            ":root[data-theme=\"dark\"] {\n"
            "  color-scheme: dark;\n"
            f"{dark_lines}\n"
            "}\n"
        )
    return css


def swift_weight(weight: int) -> str:
    if weight >= 700:
        return ".bold"
    if weight >= 600:
        return ".semibold"
    if weight >= 500:
        return ".medium"
    return ".regular"


def generate_swift(tokens: dict) -> str:
    roles = tokens["roles"]
    colors = tokens["colors"]
    has_dark = "dark" in colors
    if has_dark:
        color_lines = [
            f"    static let {role} = adaptive(light: 0x{colors['light'][role][1:]}, dark: 0x{colors['dark'][role][1:]})"
            for role in roles
        ]
        helper = """

    private static func adaptive(light: UInt32, dark: UInt32) -> Color {
        Color(uiColor: UIColor { traits in
            let rgb = traits.userInterfaceStyle == .dark ? dark : light
            return UIColor(
                red: CGFloat((rgb >> 16) & 0xFF) / 255,
                green: CGFloat((rgb >> 8) & 0xFF) / 255,
                blue: CGFloat(rgb & 0xFF) / 255,
                alpha: 1
            )
        })
    }
}
"""
        imports = "import SwiftUI\nimport UIKit\n\n"
    else:
        color_lines = [
            f"    static let {role} = hex(0x{colors['light'][role][1:]})"
            for role in roles
        ]
        helper = """

    private static func hex(_ rgb: UInt32) -> Color {
        Color(
            red: Double((rgb >> 16) & 0xFF) / 255,
            green: Double((rgb >> 8) & 0xFF) / 255,
            blue: Double(rgb & 0xFF) / 255
        )
    }
}
"""
        imports = "import SwiftUI\n\n"

    sections = [
        f"{imports}enum HalfChargeColors {{\n"
        + "\n".join(color_lines)
        + helper
    ]

    token_blocks: list[str] = []
    if tokens["spacing"]:
        rows = "\n".join(f"        static let {k}: CGFloat = {v}" for k, v in tokens["spacing"].items())
        token_blocks.append(f"    enum Spacing {{\n{rows}\n    }}")
    if tokens["radius"]:
        rows = "\n".join(f"        static let {k}: CGFloat = {v}" for k, v in tokens["radius"].items())
        token_blocks.append(f"    enum Radius {{\n{rows}\n    }}")
    if tokens["typography"].get("scale"):
        rows = "\n".join(
            f"        static let {k}: Font = .system(size: {v['size']}, weight: {swift_weight(v['weight'])})"
            for k, v in tokens["typography"]["scale"].items()
        )
        token_blocks.append(f"    enum Typography {{\n{rows}\n    }}")
    if tokens["motion"]:
        rows = "\n".join(f"        static let {k}: Double = {v / 1000:.3f}" for k, v in tokens["motion"].items())
        token_blocks.append(f"    enum Motion {{\n{rows}\n    }}")

    if token_blocks:
        sections.append("\nenum HalfChargeTokens {\n" + "\n\n".join(token_blocks) + "\n}\n")

    return "".join(sections)


def generate_kotlin(tokens: dict, package: str) -> str:
    roles = tokens["roles"]
    colors = tokens["colors"]
    fields = ",\n".join(f"        val {role}: Color" for role in roles)
    palettes = []
    for theme in tokens["themes"]:
        palette = colors[theme]
        entries = ",\n".join(f"        {role} = Color(0xFF{palette[role][1:].upper()})" for role in roles)
        palettes.append(f"    val {theme} = Palette(\n{entries}\n    )")

    imports = ["import androidx.compose.ui.graphics.Color"]
    if tokens["spacing"] or tokens["radius"]:
        imports.append("import androidx.compose.ui.unit.Dp")
        imports.append("import androidx.compose.ui.unit.dp")
    if tokens["typography"].get("scale"):
        imports.append("import androidx.compose.ui.text.TextStyle")
        imports.append("import androidx.compose.ui.text.font.FontWeight")
        imports.append("import androidx.compose.ui.unit.sp")

    body = (
        f"package {package}\n\n"
        + "\n".join(imports)
        + "\n\nobject HalfChargeColors {\n    data class Palette(\n"
        + fields
        + "\n    )\n\n"
        + "\n\n".join(palettes)
        + "\n}\n"
    )

    extra_objects: list[str] = []
    if tokens["spacing"]:
        rows = "\n".join(f"        val {k}: Dp = {v}.dp" for k, v in tokens["spacing"].items())
        extra_objects.append(f"    object Spacing {{\n{rows}\n    }}")
    if tokens["radius"]:
        rows = "\n".join(f"        val {k}: Dp = {v}.dp" for k, v in tokens["radius"].items())
        extra_objects.append(f"    object Radius {{\n{rows}\n    }}")
    if tokens["typography"].get("scale"):
        rows = "\n".join(
            f"        val {k} = TextStyle(fontSize = {v['size']}.sp, lineHeight = {v['lineHeight']}.sp, fontWeight = FontWeight({v['weight']}))"
            for k, v in tokens["typography"]["scale"].items()
        )
        extra_objects.append(f"    object Typography {{\n{rows}\n    }}")
    if tokens["motion"]:
        rows = "\n".join(f"        const val {k}Ms: Int = {v}" for k, v in tokens["motion"].items())
        extra_objects.append(f"    object Motion {{\n{rows}\n    }}")

    if extra_objects:
        body += "\nobject HalfChargeTokens {\n" + "\n\n".join(extra_objects) + "\n}\n"

    return body


def generate_ts(tokens: dict) -> str:
    payload = {
        "colors": tokens["colors"],
        **({"spacing": tokens["spacing"]} if tokens["spacing"] else {}),
        **({"radius": tokens["radius"]} if tokens["radius"] else {}),
        **({"typography": tokens["typography"]} if tokens["typography"] else {}),
        **({"motion": tokens["motion"]} if tokens["motion"] else {}),
    }
    return (
        "// Generated by HalfCharge UI tools/colors.py\n"
        f"export const halfChargeTokens = {json.dumps(payload, ensure_ascii=False, indent=2)} as const;\n\n"
        "export type HalfChargeTheme = keyof typeof halfChargeTokens.colors;\n"
        "export type HalfChargeTokens = typeof halfChargeTokens;\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tokens", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--android-package", default="halfcharge.ui")
    args = parser.parse_args()
    try:
        if not PACKAGE.fullmatch(args.android_package):
            raise ValueError("--android-package 需要使用小写包名，例如 com.example.design")
        tokens = read_tokens(args.tokens)
        files = {
            "halfcharge.css": generate_css(tokens),
            "HalfChargeColors.swift": generate_swift(tokens),
            "HalfChargeColors.kt": generate_kotlin(tokens, args.android_package),
            "halfcharge-tokens.ts": generate_ts(tokens),
        }
        args.output.mkdir(parents=True, exist_ok=True)
        for filename, generated in files.items():
            (args.output / filename).write_text(generated, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
