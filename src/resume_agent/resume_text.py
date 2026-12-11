"""Deterministic text extraction from resume source files."""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


WORD_NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def extract_docx_text(path: str | Path) -> str:
    """Extract paragraph text from a DOCX without altering the document."""

    with ZipFile(path) as archive:
        document = archive.read("word/document.xml")
    root = ElementTree.fromstring(document)
    paragraphs = []
    for paragraph in root.iter(f"{{{WORD_NAMESPACE}}}p"):
        parts = [
            node.text or ""
            for node in paragraph.iter(f"{{{WORD_NAMESPACE}}}t")
        ]
        text = "".join(parts).strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)
