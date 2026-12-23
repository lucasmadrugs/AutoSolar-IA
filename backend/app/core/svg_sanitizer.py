from __future__ import annotations

import re
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"

ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)

# Allowlist restrita de elementos vetoriais usados na renderização CAD (ezdxf SVGBackend).
_ALLOWED_TAGS: frozenset[str] = frozenset(
    {
        "svg",
        "g",
        "defs",
        "clippath",
        "mask",
        "pattern",
        "symbol",
        "title",
        "desc",
        "path",
        "line",
        "polyline",
        "polygon",
        "rect",
        "circle",
        "ellipse",
        "text",
        "tspan",
        "marker",
        "lineargradient",
        "radialgradient",
        "stop",
        "use",
        "style",
    }
)

_FORBIDDEN_ATTRS: frozenset[str] = frozenset(
    {
        "formaction",
        "srcdoc",
        "action",
        "background",
        "dynsrc",
        "lowsrc",
        "ping",
    }
)

_DANGEROUS_CSS_RE = re.compile(
    r"(?:@import|expression\s*\(|javascript\s*:|vbscript\s*:|behavior\s*:|-moz-binding|url\s*\(\s*['\"]?\s*(?!#))",
    re.IGNORECASE,
)

_DANGEROUS_XML_PREAMBLE_RE = re.compile(
    r"<\?xml-stylesheet\b.*?\?>|<!DOCTYPE\b[^>\[]*(?:\[.*?\])?\s*>|<!ENTITY\b[^>]*>",
    re.IGNORECASE | re.DOTALL,
)


def _local_name(tag_or_attr: str) -> str:
    if "}" in tag_or_attr:
        return tag_or_attr.rsplit("}", 1)[1].lower()
    return tag_or_attr.lower()


def _is_safe_href(value: str) -> bool:
    cleaned = (value or "").strip()
    return bool(re.fullmatch(r"#[A-Za-z0-9_.:-]+", cleaned))


def _unsafe_url(value: str) -> bool:
    # Permita apenas referências locais completas, inclusive em atributos de apresentação.
    rest = re.sub(r"url\(#[A-Za-z0-9_.:-]+\)", "", value, flags=re.IGNORECASE)
    return "\\" in rest or "/*" in rest or bool(re.search(r"url\s*\(", rest, re.IGNORECASE))


def _sanitize_css_text(css_text: str) -> str:
    if not css_text or _unsafe_url(css_text):
        return ""
    # Remove qualquer regra CSS que tente carregar recursos externos ou executar código
    if _DANGEROUS_CSS_RE.search(css_text):
        cleaned_lines = [
            line for line in css_text.splitlines() if not _DANGEROUS_CSS_RE.search(line)
        ]
        cleaned = "\n".join(cleaned_lines)
        if _DANGEROUS_CSS_RE.search(cleaned):
            return ""
        return cleaned
    return css_text


def _sanitize_element(elem: ET.Element) -> None:
    # Remove atributos perigosos (on*, javascript:, URLs externas, etc.)
    for attr_name in list(elem.attrib.keys()):
        local = _local_name(attr_name)
        val = elem.attrib.get(attr_name, "")
        if local.startswith("on") or local in _FORBIDDEN_ATTRS or _unsafe_url(val):
            del elem.attrib[attr_name]
            continue
        if local in {"href", "src"}:
            if not _is_safe_href(val):
                del elem.attrib[attr_name]
            continue
        if local == "style":
            safe_style = _sanitize_css_text(val)
            if safe_style:
                elem.attrib[attr_name] = safe_style
            else:
                del elem.attrib[attr_name]
            continue
        if "javascript:" in val.lower() or "vbscript:" in val.lower():
            del elem.attrib[attr_name]

    if _local_name(elem.tag) == "style" and elem.text:
        elem.text = _sanitize_css_text(elem.text)

    # Remove filhos fora da allowlist (ex.: <script>, <foreignObject>, <iframe>, <animate>, <a>)
    for child in list(elem):
        if _local_name(child.tag) not in _ALLOWED_TAGS:
            elem.remove(child)
            continue
        _sanitize_element(child)


def sanitize_svg_markup(svg_markup: str) -> str:
    """
    Sanitiza marcação SVG gerada pelo motor CAD garantindo que nenhum `<script>`,
    `<foreignObject>`, handler `on*`, `javascript:` ou URL externa sobreviva no SVG.
    """
    if not svg_markup or len(svg_markup) > 4 * 1024**2 or len(svg_markup.encode()) > 4 * 1024**2 or not svg_markup.strip():
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"></svg>'

    has_xml_decl = svg_markup.lstrip().startswith("<?xml ")
    cleaned_input = _DANGEROUS_XML_PREAMBLE_RE.sub("", svg_markup)
    try:
        root = ET.fromstring(cleaned_input)
    except ET.ParseError:
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"></svg>'

    if _local_name(root.tag) != "svg":
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"></svg>'

    _sanitize_element(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=has_xml_decl)
