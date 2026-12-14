"""Document format extractors for PDF (Document AI), Office bundles, HTML, and plain text."""

from platform_core.ingestion_worker.extractors.docai_pdf import DocumentAiPdfExtractor
from platform_core.ingestion_worker.extractors.markup_html import HtmlMarkupExtractor
from platform_core.ingestion_worker.extractors.office_docs import OfficeBundleExtractor
from platform_core.ingestion_worker.extractors.plain_text import PlainTextExtractor

__all__ = [
    "DocumentAiPdfExtractor",
    "HtmlMarkupExtractor",
    "OfficeBundleExtractor",
    "PlainTextExtractor",
]
