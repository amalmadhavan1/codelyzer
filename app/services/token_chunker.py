import logging
import re
from typing import Iterable

from tiktoken import get_encoding

logger = logging.getLogger(__name__)


class TokenAwareChunker:
    def __init__(self, chunk_size: int, overlap: int, encoding_name: str = "cl100k_base") -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.encoder = get_encoding(encoding_name)

    def count_tokens(self, text: str) -> int:
        return len(self.encoder.encode(text))

    def chunk_text(self, text: str) -> list[str]:
        paragraphs = self._split_into_paragraphs(text)
        chunks: list[str] = []
        current_chunk: list[str] = []
        current_tokens = 0

        for paragraph in paragraphs:
            paragraph_tokens = self.count_tokens(paragraph)
            if paragraph_tokens > self.chunk_size:
                logger.debug("Breaking oversized paragraph into smaller segments")
                segments = self._split_long_paragraph(paragraph)
                for segment in segments:
                    current_chunk, current_tokens, chunks = self._add_segment(segment, current_chunk, current_tokens, chunks)
            else:
                current_chunk, current_tokens, chunks = self._add_segment(paragraph, current_chunk, current_tokens, chunks)

        if current_chunk:
            chunks.append("".join(current_chunk).strip())

        return chunks

    def _add_segment(self, segment: str, current_chunk: list[str], current_tokens: int, chunks: list[str]):
        segment_tokens = self.count_tokens(segment)
        if current_tokens + segment_tokens > self.chunk_size:
            if current_chunk:
                chunks.append("".join(current_chunk).strip())
                current_chunk = current_chunk[-1 * self.overlap :] if self.overlap else []
                current_tokens = self.count_tokens("".join(current_chunk))

        current_chunk.append(segment)
        current_tokens += segment_tokens
        return current_chunk, current_tokens, chunks

    def _split_into_paragraphs(self, text: str) -> list[str]:
        return [paragraph + "\n\n" for paragraph in re.split(r"\n{2,}", text) if paragraph.strip()]

    def _split_long_paragraph(self, paragraph: str) -> list[str]:
        words = paragraph.split()
        segments: list[str] = []
        accumulator: list[str] = []

        for word in words:
            accumulator.append(word)
            if self.count_tokens(" ".join(accumulator)) >= self.chunk_size:
                segments.append(" ".join(accumulator) + "\n")
                accumulator = []

        if accumulator:
            segments.append(" ".join(accumulator) + "\n")

        return segments
