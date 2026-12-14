"""Lightweight DOCX and PPTX text extraction without heavy native image dependencies."""

from pathlib import Path

from docx import Document
import logfire
from pptx import Presentation


class OfficeBundleExtractor:
    """Extracts paragraphs from `.docx` documents and slide text shapes from `.pptx` decks."""

    def extract_text(self, file_path: str) -> str:
        """Dispatch Office extraction by extension (`.docx` or `.pptx`)."""
        suffix = Path(file_path).suffix.lower()
        with logfire.span("Office Document Extraction", suffix=suffix, source_path=file_path):
            if suffix == ".docx":
                docx_bundle = Document(file_path)
                return "\n".join(para.text.strip() for para in docx_bundle.paragraphs if para.text.strip())

            if suffix == ".pptx":
                deck = Presentation(file_path)
                lines: list[str] = []
                for slide in deck.slides:
                    for shape in slide.shapes:
                        text_val = getattr(shape, "text", "")
                        if isinstance(text_val, str) and text_val.strip():
                            lines.append(text_val.strip())
                return "\n".join(lines)

            return ""
