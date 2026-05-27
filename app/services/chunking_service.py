from __future__ import annotations

import logging
import math
from typing import Iterable, TypedDict

from langchain_text_splitters import RecursiveCharacterTextSplitter
from tiktoken import get_encoding

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = (".java", ".xml", ".yml", ".properties", ".md")


class Document(TypedDict):
    file_path: str
    content: str
    file_type: str


class ChunkObject(TypedDict):
    file_path: str
    chunk_id: str
    content: str
    estimated_tokens: int


class ChunkingService:
    """Service for token-aware document chunking with preserved metadata."""

    def __init__(
        self,
        chunk_size: int = 6000,
        chunk_overlap: int = 200,
        encoding_name: str = "cl100k_base",
    ) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.encoder = get_encoding(encoding_name)
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", " ", ""],
            length_function=self.count_tokens,
        )

    def count_tokens(self, text: str) -> int:
        """Estimate token usage using the same tokenizer as the LLM."""
        return len(self.encoder.encode(text))

    def chunk_documents(self, documents: Iterable[Document]) -> list[ChunkObject]:
        """Chunk a list of repository documents into structured, token-aware segments."""
        document_list = list(documents)
        chunks: list[ChunkObject] = []
        for document in document_list:
            chunks.extend(self.chunk_document(document))
        logger.info("Created %d chunks from %d documents", len(chunks), len(document_list))
        return chunks

    def chunk_document(self, document: Document) -> list[ChunkObject]:
        """Chunk a single document while preserving source file metadata."""
        text = document["content"]
        file_path = document["file_path"]

        if not text:
            logger.debug("Skipping empty file %s", file_path)
            return []

        if self.count_tokens(text) > self.chunk_size * 20:
            logger.debug(
                "Large file '%s' detected: token count %d; applying pre-split optimization.",
                file_path,
                self.count_tokens(text),
            )
            text_blocks = self._pre_split_large_file(text)
        else:
            text_blocks = [text]

        chunk_objects: list[ChunkObject] = []
        chunk_counter = 0

        for block_index, block in enumerate(text_blocks, start=1):
            block_chunks = self.splitter.split_text(block)
            for local_index, chunk_text in enumerate(block_chunks, start=1):
                chunk_counter += 1
                chunk_objects.append(
                    ChunkObject(
                        file_path=file_path,
                        chunk_id=self._build_chunk_id(file_path, block_index, local_index),
                        content=chunk_text,
                        estimated_tokens=self.count_tokens(chunk_text),
                    )
                )

        return chunk_objects

    def _build_chunk_id(self, file_path: str, block_index: int, local_index: int) -> str:
        """Create a stable chunk identifier that preserves document context."""
        return f"{file_path}::block{block_index}::chunk{local_index}"

    def _pre_split_large_file(self, text: str) -> list[str]:
        """Pre-split extremely large content into manageable blocks.

        This avoids recursive splitter overhead on monolithic files by partitioning text
        into token-weighted segments before applying the recursive character splitter.
        """
        tokens = self.count_tokens(text)
        block_target = self.chunk_size * 10
        block_count = max(1, math.ceil(tokens / block_target))
        avg_chars_per_block = max(1, len(text) // block_count)

        blocks: list[str] = []
        start = 0
        for index in range(block_count):
            end = start + avg_chars_per_block
            if index < block_count - 1:
                end = self._find_safe_boundary(text, start, end)
            blocks.append(text[start:end])
            start = end

        return [block for block in blocks if block.strip()]

    def _find_safe_boundary(self, text: str, start: int, end: int) -> int:
        """Find a split boundary that preserves chunk quality and avoids mid-word cuts."""
        boundary = text.rfind("\n\n", start, end)
        if boundary != -1:
            return boundary

        boundary = text.rfind("\n", start, end)
        if boundary != -1:
            return boundary

        return min(end, len(text))
