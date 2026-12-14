"""Paragraph-boundary document splitter maintaining configurable chunk character budgets."""

import logfire


class ParagraphChunker:
    """Coalesces paragraphs up to `max_chars` without splitting mid-paragraph unless needed."""

    def __init__(self, max_chars: int = 1500) -> None:
        self._max_chars = max_chars

    def split_document(self, raw_text: str) -> list[str]:
        """Partition `raw_text` into stripped segments bounded by `_max_chars`."""
        with logfire.span("Paragraph Chunking", chars=len(raw_text)):
            if not raw_text.strip():
                return []

            segments: list[str] = []
            buffer = ""
            for block in raw_text.split("\n\n"):
                candidate_len = len(buffer) + len(block)
                if candidate_len < self._max_chars:
                    buffer += f"{block}\n\n"
                else:
                    if buffer.strip():
                        segments.append(buffer.strip())
                    buffer = f"{block}\n\n"

            if buffer.strip():
                segments.append(buffer.strip())

            clean_segments = [entry for entry in segments if entry.strip()]
            logfire.info("Chunking complete", slice_count=len(clean_segments))
            return clean_segments
