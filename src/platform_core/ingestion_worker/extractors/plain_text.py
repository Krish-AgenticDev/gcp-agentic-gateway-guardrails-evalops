"""Plain text file reader for UTF-8 and fallback ASCII documents."""

import logfire


class PlainTextExtractor:
    """Reads `.txt` and `.md` source files cleanly with permissive UTF-8 decoding."""

    def extract_text(self, text_path: str) -> str:
        """Read file contents as stripped UTF-8 text."""
        with logfire.span("Plain Text Extraction", source_path=text_path):
            with open(text_path, "r", encoding="utf-8", errors="ignore") as handle:
                return handle.read()
