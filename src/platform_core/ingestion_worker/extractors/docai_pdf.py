"""Google Cloud Document AI PDF extractor with automatic 15-page synchronous window slicing."""

import io

from google.cloud import documentai
import logfire
from pypdf import PdfReader, PdfWriter

from platform_core.settings_loader import PlatformConfig


class DocumentAiPdfExtractor:
    """Splits large PDFs into <=15 page slices to satisfy online Document AI quotas."""

    ONLINE_PAGE_CEILING = 15

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        self._docai = documentai.DocumentProcessorServiceClient()

    def _invoke_processor(self, pdf_bytes: bytes, processor_resource: str) -> str:
        raw_doc = documentai.RawDocument(content=pdf_bytes, mime_type="application/pdf")
        req = documentai.ProcessRequest(name=processor_resource, raw_document=raw_doc)
        res = self._docai.process_document(request=req)
        return str(res.document.text or "")

    def extract_text(self, pdf_path: str) -> str:
        """Read PDF from disk and return extracted UTF-8 text assembled across page batches."""
        with logfire.span("Document AI PDF Extraction", source_path=pdf_path):
            pdf_reader = PdfReader(pdf_path)
            page_count = len(pdf_reader.pages)
            processor_name = self._docai.processor_path(
                self._cfg.gcp_project,
                self._cfg.docai_region,
                self._cfg.docai_processor_id or "",
            )

            if page_count <= self.ONLINE_PAGE_CEILING:
                with open(pdf_path, "rb") as handle:
                    return self._invoke_processor(handle.read(), processor_name)

            accumulated: list[str] = []
            for start_page in range(0, page_count, self.ONLINE_PAGE_CEILING):
                slice_writer = PdfWriter()
                stop_page = min(start_page + self.ONLINE_PAGE_CEILING, page_count)
                for idx in range(start_page, stop_page):
                    slice_writer.add_page(pdf_reader.pages[idx])

                buffer = io.BytesIO()
                slice_writer.write(buffer)
                accumulated.append(self._invoke_processor(buffer.getvalue(), processor_name))

            return "\n".join(accumulated)
