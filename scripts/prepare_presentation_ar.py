"""Set PowerPoint's RTL paragraph and complex-script font attributes."""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree


A = "http://schemas.openxmlformats.org/drawingml/2006/main"
C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
NS = {"a": A, "c": C}
ARABIC = re.compile(r"[\u0600-\u06ff]")


def prepare(source: Path, destination: Path) -> list[str]:
    """Preserve editable shapes and charts while declaring their Arabic formatting."""
    with zipfile.ZipFile(source) as archive, zipfile.ZipFile(
        destination, "w", zipfile.ZIP_DEFLATED
    ) as output:
        chart_parts: list[str] = []
        for item in archive.infolist():
            data = archive.read(item)
            is_chart = bool(re.search(r"/charts/chart\d+\.xml$", item.filename))
            if is_chart:
                chart_parts.append(item.filename)
            if is_chart or re.fullmatch(r"ppt/(?:slides/slide|notesSlides/notesSlide)\d+\.xml", item.filename):
                document = etree.fromstring(data)
                for paragraph in document.xpath(".//a:p", namespaces=NS):
                    arabic = ARABIC.search("".join(paragraph.xpath(".//a:t/text()", namespaces=NS)))
                    if arabic:
                        properties = paragraph.find(f"{{{A}}}pPr")
                        if properties is None:
                            properties = etree.Element(f"{{{A}}}pPr")
                            paragraph.insert(0, properties)
                        properties.set("rtl", "1")
                        if not properties.get("algn"):
                            properties.set("algn", "r")
                    if not is_chart:
                        for run in paragraph.findall(f"{{{A}}}r"):
                            style = run.find(f"{{{A}}}rPr")
                            if style is None:
                                style = etree.Element(f"{{{A}}}rPr")
                                run.insert(0, style)
                            if arabic:
                                style.set("lang", "ar-PS")
                            for tag in ("latin", "cs"):
                                font = style.find(f"{{{A}}}{tag}")
                                if font is None:
                                    font = etree.Element(f"{{{A}}}{tag}")
                                    following = style.find(f"{{{A}}}sym")
                                    if following is None:
                                        following = style.find(f"{{{A}}}hlinkClick")
                                    if following is None:
                                        style.append(font)
                                    else:
                                        following.addprevious(font)
                                font.set("typeface", "Dubai")
                for font in document.xpath(".//a:latin | .//a:cs", namespaces=NS):
                    font.set("typeface", "Dubai")
                if is_chart and document.find(f".//{{{C}}}lineChart") is not None:
                    for axis in document.findall(f".//{{{C}}}catAx"):
                        if axis.find(f"{{{C}}}tickLblSkip") is None:
                            skip = etree.Element(f"{{{C}}}tickLblSkip", val="20")
                            following = axis.find(f"{{{C}}}noMultiLvlLbl")
                            if following is None:
                                axis.append(skip)
                            else:
                                following.addprevious(skip)
                if is_chart:
                    for donut in document.findall(f".//{{{C}}}doughnutChart"):
                        if donut.find(f"{{{C}}}holeSize") is None:
                            hole = etree.Element(f"{{{C}}}holeSize", val="65")
                            extension = donut.find(f"{{{C}}}extLst")
                            if extension is None:
                                donut.append(hole)
                            else:
                                extension.addprevious(hole)
                data = etree.tostring(document, encoding="UTF-8", xml_declaration=True)
            output.writestr(item, data)
    return sorted(chart_parts, key=lambda name: int(re.search(r"(\d+)\.xml$", name)[1]))


def public_copy(source: Path, destination: Path) -> None:
    """Copy the visible, editable deck without rehearsal notes or personal metadata."""
    notes = ("ppt/notesSlides/", "ppt/notesMasters/")
    private_relationships = {"notesSlide", "notesMaster", "custom-properties"}
    neutral_metadata = {"title": "Food Demand Intelligence"}
    remove_metadata = {
        "creator", "lastModifiedBy", "Company", "Manager", "Template",
        "description", "subject", "keywords", "category",
    }
    with zipfile.ZipFile(source) as archive, zipfile.ZipFile(
        destination, "w", zipfile.ZIP_DEFLATED
    ) as output:
        for item in archive.infolist():
            name = item.filename
            if name.startswith(notes) or name == "docProps/custom.xml":
                continue
            data = archive.read(item)
            if name.endswith(".rels"):
                root = etree.fromstring(data)
                excluded = [
                    child for child in root
                    if child.get("Type", "").rsplit("/", 1)[-1] in private_relationships
                ]
            elif name == "[Content_Types].xml":
                root = etree.fromstring(data)
                excluded = [
                    child for child in root
                    if child.get("PartName", "").lstrip("/").startswith(notes)
                    or child.get("PartName") == "/docProps/custom.xml"
                ]
            elif name == "ppt/presentation.xml":
                root = etree.fromstring(data)
                excluded = [child for child in root if etree.QName(child).localname == "notesMasterIdLst"]
            elif name in {"docProps/core.xml", "docProps/app.xml"}:
                root = etree.fromstring(data)
                excluded = [child for child in root if etree.QName(child).localname in remove_metadata]
                for child in root:
                    field = etree.QName(child).localname
                    if field in neutral_metadata:
                        child.text = neutral_metadata[field]
                    elif field == "Notes":
                        child.text = "0"
                data = etree.tostring(root, encoding="UTF-8", xml_declaration=True)
            else:
                output.writestr(item, data)
                continue
            if excluded:
                for child in excluded:
                    root.remove(child)
                data = etree.tostring(root, encoding="UTF-8", xml_declaration=True)
            output.writestr(item, data)


if __name__ == "__main__":
    if sys.argv[1] == "--public-copy":
        public_copy(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        print(json.dumps(prepare(Path(sys.argv[1]), Path(sys.argv[2]))))
