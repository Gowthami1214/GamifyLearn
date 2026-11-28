#!/usr/bin/env python3
"""Static checks for GamifyLearn's storyboards and their Swift counterparts.

Runs anywhere Python 3 runs (no Xcode needed). It cannot replace `ibtool`, but it catches the
mistakes that are easy to make when a storyboard is written by hand:

 1. well-formed XML, unique ids, every reference (outlet, collection, action, segue, constraint,
    layout guide, initial controller) resolves;
 2. segue `ShowQuizSegue` and reuse identifier `TopicCell` exist and match the Swift code;
 3. every @IBOutlet / outlet collection / @IBAction has exactly one matching storyboard connection
    and vice versa (the answer collection must hold exactly 4 buttons, tags 0-3);
 4. every customClass exists in Swift and uses customModule="GamifyLearn" + customModuleProvider;
 5. every label/button uses a Dynamic Type text style with automatic font adjustment, every colour
    is a named asset (or a declared system colour / clear / white), every view is fully constrained,
    the spec'd constraint constants are present, and each frame agrees with its required
    constraints (so Interface Builder will not report misplaced views);
 6. no programmatic UI in App/Sources;
 7. exits non-zero with a clear message on any failure.
"""
from __future__ import annotations

import json
import plistlib
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "App"
SOURCES = APP / "Sources"
RESOURCES = APP / "Resources"
MAIN_STORYBOARD = RESOURCES / "Main.storyboard"
LAUNCH_STORYBOARD = RESOURCES / "LaunchScreen.storyboard"
ASSETS = RESOURCES / "Assets.xcassets"
INFO_PLIST = RESOURCES / "Info.plist"
MODULE = "GamifyLearn"

VIEW_TAGS = {
    "view", "label", "button", "imageView", "tableView", "tableViewCell", "tableViewCellContentView",
    "stackView", "scrollView", "progressView", "activityIndicatorView", "navigationBar", "textField",
    "switch", "collectionView", "segmentedControl", "textView",
}
CONTROLLER_TAGS = {"viewController", "navigationController", "tableViewController"}
INTRINSIC_WIDTH = {"label", "button", "activityIndicatorView", "stackView", "switch", "segmentedControl"}
INTRINSIC_HEIGHT = INTRINSIC_WIDTH | {"progressView", "textField"}
HORIZONTAL = {"leading", "trailing", "left", "right", "centerX", "width"}
VERTICAL = {"top", "bottom", "centerY", "height", "firstBaseline", "lastBaseline"}
H_POSITION = {"leading", "trailing", "left", "right", "centerX"}
V_POSITION = {"top", "bottom", "centerY", "firstBaseline", "lastBaseline"}
H_EDGES = ({"leading", "left"}, {"trailing", "right"})
V_EDGES = ({"top"}, {"bottom"})
ALLOWED_RAW_COLORS = {("0.0", "0.0"), ("1", "1")}  # (white, alpha): clear and pure white
DEVICES = {"retina6_12": dict(width=393, height=852, status=59, nav=44, bottom=34)}
BUILTIN_OUTLETS = {"dataSource", "delegate", "view"}

# Section 6 of the brief: constraint constants that must exist (first, attr, second, attr, constant).
REQUIRED_CONSTRAINTS = [
    ("DSB-cd-prg", "top", "DSB-sa-gde", "top", 16),
    ("DSB-cd-prg", "leading", "DSB-sa-gde", "leading", 24),
    ("DSB-sa-gde", "trailing", "DSB-cd-prg", "trailing", 24),
    ("DSB-lb-sts", "top", "DSB-cd-prg", "top", 20),
    ("DSB-lb-lvl", "top", "DSB-lb-sts", "bottom", 8),
    ("DSB-pv-xpb", "top", "DSB-lb-lvl", "bottom", 12),
    ("DSB-pv-xpb", "height", None, None, 8),
    ("DSB-lb-bdg", "top", "DSB-pv-xpb", "bottom", 12),
    ("DSB-cd-prg", "bottom", "DSB-lb-bdg", "bottom", 20),
    ("DSB-lb-hdg", "top", "DSB-cd-prg", "bottom", 24),
    ("DSB-lb-hdg", "leading", "DSB-sa-gde", "leading", 24),
    ("DSB-sa-gde", "trailing", "DSB-lb-hdg", "trailing", 24),
    ("DSB-tv-tpc", "top", "DSB-lb-hdg", "bottom", 8),
    ("DSB-tv-tpc", "leading", "DSB-sa-gde", "leading", 0),
    ("DSB-sa-gde", "trailing", "DSB-tv-tpc", "trailing", 0),
    ("DSB-sa-gde", "bottom", "DSB-tv-tpc", "bottom", 0),
    ("QIZ-sv-scr", "top", "QIZ-sa-gde", "top", 0),
    ("QIZ-sv-scr", "leading", "QIZ-sa-gde", "leading", 0),
    ("QIZ-sa-gde", "trailing", "QIZ-sv-scr", "trailing", 0),
    ("QIZ-sa-gde", "bottom", "QIZ-sv-scr", "bottom", 0),
    ("QIZ-vw-cnt", "width", "QIZ-lg-frm", "width", 0),
    ("QIZ-lb-num", "top", "QIZ-vw-cnt", "top", 20),
    ("QIZ-pv-prg", "top", "QIZ-lb-num", "bottom", 10),
    ("QIZ-pv-prg", "leading", "QIZ-vw-cnt", "leading", 24),
    ("QIZ-vw-cnt", "trailing", "QIZ-pv-prg", "trailing", 24),
    ("QIZ-lb-num", "leading", "QIZ-vw-cnt", "leading", 24),
    ("QIZ-vw-cnt", "trailing", "QIZ-lb-num", "trailing", 24),
    ("QIZ-lb-qst", "top", "QIZ-pv-prg", "bottom", 28),
    ("QIZ-lb-qst", "leading", "QIZ-vw-cnt", "leading", 24),
    ("QIZ-vw-cnt", "trailing", "QIZ-lb-qst", "trailing", 24),
    ("QIZ-vw-cnt", "height", "QIZ-lg-frm", "height", 0),
    ("TPC-cd-row", "leading", "TPC-cv-cnt", "leading", 24),
    ("TPC-cv-cnt", "trailing", "TPC-cd-row", "trailing", 24),
    ("TPC-cd-row", "top", "TPC-cv-cnt", "top", 6),
    ("TPC-cv-cnt", "bottom", "TPC-cd-row", "bottom", 6),
    ("QIZ-st-ans", "top", "QIZ-lb-qst", "bottom", 24),
    ("QIZ-st-ans", "leading", "QIZ-vw-cnt", "leading", 24),
    ("QIZ-vw-cnt", "trailing", "QIZ-st-ans", "trailing", 24),
    ("QIZ-vw-cnt", "bottom", "QIZ-st-ans", "bottom", 24),
    ("QIZ-ai-lod", "centerX", "QIZ-sa-gde", "centerX", 0),
    ("QIZ-ai-lod", "centerY", "QIZ-sa-gde", "centerY", 0),
]
REQUIRED_ACCESSIBILITY_IDS = {
    "dashboard.topicsTable", "quiz.answer0", "quiz.answer1", "quiz.answer2", "quiz.answer3", "quiz.question",
}

FORBIDDEN_UI_PATTERNS = [
    (r"\baddSubview\s*\(", "addSubview"),
    (r"\bNSLayoutConstraint\b", "NSLayoutConstraint"),
    (r"\.\w*[aA]nchor\b", ".anchor"),
    (r"\bconstraint\s*\(", "constraint("),
    (r"\btranslatesAutoresizingMaskIntoConstraints\b", "translatesAutoresizingMaskIntoConstraints"),
    (r"\bUIStackView\s*\(", "UIStackView("),
    (r"\bUILabel\s*\(", "UILabel("),
    (r"\bUIButton\s*\(", "UIButton("),
    (r"\bUIImageView\s*\(", "UIImageView("),
    (r"\bUITableViewCell\s*\(", "UITableViewCell("),
    (r"\bUIView\s*\(\s*frame\s*:", "UIView(frame:"),
    (r"\boverride\s+func\s+layoutSubviews\b", "layoutSubviews override"),
    (r"\bimport\s+SwiftUI\b", "import SwiftUI"),
    (r"\bUINib\s*\(", "UINib("),
]


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.passed: list[str] = []

    def check(self, ok: bool, label: str, problems: list[str] | None = None) -> None:
        if ok:
            self.passed.append(label)
        else:
            self.errors.extend(f"{label}: {p}" for p in (problems or ["failed"]))

    def section(self, label: str, problems: list[str]) -> None:
        self.check(not problems, label, problems)


# ---------------------------------------------------------------------------------------------
# Storyboard model (also used by generate_ui_docs.py)
# ---------------------------------------------------------------------------------------------

@dataclass
class Constraint:
    id: str
    owner: str
    first: str
    first_attr: str
    second: str | None
    second_attr: str | None
    relation: str
    constant: float
    multiplier: float
    priority: int


@dataclass
class Storyboard:
    path: Path
    tree: ET.ElementTree
    root: ET.Element
    parents: dict[ET.Element, ET.Element]
    by_id: dict[str, ET.Element]
    duplicate_ids: list[str]
    constraints: list[Constraint] = field(default_factory=list)

    def name_of(self, element_id: str | None) -> str:
        if element_id is None:
            return "-"
        element = self.by_id.get(element_id)
        if element is None:
            return element_id
        label = element.get("userLabel") or element.get("key") or element.get("text") or element.tag
        return f"{label} ({element_id})"

    def parent(self, element: ET.Element) -> ET.Element | None:
        return self.parents.get(element)

    def parent_view(self, element: ET.Element) -> ET.Element | None:
        node = self.parent(element)
        while node is not None and node.tag not in VIEW_TAGS:
            node = self.parent(node)
        return node

    def controller_of(self, element: ET.Element) -> ET.Element | None:
        node: ET.Element | None = element
        while node is not None and node.tag not in CONTROLLER_TAGS:
            node = self.parent(node)
        return node

    def scenes(self) -> list[ET.Element]:
        return self.root.findall("./scenes/scene")


def parse_multiplier(raw: str | None) -> float:
    if not raw:
        return 1.0
    if ":" in raw:
        a, b = raw.split(":", 1)
        return float(a) / float(b)
    return float(raw)


def load_storyboard(path: Path) -> Storyboard:
    tree = ET.parse(path)
    root = tree.getroot()
    parents = {child: parent for parent in root.iter() for child in parent}
    by_id: dict[str, ET.Element] = {}
    duplicates: list[str] = []
    for element in root.iter():
        element_id = element.get("id")
        if element_id is None:
            continue
        if element_id in by_id:
            duplicates.append(element_id)
        by_id[element_id] = element
    board = Storyboard(path, tree, root, parents, by_id, duplicates)
    for list_element in root.iter("constraints"):
        owner = parents[list_element]
        for c in list_element.findall("constraint"):
            board.constraints.append(Constraint(
                id=c.get("id", "?"),
                owner=owner.get("id", "?"),
                first=c.get("firstItem") or owner.get("id", "?"),
                first_attr=c.get("firstAttribute", "?"),
                second=c.get("secondItem"),
                second_attr=c.get("secondAttribute"),
                relation=c.get("relation", "equal"),
                constant=float(c.get("constant", "0")),
                multiplier=parse_multiplier(c.get("multiplier")),
                priority=int(float(c.get("priority", "1000"))),
            ))
    return board


# ---------------------------------------------------------------------------------------------
# Swift model
# ---------------------------------------------------------------------------------------------

@dataclass
class SwiftDecls:
    classes: set[str] = field(default_factory=set)
    outlets: dict[str, dict[str, str]] = field(default_factory=dict)       # class -> name -> type
    collections: dict[str, dict[str, str]] = field(default_factory=dict)   # class -> name -> element type
    actions: dict[str, set[str]] = field(default_factory=dict)             # class -> selectors
    text: str = ""


def strip_comments(source: str) -> str:
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    return re.sub(r"//[^\n]*", "", source)


def load_swift(directory: Path) -> SwiftDecls:
    decls = SwiftDecls()
    texts = []
    owner_pattern = re.compile(r"\b(?:class|extension)\s+(\w+)")
    for file in sorted(directory.rglob("*.swift")):
        source = strip_comments(file.read_text(encoding="utf-8"))
        texts.append(source)
        decls.classes.update(re.findall(r"\bclass\s+(\w+)\s*[:{]", source))
        owners = [(m.start(), m.group(1)) for m in owner_pattern.finditer(source)]

        def owner_at(position: int) -> str:
            current = "?"
            for start, name in owners:
                if start < position:
                    current = name
            return current

        for m in re.finditer(r"@IBOutlet\b[^\n]*?\bvar\s+(\w+)\s*:\s*([^\n=]+)", source):
            name, type_text = m.group(1), m.group(2).strip()
            array = re.match(r"\[\s*(\w+)\s*\]", type_text)
            target = decls.collections if array else decls.outlets
            target.setdefault(owner_at(m.start()), {})[name] = array.group(1) if array else type_text.rstrip("!?")
        for m in re.finditer(r"@IBAction\b[^\n]*?\bfunc\s+(\w+)\s*\(([^)]*)\)", source):
            params = [p for p in m.group(2).split(",") if p.strip()]
            selector = m.group(1)
            if params:
                first_label = params[0].split(":")[0].split()[0]
                selector += ":" if first_label == "_" else f"With{first_label[0].upper()}{first_label[1:]}:"
                selector += "".join(p.split(":")[0].split()[0] + ":" for p in params[1:])
            decls.actions.setdefault(owner_at(m.start()), set()).add(selector)
    decls.text = "\n".join(texts)
    return decls


def asset_colors() -> set[str]:
    return {p.name[: -len(".colorset")] for p in ASSETS.glob("*.colorset")}


# ---------------------------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------------------------

def check_references(board: Storyboard) -> list[str]:
    problems = [f"duplicate id '{i}'" for i in board.duplicate_ids]
    refs = []
    initial = board.root.get("initialViewController")
    if initial:
        refs.append(("initialViewController", initial))
    for tag in ("outlet", "outletCollection", "action", "segue"):
        for element in board.root.iter(tag):
            refs.append((f"{tag} {element.get('property') or element.get('selector') or element.get('identifier') or element.get('id')}", element.get("destination")))
    for element in board.root.iter("tableViewCellContentView"):
        refs.append(("tableViewCellContentView.tableViewCell", element.get("tableViewCell")))
    for c in board.constraints:
        refs.append((f"constraint {c.id}", c.first))
        if c.second:
            refs.append((f"constraint {c.id}", c.second))
    for label, target in refs:
        if not target or target not in board.by_id:
            problems.append(f"{label} points to missing id '{target}'")
    valid_attrs = HORIZONTAL | VERTICAL | {"leadingMargin", "trailingMargin", "topMargin", "bottomMargin"}
    for c in board.constraints:
        for attr in (c.first_attr, c.second_attr):
            if attr is not None and attr not in valid_attrs:
                problems.append(f"constraint {c.id} has unknown attribute '{attr}'")
        if c.relation not in {"equal", "greaterThanOrEqual", "lessThanOrEqual"}:
            problems.append(f"constraint {c.id} has unknown relation '{c.relation}'")
    return problems


def check_identifiers(board: Storyboard, swift: SwiftDecls) -> list[str]:
    problems = []
    segues = [s for s in board.root.iter("segue") if s.get("kind") == "show"]
    if [s.get("identifier") for s in segues] != ["ShowQuizSegue"]:
        problems.append(f"expected exactly one show segue 'ShowQuizSegue', found {[s.get('identifier') for s in segues]}")
    for segue in segues:
        source = board.controller_of(segue)
        target = board.by_id.get(segue.get("destination", ""))
        if source is None or source.get("customClass") != "DashboardViewController":
            problems.append("ShowQuizSegue must start at the Dashboard scene")
        if target is None or target.get("customClass") != "QuizViewController":
            problems.append("ShowQuizSegue must end at the Quiz scene")
    if '"ShowQuizSegue"' not in swift.text:
        problems.append("segue identifier 'ShowQuizSegue' is not referenced in Swift")
    if "performSegue(withIdentifier:" not in swift.text:
        problems.append("Swift never calls performSegue(withIdentifier:)")

    initial = board.by_id.get(board.root.get("initialViewController", ""))
    if initial is None or initial.tag != "navigationController":
        problems.append("initial view controller must be the navigation controller")
    roots = [s for s in board.root.iter("segue") if s.get("relationship") == "rootViewController"]
    if len(roots) != 1 or board.by_id.get(roots[0].get("destination", ""), ET.Element("x")).get("customClass") != "DashboardViewController":
        problems.append("navigation controller rootViewController relationship must point at the Dashboard")

    cells = list(board.root.iter("tableViewCell"))
    if [c.get("reuseIdentifier") for c in cells] != ["TopicCell"]:
        problems.append(f"expected one prototype cell 'TopicCell', found {[c.get('reuseIdentifier') for c in cells]}")
    for cell in cells:
        if cell.get("customClass") != "TopicCell":
            problems.append("prototype cell must use customClass TopicCell")
    if not re.search(r'reuseIdentifier\s*=\s*"TopicCell"', swift.text) or "dequeueReusableCell(withIdentifier:" not in swift.text:
        problems.append("Swift must dequeue the cell with identifier 'TopicCell'")

    ids = {a.get("identifier") for a in board.root.iter("accessibility") if a.get("identifier")}
    missing = REQUIRED_ACCESSIBILITY_IDS - ids
    if missing:
        problems.append(f"missing accessibility identifiers {sorted(missing)}")
    return problems


def check_connections(board: Storyboard, swift: SwiftDecls) -> list[str]:
    problems = []
    found_outlets: dict[str, set[str]] = {}
    found_collections: dict[str, dict[str, list[ET.Element]]] = {}
    found_actions: dict[str, set[str]] = {}

    for connections in board.root.iter("connections"):
        source = board.parent(connections)
        source_class = source.get("customClass") if source is not None else None
        for outlet in connections.findall("outlet"):
            prop = outlet.get("property")
            if not source_class:
                if prop not in BUILTIN_OUTLETS:
                    problems.append(f"outlet '{prop}' on {board.name_of(source.get('id'))} has no custom class")
                continue
            if prop in BUILTIN_OUTLETS and prop not in swift.outlets.get(source_class, {}):
                continue
            if prop in found_outlets.setdefault(source_class, set()):
                problems.append(f"outlet {source_class}.{prop} is connected more than once")
            found_outlets[source_class].add(prop)
        for collection in connections.findall("outletCollection"):
            found_collections.setdefault(source_class or "?", {}).setdefault(collection.get("property"), []).append(
                board.by_id.get(collection.get("destination", ""), ET.Element("missing")))
        for action in connections.findall("action"):
            target = board.by_id.get(action.get("destination", ""))
            target_class = target.get("customClass") if target is not None else None
            found_actions.setdefault(target_class or "?", set()).add(action.get("selector"))
            if action.get("eventType") != "touchUpInside" and source is not None and source.tag == "button":
                problems.append(f"action {action.get('selector')} on {board.name_of(source.get('id'))} must use Touch Up Inside")

    storyboard_classes = {e.get("customClass") for e in board.root.iter() if e.get("customClass", "").strip() and not e.get("customClass").startswith("UI")}
    for cls in storyboard_classes:
        for name in swift.outlets.get(cls, {}):
            if name not in found_outlets.get(cls, set()):
                problems.append(f"@IBOutlet {cls}.{name} has no storyboard connection")
        for name in found_outlets.get(cls, set()):
            if name not in swift.outlets.get(cls, {}):
                problems.append(f"storyboard outlet {cls}.{name} has no @IBOutlet in Swift")
        for name in swift.collections.get(cls, {}):
            if name not in found_collections.get(cls, {}):
                problems.append(f"@IBOutlet collection {cls}.{name} has no storyboard outletCollection")
        for name, members in found_collections.get(cls, {}).items():
            if name not in swift.collections.get(cls, {}):
                problems.append(f"storyboard outletCollection {cls}.{name} has no Swift array outlet")
        for selector in swift.actions.get(cls, set()):
            if selector not in found_actions.get(cls, set()):
                problems.append(f"@IBAction {cls}.{selector} is not connected in the storyboard")
        for selector in found_actions.get(cls, set()):
            if selector not in swift.actions.get(cls, set()):
                problems.append(f"storyboard action {cls}.{selector} has no @IBAction in Swift")

    answers = found_collections.get("QuizViewController", {}).get("answerButtons", [])
    if len(answers) != 4 or any(b.tag != "button" for b in answers):
        problems.append(f"answerButtons must contain exactly 4 buttons, found {len(answers)}")
    if sorted(int(b.get("tag", "0")) for b in answers) != [0, 1, 2, 3]:
        problems.append("answer buttons must have tags 0, 1, 2, 3")
    for button in answers:
        actions = [a for a in button.findall("./connections/action") if a.get("selector") == "answerTapped:"]
        if len(actions) != 1:
            problems.append(f"{board.name_of(button.get('id'))} must send answerTapped: exactly once")
        height = [c for c in board.constraints if c.first == button.get("id") and c.first_attr == "height" and c.second is None]
        if not height or height[0].constant < 54 or height[0].relation != "greaterThanOrEqual":
            problems.append(f"{board.name_of(button.get('id'))} needs a height >= 54 constraint")
    stack = board.by_id.get("QIZ-st-ans")
    if stack is None or [b.get("id") for b in stack.findall("./subviews/button")] != [b.get("id") for b in answers]:
        problems.append("the four answer buttons must live inside answersStackView in the storyboard")
    elif stack.get("axis") != "vertical" or float(stack.get("spacing", "0")) != 12:
        problems.append("answersStackView must be vertical with spacing 12")
    return problems


def check_custom_classes(board: Storyboard, swift: SwiftDecls) -> list[str]:
    problems = []
    for element in board.root.iter():
        cls = element.get("customClass")
        if not cls or cls.startswith("UI"):
            continue
        if cls not in swift.classes:
            problems.append(f"customClass '{cls}' ({element.get('id')}) is not defined in App/Sources")
        if element.get("customModule") != MODULE or element.get("customModuleProvider") != "target":
            problems.append(f"customClass '{cls}' ({element.get('id')}) must set customModule=\"{MODULE}\" customModuleProvider=\"target\"")
    return problems


def check_typography_and_colors(board: Storyboard, colors: set[str]) -> list[str]:
    problems = []
    for label in board.root.iter("label"):
        font = label.find("fontDescription")
        if font is None or not font.get("style"):
            problems.append(f"{board.name_of(label.get('id'))} must use a text style font")
        if label.get("adjustsFontForContentSizeCategory") != "YES":
            problems.append(f"{board.name_of(label.get('id'))} must set adjustsFontForContentSizeCategory=YES")
    for button in board.root.iter("button"):
        fonts = button.findall("fontDescription") + button.findall("./buttonConfiguration/fontDescription")
        if not fonts or any(not f.get("style") for f in fonts):
            problems.append(f"{board.name_of(button.get('id'))} must use a text style font")
        adjusts = any(a.get("keyPath") == "titleLabel.adjustsFontForContentSizeCategory" and a.get("value") == "YES"
                      for a in button.iter("userDefinedRuntimeAttribute"))
        if not adjusts:
            problems.append(f"{board.name_of(button.get('id'))} must adjust its font for content size category")

    resources = board.root.find("resources")
    declared_named = {c.get("name") for c in resources.findall("namedColor")} if resources is not None else set()
    declared_system = {c.get("name") for c in resources.findall("systemColor")} if resources is not None else set()
    declared_images = {i.get("name") for i in resources.findall("image")} if resources is not None else set()
    for color in board.root.iter("color"):
        parent = board.parent(color)
        if parent is not None and parent.tag in {"namedColor", "systemColor"}:
            continue
        owner = board.parent_view(color)
        where = board.name_of(owner.get("id")) if owner is not None else "document"
        if color.get("name"):
            if color.get("name") not in colors:
                problems.append(f"colour '{color.get('name')}' on {where} is not in Assets.xcassets")
            if color.get("name") not in declared_named:
                problems.append(f"colour '{color.get('name')}' on {where} is missing from <resources>")
        elif color.get("systemColor"):
            if color.get("systemColor") not in declared_system:
                problems.append(f"system colour '{color.get('systemColor')}' on {where} is missing from <resources>")
        elif (color.get("white"), color.get("alpha")) not in ALLOWED_RAW_COLORS:
            problems.append(f"raw colour {color.attrib} on {where}: use a named asset colour")
    for element in board.root.iter():
        if element.get("image") and element.get("image") not in declared_images:
            problems.append(f"image '{element.get('image')}' on {board.name_of(element.get('id'))} is missing from <resources>")
    return problems


def is_autolayout_view(board: Storyboard, element: ET.Element) -> bool:
    return element.tag in VIEW_TAGS and element.get("translatesAutoresizingMaskIntoConstraints") == "NO"


def is_arranged_subview(board: Storyboard, element: ET.Element) -> bool:
    parent = board.parent_view(element)
    return parent is not None and parent.tag == "stackView"


def check_fully_constrained(board: Storyboard) -> list[str]:
    problems = []
    attrs: dict[str, set[str]] = {}
    for c in board.constraints:
        attrs.setdefault(c.first, set()).add(c.first_attr)
        if c.second and c.second_attr:
            attrs.setdefault(c.second, set()).add(c.second_attr)
    for element in board.root.iter():
        if not is_autolayout_view(board, element):
            continue
        view_id = element.get("id")
        used = attrs.get(view_id, set())
        name = board.name_of(view_id)
        intrinsic_w = element.tag in INTRINSIC_WIDTH or (element.tag == "imageView" and element.get("image"))
        intrinsic_h = element.tag in INTRINSIC_HEIGHT or (element.tag == "imageView" and element.get("image"))
        if element.tag == "stackView" and not element.findall("./subviews/*"):
            intrinsic_w = intrinsic_h = False
        if is_arranged_subview(board, element):
            if not (intrinsic_h or "height" in used):
                problems.append(f"{name}: arranged subview needs an intrinsic or explicit height")
            continue
        for axis, position, edges, size, intrinsic in (
            ("horizontal", H_POSITION, H_EDGES, "width", intrinsic_w),
            ("vertical", V_POSITION, V_EDGES, "height", intrinsic_h),
        ):
            if not used & position:
                problems.append(f"{name}: missing {axis} position constraint")
            sized = size in used or all(used & edge for edge in edges) or intrinsic
            if not sized:
                problems.append(f"{name}: {axis} size is ambiguous")
        if element.tag == "label" and element.get("numberOfLines") == "0":
            if not ("width" in used or all(used & edge for edge in H_EDGES)):
                problems.append(f"{name}: multi-line label needs both leading and trailing constraints to wrap")
    return problems


def check_required_constraints(board: Storyboard) -> list[str]:
    problems = []
    for first, first_attr, second, second_attr, constant in REQUIRED_CONSTRAINTS:
        if first not in board.by_id:
            continue
        match = [c for c in board.constraints if c.first == first and c.first_attr == first_attr
                 and c.second == second and c.second_attr == second_attr and abs(c.constant - constant) < 1e-6]
        if not match:
            problems.append(f"missing constraint {board.name_of(first)}.{first_attr} = {board.name_of(second)}.{second_attr} + {constant}")
    return problems


# ---- Frame consistency (simulates Interface Builder's "misplaced view" check) ----------------

def frame_of(element: ET.Element) -> tuple[float, float, float, float] | None:
    rect = element.find("rect")
    if rect is None:
        return None
    return tuple(float(rect.get(k, "0")) for k in ("x", "y", "width", "height"))  # type: ignore[return-value]


def absolute_frames(board: Storyboard) -> dict[str, tuple[float, float, float, float]]:
    device = board.root.find("device")
    metrics = DEVICES.get(device.get("id") if device is not None else "")
    frames: dict[str, tuple[float, float, float, float]] = {}

    def walk(element: ET.Element, origin: tuple[float, float]) -> None:
        for child in element:
            if child.tag in VIEW_TAGS:
                f = frame_of(child)
                if f is None:
                    continue
                absolute = (origin[0] + f[0], origin[1] + f[1], f[2], f[3])
                frames[child.get("id")] = absolute
                walk(child, (absolute[0], absolute[1]))
            elif child.tag in {"subviews", "prototypes"}:
                walk(child, origin)

    for controller in board.root.iter():
        if controller.tag not in CONTROLLER_TAGS:
            continue
        root_view = controller.find("./view[@key='view']")
        if root_view is None:
            continue
        rf = frame_of(root_view)
        frames[root_view.get("id")] = rf
        walk(root_view, (rf[0], rf[1]))
        guide = root_view.find("./viewLayoutGuide[@key='safeArea']")
        if guide is not None and metrics:
            top = metrics["status"] + (metrics["nav"] if controller.find("navigationItem") is not None else 0)
            frames[guide.get("id")] = (0.0, float(top), rf[2], rf[3] - top - metrics["bottom"])

    for scroll in board.root.iter("scrollView"):
        sf = frames.get(scroll.get("id"))
        if sf is None:
            continue
        children = [frames[c.get("id")] for c in scroll.findall("./subviews/*") if c.get("id") in frames]
        content_w = max([c[0] + c[2] - sf[0] for c in children] or [0])
        content_h = max([c[1] + c[3] - sf[1] for c in children] or [0])
        for guide in scroll.findall("viewLayoutGuide"):
            if guide.get("key") == "frameLayoutGuide":
                frames[guide.get("id")] = sf
            elif guide.get("key") == "contentLayoutGuide":
                frames[guide.get("id")] = (sf[0], sf[1], content_w, content_h)
    return frames


def attribute_value(frame: tuple[float, float, float, float], attr: str) -> float | None:
    x, y, w, h = frame
    return {
        "leading": x, "left": x, "trailing": x + w, "right": x + w, "centerX": x + w / 2, "width": w,
        "top": y, "bottom": y + h, "centerY": y + h / 2, "height": h,
    }.get(attr)


def check_frames(board: Storyboard) -> list[str]:
    problems = []
    frames = absolute_frames(board)
    tolerance = 0.01
    for c in board.constraints:
        first = frames.get(c.first)
        if first is None:
            continue
        lhs = attribute_value(first, c.first_attr)
        if c.second:
            second = frames.get(c.second)
            if second is None or c.second_attr is None:
                continue
            rhs_base = attribute_value(second, c.second_attr)
            if rhs_base is None or lhs is None:
                continue
            rhs = rhs_base * c.multiplier + c.constant
        else:
            if lhs is None:
                continue
            rhs = c.constant
        satisfied = {
            "equal": abs(lhs - rhs) <= tolerance,
            "greaterThanOrEqual": lhs >= rhs - tolerance,
            "lessThanOrEqual": lhs <= rhs + tolerance,
        }[c.relation]
        if not satisfied and c.priority >= 1000:
            problems.append(
                f"frame mismatch for constraint {c.id}: {board.name_of(c.first)}.{c.first_attr} = {lhs:g}, "
                f"expected {c.relation} {rhs:g} ({board.name_of(c.second)}.{c.second_attr} + {c.constant:g})")
    return problems


def check_forbidden_ui(directory: Path) -> list[str]:
    problems = []
    for file in sorted(directory.rglob("*.swift")):
        code = strip_comments(file.read_text(encoding="utf-8"))
        for number, line in enumerate(code.splitlines(), start=1):
            for pattern, label in FORBIDDEN_UI_PATTERNS:
                if re.search(pattern, line):
                    problems.append(f"{file.relative_to(ROOT)}:{number}: programmatic UI '{label}' -> {line.strip()}")
    return problems


def check_info_plist() -> list[str]:
    problems = []
    with INFO_PLIST.open("rb") as handle:
        info = plistlib.load(handle)
    if info.get("UIMainStoryboardFile") != "Main":
        problems.append("UIMainStoryboardFile must be 'Main'")
    if info.get("UILaunchStoryboardName") != "LaunchScreen":
        problems.append("UILaunchStoryboardName must be 'LaunchScreen'")
    if info.get("UISupportedInterfaceOrientations") != ["UIInterfaceOrientationPortrait"]:
        problems.append("only portrait orientation is allowed")
    if "NSAppTransportSecurity" in info:
        problems.append("App Transport Security exceptions are not allowed")
    configs = info.get("UIApplicationSceneManifest", {}).get("UISceneConfigurations", {}).get("UIWindowSceneSessionRoleApplication", [])
    if not configs or not configs[0].get("UISceneDelegateClassName", "").endswith("SceneDelegate") or configs[0].get("UISceneStoryboardFile") != "Main":
        problems.append("scene manifest must use SceneDelegate and the Main storyboard")
    return problems


def check_assets(colors: set[str]) -> list[str]:
    required = {"AccentColor", "AnswerCorrect", "AnswerIncorrect", "SurfaceCard", "ScreenBackground",
                "TopicBlue", "TopicPurple", "TopicGreen", "TopicOrange", "TopicRed"}
    problems = [f"missing colour asset {name}" for name in sorted(required - colors)]
    for name in sorted(colors):
        data = json.loads((ASSETS / f"{name}.colorset" / "Contents.json").read_text(encoding="utf-8"))
        has_dark = any(a.get("value") == "dark" for entry in data.get("colors", []) for a in entry.get("appearances", []))
        if not has_dark:
            problems.append(f"colour asset {name} has no dark variant")
    if not (ASSETS / "AppIcon.appiconset" / "Contents.json").exists():
        problems.append("AppIcon.appiconset is missing")
    swift_colors = set(re.findall(r'"(\w+)"', (SOURCES / "Views" / "Theme.swift").read_text(encoding="utf-8")))
    for name in swift_colors & {n for n in swift_colors if n[0].isupper()}:
        if name not in colors:
            problems.append(f"Theme.swift refers to colour '{name}' that is not in Assets.xcassets")
    return problems


def main() -> int:
    report = Report()
    swift = load_swift(SOURCES)
    colors = asset_colors()
    boards = []
    for path in (MAIN_STORYBOARD, LAUNCH_STORYBOARD):
        try:
            boards.append(load_storyboard(path))
            report.check(True, f"{path.name}: well-formed XML")
        except (ET.ParseError, OSError) as error:
            report.check(False, f"{path.name}: well-formed XML", [str(error)])
    if len(boards) == 2:
        main_board, launch_board = boards
        for board in boards:
            report.section(f"{board.path.name}: ids unique and references resolve", check_references(board))
            report.section(f"{board.path.name}: text styles, Dynamic Type and named colours", check_typography_and_colors(board, colors))
            report.section(f"{board.path.name}: every view fully constrained", check_fully_constrained(board))
            report.section(f"{board.path.name}: frames agree with constraints", check_frames(board))
            report.section(f"{board.path.name}: custom classes exist with module {MODULE}", check_custom_classes(board, swift))
        report.section("Main.storyboard: segue / cell identifiers match Swift", check_identifiers(main_board, swift))
        report.section("Main.storyboard: outlets, collections and actions match Swift", check_connections(main_board, swift))
        report.section("Main.storyboard: spec constraint constants present", check_required_constraints(main_board))
        report.check(launch_board.root.get("launchScreen") == "YES", "LaunchScreen.storyboard: marked as launch screen")
    report.section("Info.plist: storyboard, scene and ATS settings", check_info_plist())
    report.section("Assets.xcassets: required colours with dark variants", check_assets(colors))
    report.section("App/Sources: no programmatic UI", check_forbidden_ui(SOURCES))

    for label in report.passed:
        print(f"PASS  {label}")
    for error in report.errors:
        print(f"FAIL  {error}")
    if report.errors:
        print(f"\nvalidate_storyboard: {len(report.errors)} problem(s) found")
        return 1
    print(f"\nvalidate_storyboard: all {len(report.passed)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
