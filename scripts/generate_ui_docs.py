#!/usr/bin/env python3
"""Generates docs/UI_LAYOUTS.md and docs/ui/*.html (+ *.png) from App/Resources/Main.storyboard.

Everything structural in the document (hierarchy, ids, classes, outlets, constraints, text styles,
colours) is read from the storyboard and the asset catalog, so the docs cannot drift from the UI.
Run it again after changing the storyboard:

    python scripts/generate_ui_docs.py            # markdown + HTML + PNG (PNG needs Microsoft Edge)
    python scripts/generate_ui_docs.py --no-png   # markdown + HTML only
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_storyboard import (  # noqa: E402
    ASSETS, MAIN_STORYBOARD, ROOT, VIEW_TAGS, Constraint, Storyboard, load_storyboard,
)

DOCS = ROOT / "docs"
UI_DIR = DOCS / "ui"

UIKIT_CLASS = {
    "view": "UIView", "label": "UILabel", "button": "UIButton", "imageView": "UIImageView",
    "tableView": "UITableView", "tableViewCell": "UITableViewCell", "tableViewCellContentView": "UITableViewCellContentView",
    "stackView": "UIStackView", "scrollView": "UIScrollView", "progressView": "UIProgressView",
    "activityIndicatorView": "UIActivityIndicatorView", "navigationBar": "UINavigationBar",
    "viewLayoutGuide": "UILayoutGuide", "navigationController": "UINavigationController",
    "viewController": "UIViewController",
}
TEXT_STYLES = {
    "UICTFontTextStyleTitle1": ("Title 1", 28, 400), "UICTFontTextStyleTitle3": ("Title 3", 20, 400),
    "UICTFontTextStyleHeadline": ("Headline", 17, 600), "UICTFontTextStyleBody": ("Body", 17, 400),
    "UICTFontTextStyleSubhead": ("Subheadline", 15, 400), "UICTFontTextStyleCaption1": ("Caption 1", 12, 400),
}
SYSTEM_COLORS = {
    "labelColor": "#000000", "secondaryLabelColor": "rgba(60,60,67,0.6)",
    "tertiaryLabelColor": "rgba(60,60,67,0.3)", "tertiarySystemFillColor": "rgba(118,118,128,0.12)",
}


@dataclass(frozen=True)
class Device:
    key: str
    name: str
    width: int
    height: int
    status: int
    bottom: int
    window: tuple[int, int]


DEVICES = [
    Device("iphone15pro", "iPhone 15 Pro", 393, 852, 59, 34, (520, 980)),
    Device("iphonese", "iPhone SE (3rd gen)", 375, 667, 20, 0, (500, 980)),
]
NAV_HEIGHT = 44
EDGE_PROFILES = Path(tempfile.gettempdir()) / "gamifylearn-edge-profiles"


# ---------------------------------------------------------------------------------------------
# Storyboard facts
# ---------------------------------------------------------------------------------------------

def asset_hex(name: str, appearance: str = "light") -> str:
    data = json.loads((ASSETS / f"{name}.colorset" / "Contents.json").read_text(encoding="utf-8"))
    for entry in data["colors"]:
        dark = any(a.get("value") == "dark" for a in entry.get("appearances", []))
        if dark == (appearance == "dark"):
            c = entry["color"]["components"]
            return "#" + "".join(f"{int(c[k], 16):02X}" for k in ("red", "green", "blue"))
    raise KeyError(name)


class Facts:
    def __init__(self, board: Storyboard) -> None:
        self.board = board
        self.outlets: dict[str, list[str]] = {}
        for tag in ("outlet", "outletCollection"):
            for element in board.root.iter(tag):
                if element.get("property") in {"dataSource", "delegate"}:
                    continue
                suffix = "[]" if tag == "outletCollection" else ""
                self.outlets.setdefault(element.get("destination"), []).append(element.get("property") + suffix)

    def element(self, element_id: str) -> ET.Element:
        return self.board.by_id[element_id]

    def cls(self, element: ET.Element) -> str:
        return element.get("customClass") or UIKIT_CLASS.get(element.tag, element.tag)

    def label(self, element_id: str | None) -> str:
        if element_id is None:
            return "-"
        element = self.board.by_id[element_id]
        if element.tag == "viewLayoutGuide":
            return {"safeArea": "Safe Area", "contentLayoutGuide": "Content Layout Guide",
                    "frameLayoutGuide": "Frame Layout Guide"}[element.get("key")]
        if element.get("key") == "view":
            return "Root View"
        if element.tag == "tableViewCellContentView":
            return "Cell Content View"
        return element.get("userLabel") or element.get("text") or self.cls(element)

    def text_style(self, element: ET.Element) -> str:
        font = element.find("fontDescription")
        if font is None:
            font = element.find("./buttonConfiguration/fontDescription")
        return TEXT_STYLES.get(font.get("style"), (font.get("style"),))[0] if font is not None else "-"

    def colours(self, element: ET.Element) -> str:
        found = []
        for color in list(element.findall("color")) + list(element.findall("./buttonConfiguration/color")) \
                + list(element.findall("./buttonConfiguration/backgroundConfiguration/color")):
            value = color.get("name") or color.get("systemColor") or ("clear" if color.get("alpha") == "0.0" else "white")
            found.append(f"{color.get('key')}: {value}")
        return "; ".join(found) or "-"

    def identifier(self, element: ET.Element) -> str:
        parts = list(self.outlets.get(element.get("id"), []))
        accessibility = element.find("accessibility")
        if accessibility is not None and accessibility.get("identifier"):
            parts.append(f"`{accessibility.get('identifier')}`")
        if element.get("reuseIdentifier"):
            parts.append(f"reuse `{element.get('reuseIdentifier')}`")
        if element.tag == "button" and element.get("tag"):
            parts.append(f"tag {element.get('tag')}")
        return ", ".join(parts) or "-"

    def constraint_text(self, c: Constraint, perspective: str | None = None) -> str:
        relation = {"equal": "=", "greaterThanOrEqual": ">=", "lessThanOrEqual": "<="}[c.relation]
        constant = f"{c.constant:g}"
        priority = "" if c.priority == 1000 else f" @{c.priority}"
        if c.second is None:
            return f"{c.first_attr} {relation} {constant}{priority}"
        first = "self" if c.first == perspective else self.label(c.first)
        second = "self" if c.second == perspective else self.label(c.second)
        offset = f" + {constant}" if c.constant else ""
        return f"{first}.{c.first_attr} {relation} {second}.{c.second_attr}{offset}{priority}"

    def constraints_for(self, element_id: str) -> list[Constraint]:
        return [c for c in self.board.constraints if element_id in (c.first, c.second)]

    def constant(self, constraint_id: str) -> float:
        return next(c.constant for c in self.board.constraints if c.id == constraint_id)

    def scene_views(self, scene: ET.Element) -> list[ET.Element]:
        controller = scene.find("./objects/*")
        root = controller.find("./view[@key='view']") if controller is not None else None
        return [e for e in root.iter() if e.tag in VIEW_TAGS] if root is not None else []

    def hierarchy(self, element: ET.Element, prefix: str = "", last: bool = True, top: bool = True) -> list[str]:
        connector = "" if top else ("`-- " if last else "|-- ")
        style = self.text_style(element)
        details = [self.cls(element), f"[{element.get('id')}]"]
        if self.outlets.get(element.get("id")):
            details.append("outlet " + ", ".join(self.outlets[element.get("id")]))
        if style != "-":
            details.append(style)
        if element.get("image"):
            details.append(f"SF Symbol {element.get('image')}")
        lines = [f"{prefix}{connector}{self.label(element.get('id'))}  " + "  ".join(details)]
        children = [c for c in element.findall("./subviews/*") + element.findall("./prototypes/*")
                    + element.findall("./tableViewCellContentView") if c.tag in VIEW_TAGS]
        child_prefix = prefix + ("" if top else ("    " if last else "|   "))
        for index, child in enumerate(children):
            lines += self.hierarchy(child, child_prefix, index == len(children) - 1, False)
        return lines


# ---------------------------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------------------------

TOPIC_ROWS_NEW = [("General Knowledge", "TopicBlue", "globe", "Not attempted yet"),
                  ("Computers", "TopicPurple", "laptopcomputer", "Not attempted yet"),
                  ("Science & Nature", "TopicGreen", "atom", "Not attempted yet"),
                  ("History", "TopicOrange", "clock", "Not attempted yet"),
                  ("Sports", "TopicRed", "sportscourt", "Not attempted yet")]
TOPIC_ROWS_POPULATED = [("General Knowledge", "TopicBlue", "globe", "Best: 4/5"),
                        ("Computers", "TopicPurple", "laptopcomputer", "Best: 5/5"),
                        ("Science & Nature", "TopicGreen", "atom", "Best: 3/5"),
                        ("History", "TopicOrange", "clock", "Not attempted yet"),
                        ("Sports", "TopicRed", "sportscourt", "Not attempted yet")]
QUESTION = "Which programming language was created by Guido van Rossum?"
OPTIONS = ["Python", "Ruby", "Perl", "Java"]


@dataclass
class Screen:
    key: str
    title: str
    scene: str
    description: str
    data: dict


SCREENS = [
    Screen("dashboard-new", "Dashboard - new learner", "Dashboard",
           "First launch: no saved state, every topic shows `Not attempted yet`.",
           dict(stats="Points: 0   Streak: 0", level="Level 1  |  0/100 XP", xp=0.0, badges="Badges: 0/5", rows=TOPIC_ROWS_NEW)),
    Screen("dashboard-populated", "Dashboard - returning learner", "Dashboard",
           "Saved progress: 135 points (level 2, 35/100 XP), a 3-day streak, 3 badges and best scores.",
           dict(stats="Points: 135   Streak: 3", level="Level 2  |  35/100 XP", xp=0.35, badges="Badges: 3/5", rows=TOPIC_ROWS_POPULATED)),
    Screen("quiz-loading", "Quiz - loading", "Quiz",
           "Spinner running, answers stack, question label and progress hidden.",
           dict(state="loading", counter="Loading questions…")),
    Screen("quiz-question", "Quiz - question", "Quiz",
           "Question 2 of 5; the four storyboard buttons only had their titles replaced.",
           dict(state="question", counter="Question 2 of 5", progress=0.4, feedback={})),
    Screen("quiz-correct", "Quiz - correct feedback", "Quiz",
           "Learner tapped the right answer: it turns `AnswerCorrect` with `checkmark.circle.fill`; input is locked for 1 s.",
           dict(state="question", counter="Question 2 of 5", progress=0.4, feedback={0: "correct"})),
    Screen("quiz-incorrect", "Quiz - incorrect feedback", "Quiz",
           "Learner tapped a wrong answer: it turns `AnswerIncorrect` with `xmark.circle.fill`, and the correct one is revealed.",
           dict(state="question", counter="Question 2 of 5", progress=0.4, feedback={0: "correct", 1: "incorrect"})),
    Screen("quiz-error", "Quiz - error alert", "Quiz",
           "Loading failed (offline). System `UIAlertController` with Back and Try Again.",
           dict(state="error", counter="Couldn't load questions",
                alert=("Couldn't Load Quiz", ["You appear to be offline. Check your internet connection and try again."], ["Back", "Try Again"]))),
    Screen("quiz-complete", "Quiz - round complete alert", "Quiz",
           "After question 5 the result is saved once and summarised; the action pops back to the Dashboard.",
           dict(state="question", counter="Question 5 of 5", progress=1.0, feedback={0: "correct"},
                alert=("Quiz Complete!", ["Score: 4/5", "Points earned: +40", "Total points: 175", "Streak: 3 days", "New badges: Century"],
                       ["Back to Dashboard"]))),
]


# ---- ASCII wireframes ------------------------------------------------------------------------

def ascii_box(title: str, rows: list, width: int) -> list[str]:
    inner = width - 4
    head = f"+- {title} "
    lines = [head + "-" * max(0, width - len(head) - 1) + "+"]
    for row in rows:
        if isinstance(row, list):
            lines += [f"| {line} |" for line in row]
        else:
            lines.append(f"| {row[:inner].ljust(inner)} |")
    lines.append("+" + "-" * (width - 2) + "+")
    return lines


def tagged(text: str, element_id: str, width: int) -> str:
    gap = width - len(text) - len(element_id)
    return text + " " * max(1, gap) + element_id


def wireframe(screen: Screen, facts: Facts) -> str:
    width = 72
    inner = width - 4
    rows: list = [tagged("9:41", "status bar", inner)]
    d = screen.data
    if screen.scene == "Dashboard":
        rows.append(tagged("GamifyLearn".center(inner - 12), "NAV-br-bar", inner))
        card_inner = inner - 4
        bar = int((card_inner - 14) * d["xp"])
        card = [tagged(d["stats"], "DSB-lb-sts", card_inner), tagged(d["level"], "DSB-lb-lvl", card_inner),
                tagged("[" + "#" * bar + "." * (card_inner - 14 - bar) + "]", "DSB-pv-xpb", card_inner),
                tagged(d["badges"], "DSB-lb-bdg", card_inner)]
        rows.append(ascii_box("Progress Card CardView DSB-cd-prg", card, inner))
        rows.append(tagged("Choose a topic", "DSB-lb-hdg", inner))
        table = []
        for title, colour, symbol, detail in d["rows"][:3]:
            cell_inner = inner - 8
            table.append(ascii_box("TopicCell TPC-cl-cel > Row Card TPC-cd-row", [
                tagged(f"[{symbol[:6]:^6}] {title}", "TPC-lb-ttl", cell_inner),
                tagged(f"[{colour[5:]:^6}] {detail}", "TPC-lb-dtl", cell_inner - 4) + "  >"], inner - 4))
        table.append("(rows 4-5 scroll) tile TPC-cd-tle, icon TPC-iv-icn, chevron TPC-iv-chv")
        rows.append(ascii_box("UITableView DSB-tv-tpc (dashboard.topicsTable)", table, inner))
    else:
        rows.append(tagged("< GamifyLearn        Computers", "NAV-br-bar", inner))
        content: list = [tagged(d["counter"], "QIZ-lb-num", inner - 8)]
        if d["state"] == "loading":
            content += ["", "(answers stack, question and progress hidden)".ljust(inner - 8), ""]
        elif d["state"] == "error":
            content += ["", "(answers stack, question and progress stay hidden)".ljust(inner - 8), ""]
        else:
            filled = int((inner - 22) * d["progress"])
            content.append(tagged("[" + "=" * filled + "-" * (inner - 22 - filled) + "]", "QIZ-pv-prg", inner - 8))
            content.append(tagged("Which programming language was created", "QIZ-lb-qst", inner - 8))
            content.append("by Guido van Rossum?".ljust(inner - 8))
            buttons = []
            for index, option in enumerate(OPTIONS):
                mark = {"correct": "(v) ", "incorrect": "(x) "}.get(d["feedback"].get(index), "")
                colour = {"correct": "AnswerCorrect", "incorrect": "AnswerIncorrect"}.get(d["feedback"].get(index), "SurfaceCard")
                buttons.append(ascii_box(f"UIButton tag {index} QIZ-bt-an{index}",
                                         [tagged(mark + option, colour, inner - 16)], inner - 12))
            content.append(ascii_box("UIStackView QIZ-st-ans spacing 12", buttons, inner - 8))
        scroll = ascii_box("UIScrollView QIZ-sv-scr > Content View QIZ-vw-cnt", content, inner - 4)
        root_rows: list = [scroll]
        if d["state"] == "loading":
            root_rows.append(tagged("( spinner, centred in safe area )".center(inner - 18), "QIZ-ai-lod", inner - 4))
        rows.append(ascii_box("Root View QIZ-vw-rot (safe area QIZ-sa-gde)", root_rows, inner))
        if "alert" in d:
            title, lines, actions = d["alert"]
            rows.append(ascii_box("UIAlertController (system, presented over the scene)",
                                  [title] + lines + [" | ".join(f"[ {a} ]" for a in actions)], inner))
    return "\n".join(ascii_box(f"{screen.title}  (393 x 852 pt)", rows, width))


# ---- HTML previews ---------------------------------------------------------------------------

SYMBOLS = {
    "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18M5 7h14M5 17h14"/>',
    "laptopcomputer": '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
    "atom": '<circle cx="12" cy="12" r="1.6" fill="currentColor"/><ellipse cx="12" cy="12" rx="10" ry="4"/>'
            '<ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(120 12 12)"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    "sportscourt": '<rect x="3" y="5" width="18" height="14" rx="1.5"/><path d="M12 5v14"/><circle cx="12" cy="12" r="3"/>',
    "chevron.right": '<path d="M9 5l7 7-7 7"/>',
    "checkmark.circle.fill": '<circle cx="12" cy="12" r="10" fill="currentColor" stroke="none"/><path d="M7.5 12.5l3 3 6-6.5" stroke="var(--fill)"/>',
    "xmark.circle.fill": '<circle cx="12" cy="12" r="10" fill="currentColor" stroke="none"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7" stroke="var(--fill)"/>',
}


def svg(symbol: str, size: int, extra: str = "") -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" {extra}>{SYMBOLS[symbol]}</svg>')


def css(facts: Facts) -> str:
    c = {name: asset_hex(name) for name in ("AccentColor", "ScreenBackground", "SurfaceCard", "AnswerCorrect", "AnswerIncorrect")}
    margin = facts.constant("DSc-cd-led")
    return f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: #E5E7EB; font-family: -apple-system, "SF Pro Text", "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
       display: flex; flex-direction: column; align-items: center; padding: 24px 0; -webkit-font-smoothing: antialiased; }}
.caption {{ margin-top: 14px; font-size: 12px; color: #4B5563; text-align: center; line-height: 1.4; }}
.caption b {{ color: #111827; }}
.phone {{ background: #111; position: relative; box-shadow: 0 20px 50px rgba(0,0,0,.25); }}
.phone.island {{ border-radius: 62px; padding: 14px; }}
.phone.island .screen {{ border-radius: 48px; }}
.phone.home {{ border-radius: 54px; padding: 96px 16px; }}
.phone.home::before {{ content: ""; position: absolute; top: 44px; left: 50%; width: 64px; height: 6px; margin-left: -32px; border-radius: 3px; background: #333; }}
.phone.home::after {{ content: ""; position: absolute; bottom: 20px; left: 50%; width: 56px; height: 56px; margin-left: -28px; border-radius: 50%; border: 3px solid #333; }}
.screen {{ position: relative; overflow: hidden; background: {c['ScreenBackground']}; display: flex; flex-direction: column; color: #000; }}
.status {{ display: flex; justify-content: space-between; align-items: flex-end; padding: 0 30px 8px 44px; font-weight: 600; font-size: 16px; flex: none; }}
.home .status {{ align-items: center; padding: 0 8px; font-size: 12px; }}
.island-pill {{ position: absolute; top: 11px; left: 50%; width: 125px; height: 37px; margin-left: -62.5px; background: #000; border-radius: 20px; }}
.nav {{ height: {NAV_HEIGHT}px; flex: none; display: flex; align-items: center; justify-content: center; position: relative; font-size: 17px; font-weight: 600; }}
.nav .back {{ position: absolute; left: 8px; display: flex; align-items: center; gap: 2px; color: {c['AccentColor']}; font-weight: 400; }}
.content {{ flex: 1; position: relative; overflow: hidden; }}
.home-indicator {{ position: absolute; bottom: 8px; left: 50%; width: 134px; height: 5px; margin-left: -67px; border-radius: 3px; background: #000; }}
.card {{ background: {c['SurfaceCard']}; border-radius: 16px; box-shadow: 0 4px 12px rgba(0,0,0,.08); }}
.progress-card div {{ white-space: pre-wrap; }}
.progress-card {{ margin: {facts.constant('DSc-cd-top'):g}px {margin:g}px 0; padding: {facts.constant('DSc-st-top'):g}px {facts.constant('DSc-st-led'):g}px; }}
.headline {{ font-size: 17px; font-weight: 600; line-height: 20.33px; }}
.subhead {{ font-size: 15px; line-height: 18px; }}
.title3 {{ font-size: 20px; line-height: 24px; }}
.body {{ font-size: 17px; line-height: 20.33px; }}
.secondary {{ color: {SYSTEM_COLORS['secondaryLabelColor']}; }}
.track {{ background: {SYSTEM_COLORS['tertiarySystemFillColor']}; border-radius: 4px; overflow: hidden; }}
.track > div {{ height: 100%; background: {c['AccentColor']}; border-radius: 4px; }}
.heading {{ margin: {facts.constant('DSc-hd-top'):g}px {margin:g}px 0; }}
.table {{ margin-top: {facts.constant('DSc-tv-top') - 6:g}px; }}
.row {{ margin: 12px {facts.constant('TPc-rw-led'):g}px 0; min-height: 76px; padding: 0 16px; display: flex; align-items: center; gap: 16px;
        box-shadow: 0 2px 8px rgba(0,0,0,.06); }}
.row .labels {{ flex: 1; display: flex; flex-direction: column; gap: 2px; padding: 16px 0; }}
.tile {{ width: 44px; height: 44px; border-radius: 12px; color: #fff; display: flex; align-items: center; justify-content: center; flex: none; }}
.chev {{ color: {SYSTEM_COLORS['tertiaryLabelColor']}; margin-left: -4px; }}
.quiz {{ padding: {facts.constant('QIc-nm-top'):g}px {facts.constant('QIc-nm-led'):g}px 24px; }}
.answers {{ display: flex; flex-direction: column; gap: 12px; margin-top: {facts.constant('QIc-st-top'):g}px; }}
.answer {{ --fill: {c['SurfaceCard']}; min-height: 54px; border-radius: 12px; padding: 14px 16px; background: {c['SurfaceCard']};
           display: flex; align-items: center; gap: 8px; text-align: left; }}
.answer.correct {{ --fill: {c['AnswerCorrect']}; background: {c['AnswerCorrect']}; color: #fff; }}
.answer.incorrect {{ --fill: {c['AnswerIncorrect']}; background: {c['AnswerIncorrect']}; color: #fff; }}
.spinner {{ position: absolute; left: 50%; top: 50%; margin: -18.5px 0 0 -18.5px; }}
.dim {{ position: absolute; inset: 0; background: rgba(0,0,0,.2); display: flex; align-items: center; justify-content: center; }}
.alert {{ width: 270px; border-radius: 14px; background: rgba(242,242,247,.96); text-align: center; overflow: hidden; }}
.alert h2 {{ font-size: 17px; font-weight: 600; padding: 19px 16px 2px; }}
.alert p {{ font-size: 13px; line-height: 17px; padding: 0 16px; }}
.alert .msg {{ padding-bottom: 19px; }}
.alert .actions {{ display: flex; border-top: .5px solid rgba(60,60,67,.29); }}
.alert .actions div {{ flex: 1; padding: 11px 0; font-size: 17px; color: {c['AccentColor']}; }}
.alert .actions div + div {{ border-left: .5px solid rgba(60,60,67,.29); font-weight: 600; }}
.alert .actions div.cancel {{ font-weight: 600; }}
"""


def dashboard_body(d: dict) -> str:
    rows = "".join(
        f'<div class="card row"><div class="tile" style="background:{asset_hex(colour)}">{svg(symbol, 24)}</div>'
        f'<div class="labels"><div class="headline">{html.escape(title)}</div><div class="subhead secondary">{html.escape(detail)}</div></div>'
        f'<div class="chev">{svg("chevron.right", 16)}</div></div>'
        for title, colour, symbol, detail in d["rows"])
    return (f'<div class="card progress-card"><div class="headline">{html.escape(d["stats"])}</div>'
            f'<div class="subhead secondary" style="margin-top:8px">{html.escape(d["level"])}</div>'
            f'<div class="track" style="height:8px;margin-top:12px"><div style="width:{d["xp"] * 100:.0f}%"></div></div>'
            f'<div class="subhead" style="margin-top:12px">{html.escape(d["badges"])}</div></div>'
            f'<div class="title3 heading">Choose a topic</div><div class="table">{rows}</div>')


def spinner() -> str:
    spokes = "".join(
        f'<rect x="17" y="2" width="3" height="10" rx="1.5" fill="#3C3C43" opacity="{0.15 + 0.6 * i / 8:.2f}" transform="rotate({i * 45} 18.5 18.5)"/>'
        for i in range(8))
    return f'<svg class="spinner" width="37" height="37" viewBox="0 0 37 37">{spokes}</svg>'


def quiz_body(d: dict) -> str:
    parts = [f'<div class="quiz"><div class="subhead secondary">{html.escape(d["counter"])}</div>']
    if d["state"] == "question":
        buttons = ""
        for index, option in enumerate(OPTIONS):
            state = d["feedback"].get(index, "")
            icon = svg("checkmark.circle.fill" if state == "correct" else "xmark.circle.fill", 22) if state else ""
            buttons += f'<div class="answer body {state}">{icon}<span>{html.escape(option)}</span></div>'
        parts.append(f'<div class="track" style="height:4px;margin-top:10px;border-radius:2px"><div style="width:{d["progress"] * 100:.0f}%"></div></div>'
                     f'<div class="title3" style="margin-top:28px">{html.escape(QUESTION)}</div><div class="answers">{buttons}</div>')
    parts.append("</div>")
    if d["state"] == "loading":
        parts.append(spinner())
    return "".join(parts)


def alert_html(d: dict) -> str:
    if "alert" not in d:
        return ""
    title, lines, actions = d["alert"]
    message = "".join(f"<p>{html.escape(line)}</p>" for line in lines)
    buttons = "".join(f'<div class="{"cancel" if a == "Back" else ""}">{html.escape(a)}</div>' for a in actions)
    return f'<div class="dim"><div class="alert"><h2>{html.escape(title)}</h2><div class="msg">{message}</div><div class="actions">{buttons}</div></div></div>'


def preview_html(screen: Screen, device: Device, facts: Facts) -> str:
    d = screen.data
    if screen.scene == "Dashboard":
        nav = '<div class="nav">GamifyLearn</div>'
        body = dashboard_body(d)
    else:
        nav = (f'<div class="nav"><div class="back">{svg("chevron.right", 22, "style=\'transform:scaleX(-1)\'")}GamifyLearn</div>Computers</div>')
        body = quiz_body(d)
    frame = "island" if device.key == "iphone15pro" else "home"
    pill = '<div class="island-pill"></div>' if frame == "island" else ""
    indicator = '<div class="home-indicator"></div>' if device.bottom else ""
    status = (f'<div class="status" style="height:{device.status}px"><span>9:41</span><span>&#9679;&#9679;&#9679; 100%</span></div>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>GamifyLearn - {html.escape(screen.title)} - {device.name}</title>
<!-- Generated by scripts/generate_ui_docs.py from App/Resources/Main.storyboard. Do not edit. -->
<style>{css(facts)}</style></head>
<body>
<div class="phone {frame}"><div class="screen" style="width:{device.width}px;height:{device.height}px">
{pill}{status}{nav}<div class="content" style="padding-bottom:{device.bottom}px">{body}</div>{indicator}{alert_html(d)}
</div></div>
<div class="caption"><b>{html.escape(screen.title)}</b> &middot; {device.name} ({device.width} x {device.height} pt)<br>
Design preview, not a Simulator screenshot</div>
</body></html>
"""


def find_edge() -> str | None:
    for candidate in (shutil.which("msedge"), r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                      r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if candidate and Path(candidate).exists():
            return candidate
    return None


def screenshot(edge: str, page: Path, png: Path, window: tuple[int, int]) -> bool:
    """Headless Edge capture. Each capture gets its own profile: Edge hands a request to any instance
    already running with the same profile and exits without writing the file."""
    png.unlink(missing_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="edge-", dir=EDGE_PROFILES))
    command = [edge, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
               "--force-device-scale-factor=1", f"--user-data-dir={profile}",
               f"--screenshot={png}", f"--window-size={window[0]},{window[1]}", page.resolve().as_uri()]
    subprocess.run(command, check=False, capture_output=True, timeout=120)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not (png.exists() and png.stat().st_size > 0):
        time.sleep(0.5)  # the launcher can exit before the headless renderer has written the file
    return png.exists() and png.stat().st_size > 0


# ---------------------------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------------------------

def md_table(headers: list[str], rows: list[list[str]]) -> str:
    def cell(value: str) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def element_table(facts: Facts, scene: ET.Element) -> str:
    rows = []
    for element in facts.scene_views(scene):
        constraints = "<br>".join(facts.constraint_text(c, element.get("id")) for c in facts.constraints_for(element.get("id")))
        rows.append([f"{facts.label(element.get('id'))} `{element.get('id')}`", facts.cls(element), facts.identifier(element),
                     constraints or "(managed by parent)", facts.text_style(element), facts.colours(element)])
    return md_table(["Element", "Class", "Outlet / identifier", "Constraints (pt)", "Text style", "Named colour"], rows)


def constraint_table(facts: Facts, scene: ET.Element) -> str:
    ids = {e.get("id") for e in scene.iter() if e.get("id")}
    rows = []
    for c in facts.board.constraints:
        if c.id not in ids:
            continue
        relation = {"equal": "=", "greaterThanOrEqual": ">=", "lessThanOrEqual": "<="}[c.relation]
        rows.append([f"`{c.id}`", f"{facts.label(c.first)} `{c.first}`", c.first_attr, relation,
                     f"{facts.label(c.second)} `{c.second}`" if c.second else "-", c.second_attr or "-",
                     f"{c.constant:g}", str(c.priority)])
    return md_table(["Id", "Item", "Attribute", "Relation", "Second item", "Attribute", "Constant", "Priority"], rows)


def build_markdown(facts: Facts, pngs: dict[str, bool]) -> str:
    board = facts.board
    scenes = {s.find("./objects/*").get("userLabel") or "Navigation Controller": s for s in board.scenes()}
    out = ["# GamifyLearn UI layouts", "",
           "> Generated by `scripts/generate_ui_docs.py` from `App/Resources/Main.storyboard` and `Assets.xcassets`.",
           "> Do not edit by hand: change the storyboard and run `python scripts/generate_ui_docs.py`.", "",
           "Every screen below is defined entirely in `Main.storyboard` (UIKit, Auto Layout). Swift only fills in text, "
           "colours and images of these existing views.", "",
           "## Overview", "",
           *[f"![All screens on {d.name}](ui/overview-{d.key}.png)" for d in DEVICES if pngs.get(f"overview-{d.key}")], "",
           "Open `docs/ui/index.html` in a browser for the full-size gallery.", "",
           "## Devices", "",
           md_table(["Device", "Points", "Status bar + nav bar", "Bottom inset", "Content width (24 pt margins)"],
                    [[d.name, f"{d.width} x {d.height}", f"{d.status} + {NAV_HEIGHT} = {d.status + NAV_HEIGHT} pt", f"{d.bottom} pt",
                      f"{d.width - 48} pt"] for d in DEVICES]), "",
           "The storyboard is authored at iPhone 15 Pro size (`<device id=\"retina6_12\"/>`); the frames in the wireframes are "
           "for that device. Because every constraint is relative (margins to the safe area, chained vertical spacing, "
           "self-sizing rows), on iPhone SE only the widths shrink by 18 pt and the safe area starts at 64 pt instead of 103 pt. "
           "The Quiz scene scrolls and the topic table scrolls, so nothing is clipped at the largest accessibility text sizes.", "",
           "## Previews", "",
           "> **Design previews, not Simulator screenshots.** The PNGs are HTML/CSS mock-ups rendered with Microsoft Edge "
           "headless on Windows at the exact point sizes, using the storyboard's constants and the asset-catalog colours "
           "(light appearance). SF Symbols and the San Francisco font are approximated.", "",
           "### Replacing them with real Simulator screenshots (on a Mac)", "",
           "1. `brew install xcodegen && xcodegen generate && open GamifyLearn.xcodeproj`",
           "2. Run on the *iPhone 15 Pro* simulator, navigate to each state below, then for each one run:",
           "   `xcrun simctl io booted screenshot docs/ui/<screen>-iphone15pro.png`",
           "3. Repeat on the *iPhone SE (3rd generation)* simulator with the `-iphonese.png` suffix.",
           "4. For the offline error alert, disable the Mac's network before opening a topic. Commit the PNGs; the markdown links stay the same.",
           ""]
    for screen in SCREENS:
        out += [f"## {screen.title}", "", screen.description, ""]
        images = []
        for device in DEVICES:
            name = f"{screen.key}-{device.key}"
            images.append(f"[![{screen.title} on {device.name}](ui/{name}.png)](ui/{name}.html)" if pngs.get(name)
                          else f"[{screen.title} on {device.name} (HTML)](ui/{name}.html)")
        out += [" ".join(images), "", "_Design previews, not Simulator screenshots._", "",
                "**Wireframe (storyboard ids):**", "", "```text", wireframe(screen, facts), "```", ""]
        if screen.key in {"dashboard-new", "quiz-question"}:
            out += [f"**Elements of the {screen.scene} scene:**", "", element_table(facts, scenes[screen.scene]), ""]
        else:
            out += [f"Elements: see the table under *{'Dashboard - new learner' if screen.scene == 'Dashboard' else 'Quiz - question'}*; "
                    "this state changes only runtime text, colour, image or hidden flags.", ""]
    out += ["## Scene reference (generated from the storyboard)", ""]
    for name, scene in scenes.items():
        controller = scene.find("./objects/*")
        out += [f"### {name} scene", "", f"Controller: `{facts.cls(controller)}` `{controller.get('id')}`"
                + (f", storyboard id `{controller.get('storyboardIdentifier')}`" if controller.get("storyboardIdentifier") else ""), ""]
        segues = [f"`{s.get('kind')}`{' ' + s.get('relationship') if s.get('relationship') else ''} -> {facts.label(s.get('destination')) if s.get('destination') in board.by_id and board.by_id[s.get('destination')].get('key') else board.by_id[s.get('destination')].get('userLabel')}"
                  + (f" (identifier `{s.get('identifier')}`)" if s.get("identifier") else "") for s in controller.iter("segue")]
        if segues:
            out += ["Segues: " + "; ".join(segues), ""]
        root = controller.find("./view[@key='view']")
        if root is None:
            out += ["(Container controller, no views of its own.)", ""]
            continue
        out += ["View hierarchy:", "", "```text", *facts.hierarchy(root), "```", "", "Constraints:", "",
                constraint_table(facts, scene), ""]
    return "\n".join(out)


OVERVIEW_WINDOW = (1160, 1140)


def gallery_html(devices: list[Device], overview: bool = False) -> str:
    """All screens side by side. `overview=True` is the compact 4 x 2 sheet exported as a PNG."""
    sections = []
    for device in devices:
        cards = "".join(
            f'<figure><a href="{s.key}-{device.key}.html"><img src="{s.key}-{device.key}.png" alt="{html.escape(s.title)}"></a>'
            f"<figcaption>{html.escape(s.title)}</figcaption></figure>" for s in SCREENS)
        sections.append(f"<h2>{device.name} &middot; {device.width} x {device.height} pt</h2><div class=\"grid\">{cards}</div>")
    width = 260 if overview else 300
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>GamifyLearn UI previews</title>
<!-- Generated by scripts/generate_ui_docs.py. Do not edit. -->
<style>
body {{ margin: 0; padding: 24px 28px; background: #E5E7EB; font-family: "Segoe UI", system-ui, sans-serif; color: #111827; }}
h1 {{ font-size: 22px; margin: 0 0 4px; }} h2 {{ font-size: 16px; margin: 18px 0 8px; }}
.note {{ font-size: 13px; color: #4B5563; margin: 0; }}
.grid {{ display: grid; grid-template-columns: repeat(4, {width}px); gap: 8px 14px; }}
figure {{ margin: 0; }} img {{ width: {width}px; display: block; }}
figcaption {{ font-size: 12px; text-align: center; margin-top: -10px; font-weight: 600; }}
</style></head><body>
<h1>GamifyLearn UI layouts</h1>
<p class="note">Design previews generated from Main.storyboard, not Simulator screenshots.</p>
{''.join(sections)}
</body></html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-png", action="store_true", help="skip the Edge headless PNG export")
    args = parser.parse_args()

    facts = Facts(load_storyboard(MAIN_STORYBOARD))
    UI_DIR.mkdir(parents=True, exist_ok=True)
    edge = None if args.no_png else find_edge()
    EDGE_PROFILES.mkdir(parents=True, exist_ok=True)
    if not args.no_png and edge is None:
        print("Microsoft Edge not found: writing HTML only")
    pngs: dict[str, bool] = {}
    for screen in SCREENS:
        for device in DEVICES:
            name = f"{screen.key}-{device.key}"
            page = UI_DIR / f"{name}.html"
            page.write_text(preview_html(screen, device, facts), encoding="utf-8", newline="\n")
            png = UI_DIR / f"{name}.png"
            if edge:
                pngs[name] = screenshot(edge, page, png, device.window)
                print(f"{'wrote' if pngs[name] else 'FAILED'} {png.relative_to(ROOT)}")
            else:
                pngs[name] = png.exists()
    (UI_DIR / "index.html").write_text(gallery_html(DEVICES), encoding="utf-8", newline="\n")
    for device in DEVICES:
        page = UI_DIR / f"overview-{device.key}.html"
        page.write_text(gallery_html([device], overview=True), encoding="utf-8", newline="\n")
        name = f"overview-{device.key}"
        if edge:
            pngs[name] = screenshot(edge, page, UI_DIR / f"{name}.png", OVERVIEW_WINDOW)
            print(f"{'wrote' if pngs[name] else 'FAILED'} docs/ui/{name}.png")
        else:
            pngs[name] = (UI_DIR / f"{name}.png").exists()
    shutil.rmtree(EDGE_PROFILES, ignore_errors=True)
    (DOCS / "UI_LAYOUTS.md").write_text(build_markdown(facts, pngs), encoding="utf-8", newline="\n")
    print(f"wrote {(DOCS / 'UI_LAYOUTS.md').relative_to(ROOT)}")
    return 0 if all(pngs.values()) or args.no_png else 1


if __name__ == "__main__":
    sys.exit(main())
