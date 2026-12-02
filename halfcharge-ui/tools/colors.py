#!/usr/bin/env python3
"""Validate semantic color pairs and generate three platform adapters."""
import argparse
import json
import re
from pathlib import Path

ROLES = ("background", "foreground", "surface", "surfaceText", "accent", "accentText")
PAIRS = (("background", "foreground"), ("surface", "surfaceText"), ("accent", "accentText"))
HEX = re.compile(r"#[0-9a-fA-F]{6}")
PACKAGE = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*")


def channels(color):
    return tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))


def luminance(color):
    normalized = [channel / 255 for channel in channels(color)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in normalized]
    return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def read_colors(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"light", "dark"}:
        raise ValueError("tokens.json 需要 light 和 dark 两个主题")
    colors = {}
    for theme in ("light", "dark"):
        palette = data[theme]
        if not isinstance(palette, dict) or set(palette) != set(ROLES):
            raise ValueError(f"{theme} 需要且只接受这些角色：{', '.join(ROLES)}")
        for role, color in palette.items():
            if not isinstance(color, str) or not HEX.fullmatch(color):
                raise ValueError(f"{theme}.{role} 必须是 #RRGGBB")
        for background, text in PAIRS:
            low, high = sorted((luminance(palette[background]), luminance(palette[text])))
            ratio = (high + 0.05) / (low + 0.05)
            if ratio < 4.5:
                raise ValueError(f"{theme}.{text} 对 {background} 的对比度为 {ratio:.2f}:1，需要至少 4.5:1")
        colors[theme] = palette
    return colors


def css_roles(palette):
    rows = []
    for role in ROLES:
        hyphenated = re.sub(r"[A-Z]", lambda match: "-" + match.group().lower(), role)
        rows.append(f"  --hc-{hyphenated}: {palette[role]};")
    return "\n".join(rows)


def css(colors):
    dark = css_roles(colors["dark"])
    media = "\n".join("  " + line for line in dark.splitlines())
    return f''':root {{
  color-scheme: light;
{css_roles(colors["light"])}
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme]) {{
    color-scheme: dark;
{media}
  }}
}}
:root[data-theme="dark"] {{
  color-scheme: dark;
{dark}
}}
'''


def swift(colors):
    lines = []
    for role in ROLES:
        light = colors["light"][role][1:]
        dark = colors["dark"][role][1:]
        lines.append(f"    static let {role} = adaptive(light: 0x{light}, dark: 0x{dark})")
    return '''import SwiftUI
import UIKit

enum HalfChargeColors {
''' + "\n".join(lines) + '''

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
'''


def kotlin(colors, package):
    fields = ",\n".join(f"        val {role}: Color" for role in ROLES)
    palettes = []
    for theme, palette in colors.items():
        entries = ",\n".join(f"        {role} = Color(0xFF{palette[role][1:].upper()})" for role in ROLES)
        palettes.append(f"    val {theme} = Palette(\n{entries}\n    )")
    return f'''package {package}

import androidx.compose.ui.graphics.Color

object HalfChargeColors {{
    data class Palette(
{fields}
    )

''' + "\n\n".join(palettes) + "\n}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tokens", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--android-package", default="halfcharge.ui")
    args = parser.parse_args()
    try:
        if not PACKAGE.fullmatch(args.android_package):
            raise ValueError("--android-package 需要使用小写包名，例如 com.example.design")
        colors = read_colors(args.tokens)
        files = {
            "halfcharge.css": css(colors),
            "HalfChargeColors.swift": swift(colors),
            "HalfChargeColors.kt": kotlin(colors, args.android_package),
        }
        args.output.mkdir(parents=True, exist_ok=True)
        for filename, generated in files.items():
            (args.output / filename).write_text(generated, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
