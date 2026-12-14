"""HTML text extraction stripping script, style, and navigation noise."""

from bs4 import BeautifulSoup
import logfire


class HtmlMarkupExtractor:
    """Strips non-content markup tags and normalizes extracted prose lines."""

    NOISE_TAGS: tuple[str, ...] = ("script", "style", "meta", "noscript")

    def extract_text(self, html_path: str) -> str:
        """Parse `html_path` and emit clean line-separated text."""
        with logfire.span("HTML Markup Extraction", source_path=html_path):
            with open(html_path, "r", encoding="utf-8", errors="ignore") as handle:
                raw_html = handle.read()

            dom = BeautifulSoup(raw_html, "html.parser")
            for node in dom(list(self.NOISE_TAGS)):
                node.decompose()

            extracted = dom.get_text(separator="\n")
            normalized_lines = [line.strip() for line in extracted.splitlines() if line.strip()]
            return "\n".join(normalized_lines)
