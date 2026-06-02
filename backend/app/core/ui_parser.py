"""UIParser - converts uiautomator2 XML dump into AI-friendly structured text."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field


@dataclass
class UIElement:
    index: int
    class_name: str = ""
    text: str | None = None
    content_desc: str | None = None
    resource_id: str | None = None
    bounds: tuple[int, int, int, int] = (0, 0, 0, 0)
    clickable: bool = False
    focusable: bool = False
    scrollable: bool = False
    checkable: bool = False
    checked: bool = False
    enabled: bool = True
    visible: bool = True
    children: list[UIElement] = field(default_factory=list)


def _parse_bounds(bounds_str: str) -> tuple[int, int, int, int]:
    """Parse '[left,top][right,bottom]' → (left, top, right, bottom)."""
    try:
        parts = bounds_str.replace("][", ",").replace("[", "").replace("]", "").split(",")
        return (int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3]))
    except (ValueError, IndexError):
        return (0, 0, 0, 0)


def _is_meaningful(el: UIElement) -> bool:
    """Whether an element is worth including in the AI prompt."""
    has_text = bool(el.text) or bool(el.content_desc)
    return has_text or el.clickable or el.scrollable or el.focusable or el.checkable


class UIParser:
    def __init__(self, max_elements: int = 200):
        self.max_elements = max_elements
        self._counter = 0

    def parse_xml(self, xml_string: str) -> UIElement:
        """Parse a uiautomator2 dump XML string into a UIElement tree."""
        root_xml = ET.fromstring(xml_string)
        self._counter = 0
        return self._parse_node(root_xml)

    def _parse_node(self, node: ET.Element, depth: int = 0) -> UIElement:
        self._counter += 1
        bounds_raw = node.attrib.get("bounds", "[0,0][0,0]")

        el = UIElement(
            index=self._counter,
            class_name=node.attrib.get("class", "").split(".")[-1] if "." in node.attrib.get("class", "") else node.attrib.get("class", ""),
            text=node.attrib.get("text") or None,
            content_desc=node.attrib.get("content-desc") or None,
            resource_id=node.attrib.get("resource-id") or None,
            bounds=_parse_bounds(bounds_raw),
            clickable=node.attrib.get("clickable") == "true",
            focusable=node.attrib.get("focusable") == "true",
            scrollable=node.attrib.get("scrollable") == "true",
            checkable=node.attrib.get("checkable") == "true",
            checked=node.attrib.get("checked") == "true",
            enabled=node.attrib.get("enabled", "true") == "true",
        )
        for child in node:
            el.children.append(self._parse_node(child, depth + 1))
        return el

    def prune(self, root: UIElement) -> UIElement:
        """Remove non-meaningful leaf nodes to reduce token count."""
        root.children = [
            self.prune(c) for c in root.children
            if _is_meaningful(c) or c.children
        ]
        return root

    def flatten(self, node: UIElement, depth: int = 0) -> list[dict]:
        """Flatten tree into a list of dicts with indentation info."""
        result = [{
            "index": node.index,
            "depth": depth,
            "class_name": node.class_name,
            "text": node.text,
            "content_desc": node.content_desc,
            "resource_id": node.resource_id,
            "bounds": node.bounds,
            "clickable": node.clickable,
            "scrollable": node.scrollable,
            "checkable": node.checkable,
            "checked": node.checked,
            "enabled": node.enabled,
        }]
        for child in node.children:
            result.extend(self.flatten(child, depth + 1))
        return result

    def to_prompt_context(self, root: UIElement) -> str:
        """Produce a compact text representation for the Claude prompt."""
        pruned = self.prune(root)
        flat = self.flatten(pruned)
        flat = flat[: self.max_elements]

        lines = []
        for el in flat:
            indent = "  " * el["depth"]
            parts = [f"[{el['index']}]"]
            parts.append(el["class_name"])

            attrs = []
            if el["text"]:
                attrs.append(f'text="{el["text"]}"')
            if el["content_desc"]:
                attrs.append(f'desc="{el["content_desc"]}"')
            if el["resource_id"]:
                attrs.append(f'id="{el["resource_id"]}"')

            b = el["bounds"]
            attrs.append(f"bounds=({b[0]},{b[1]},{b[2]},{b[3]})")

            flags = []
            if el["clickable"]:
                flags.append("clickable")
            if el["scrollable"]:
                flags.append("scrollable")
            if el["checkable"]:
                flags.append("checkable")
            if el["checked"]:
                flags.append("checked")
            if not el["enabled"]:
                flags.append("disabled")

            line = f"{indent}{' '.join(parts)} {' '.join(attrs)}"
            if flags:
                line += f" [{', '.join(flags)}]"
            lines.append(line)

        return "\n".join(lines)
