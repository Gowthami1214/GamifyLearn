#!/usr/bin/env python3
"""WCAG 2.x contrast ratios for the feedback colours (white text on AnswerCorrect / AnswerIncorrect).

Reads the real values from App/Resources/Assets.xcassets (light and dark appearances) and exits
non-zero if white text drops below 4.5:1 (WCAG AA, normal text) on either feedback colour.
Topic tile colours are reported against the 3:1 non-text (icon) threshold.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "App" / "Resources" / "Assets.xcassets"
TEXT_MINIMUM = 4.5
ICON_MINIMUM = 3.0
FEEDBACK = ["AnswerCorrect", "AnswerIncorrect"]
TILES = ["TopicBlue", "TopicPurple", "TopicGreen", "TopicOrange", "TopicRed"]


def channel(value: str) -> float:
    value = value.strip()
    if value.lower().startswith("0x"):
        return int(value, 16) / 255
    number = float(value)
    return number / 255 if number > 1 else number


def colorset(name: str) -> dict[str, tuple[float, float, float]]:
    data = json.loads((ASSETS / f"{name}.colorset" / "Contents.json").read_text(encoding="utf-8"))
    result = {}
    for entry in data["colors"]:
        appearance = "dark" if any(a.get("value") == "dark" for a in entry.get("appearances", [])) else "light"
        c = entry["color"]["components"]
        result[appearance] = (channel(c["red"]), channel(c["green"]), channel(c["blue"]))
    return result


def luminance(rgb: tuple[float, float, float]) -> float:
    def linear(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def to_hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(c * 255):02X}" for c in rgb)


def main() -> int:
    white = (1.0, 1.0, 1.0)
    failures = 0
    print(f"{'Colour':<18}{'Mode':<7}{'Hex':<9}{'White text':>11}  Result (minimum)")
    for group, names, minimum in (("text", FEEDBACK, TEXT_MINIMUM), ("icon", TILES, ICON_MINIMUM)):
        for name in names:
            for mode, rgb in sorted(colorset(name).items(), key=lambda item: item[0] != "light"):
                ratio = contrast(white, rgb)
                ok = ratio >= minimum
                failures += 0 if ok else 1
                print(f"{name:<18}{mode:<7}{to_hex(rgb):<9}{ratio:>10.2f}:1  {'PASS' if ok else 'FAIL'} ({group} >= {minimum}:1)")
    if failures:
        print(f"\ncontrast_check: {failures} colour(s) below the WCAG threshold")
        return 1
    print("\ncontrast_check: all colours meet WCAG AA")
    return 0


if __name__ == "__main__":
    sys.exit(main())
