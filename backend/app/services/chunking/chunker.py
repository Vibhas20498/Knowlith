"""Metadata-preserving, page-aware, and section-aware text chunking service."""

from dataclasses import dataclass
from datetime import datetime, timezone
import re
import uuid

from app.models.chunk import DocumentChunkingResponse, TextChunk
from app.models.document import DocumentExtractionResponse, ExtractedPage
from app.services.chunking.exceptions import ChunkingError
from app.services.chunking.section_detector import detect_section_heading
from app.services.chunking.tokenizer import count_tokens, split_text_by_token_limit

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class _TextUnit:
    """Atomic sentence or sub-sentence segment carrying exact provenance."""

    text: str
    page_number: int
    section: str | None
    token_count: int
    is_paragraph_start: bool
    is_heading: bool = False


class TextChunkingService:
    """Splits extracted PDF pages into overlapping, metadata-preserving chunks."""

    def __init__(
        self,
        default_chunk_size: int = 800,
        default_chunk_overlap: int = 120,
    ) -> None:
        self._validate_config(default_chunk_size, default_chunk_overlap)
        self.default_chunk_size = default_chunk_size
        self.default_chunk_overlap = default_chunk_overlap

    @staticmethod
    def _validate_config(chunk_size: int, chunk_overlap: int) -> None:
        if chunk_size <= 0:
            raise ChunkingError("chunk_size must be greater than 0.")
        if chunk_overlap < 0:
            raise ChunkingError("chunk_overlap cannot be negative.")
        if chunk_overlap >= chunk_size:
            raise ChunkingError("chunk_overlap must be smaller than chunk_size.")

    def chunk_document(
        self,
        document: DocumentExtractionResponse,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> DocumentChunkingResponse:
        """Chunk an extracted document while preserving pages and section headings."""
        target_size = self.default_chunk_size if chunk_size is None else chunk_size
        target_overlap = (
            self.default_chunk_overlap if chunk_overlap is None else chunk_overlap
        )
        self._validate_config(target_size, target_overlap)

        units = self._extract_units(document.pages, max_unit_tokens=target_size)
        if not units:
            return DocumentChunkingResponse(
                document_id=document.document_id,
                filename=document.filename,
                chunk_size=target_size,
                chunk_overlap=target_overlap,
                total_chunks=0,
                chunks=[],
                message=(
                    "No extractable non-whitespace text was available to chunk."
                ),
            )

        chunks = self._assemble_chunks(
            units=units,
            document_id=document.document_id,
            filename=document.filename,
            chunk_size=target_size,
            chunk_overlap=target_overlap,
        )

        return DocumentChunkingResponse(
            document_id=document.document_id,
            filename=document.filename,
            chunk_size=target_size,
            chunk_overlap=target_overlap,
            total_chunks=len(chunks),
            chunks=chunks,
            message=f"Generated {len(chunks)} text chunk(s) across {document.total_pages} page(s).",
        )

    def _extract_units(
        self, pages: list[ExtractedPage], max_unit_tokens: int
    ) -> list[_TextUnit]:
        """Convert readable pages into sentence-level units with exact page & section info."""
        units: list[_TextUnit] = []
        current_section: str | None = None

        for page in sorted(pages, key=lambda item: item.page_number):
            if not page.has_text or not page.text or not page.text.strip():
                continue

            blocks, current_section = self._split_page_into_blocks(
                page.text, current_section
            )

            for block_text, block_section, is_heading in blocks:
                if is_heading:
                    heading_tokens = count_tokens(block_text)
                    if heading_tokens <= max_unit_tokens:
                        units.append(
                            _TextUnit(
                                text=block_text,
                                page_number=page.page_number,
                                section=block_section,
                                token_count=max(1, heading_tokens),
                                is_paragraph_start=True,
                                is_heading=True,
                            )
                        )
                        continue

                sentences = [
                    s.strip()
                    for s in _SENTENCE_SPLIT_RE.split(block_text)
                    if s and s.strip()
                ]
                is_first_in_block = True
                for sentence in sentences:
                    sent_tokens = count_tokens(sentence)
                    if sent_tokens == 0:
                        continue

                    if sent_tokens <= max_unit_tokens:
                        units.append(
                            _TextUnit(
                                text=sentence,
                                page_number=page.page_number,
                                section=block_section,
                                token_count=sent_tokens,
                                is_paragraph_start=is_first_in_block,
                                is_heading=is_heading,
                            )
                        )
                        is_first_in_block = False
                    else:
                        # Long run-on sentence/paragraph without punctuation: split cleanly by words.
                        sub_segments = split_text_by_token_limit(sentence, max_unit_tokens)
                        for sub in sub_segments:
                            sub_tokens = count_tokens(sub)
                            if sub_tokens == 0:
                                continue
                            units.append(
                                _TextUnit(
                                    text=sub,
                                    page_number=page.page_number,
                                    section=block_section,
                                    token_count=sub_tokens,
                                    is_paragraph_start=is_first_in_block,
                                    is_heading=is_heading,
                                )
                            )
                            is_first_in_block = False

        return units

    def _split_page_into_blocks(
        self, page_text: str, initial_section: str | None
    ) -> tuple[list[tuple[str, str | None, bool]], str | None]:
        """Group lines on a page into paragraph blocks and detect section headings."""
        normalized = page_text.replace("\r\n", "\n").replace("\r", "\n")
        lines = normalized.split("\n")

        blocks: list[tuple[str, str | None, bool]] = []
        paragraph_lines: list[str] = []
        current_section = initial_section

        def flush_paragraph() -> None:
            if paragraph_lines:
                joined = " ".join(paragraph_lines).strip()
                if joined:
                    blocks.append((joined, current_section, False))
                paragraph_lines.clear()

        for raw_line in lines:
            stripped = raw_line.strip()
            if not stripped:
                flush_paragraph()
                continue

            detected_heading = detect_section_heading(stripped)
            if detected_heading is not None:
                flush_paragraph()
                current_section = detected_heading
                blocks.append((stripped, current_section, True))
                continue

            paragraph_lines.append(stripped)

        flush_paragraph()
        return blocks, current_section

    def _assemble_chunks(
        self,
        units: list[_TextUnit],
        document_id: str,
        filename: str,
        chunk_size: int,
        chunk_overlap: int,
    ) -> list[TextChunk]:
        """Pack ordered units into overlapping chunks with exact page metadata."""
        chunks: list[TextChunk] = []
        total_units = len(units)
        start_idx = 0
        chunk_index = 0
        soft_section_threshold = max(1, int(chunk_size * 0.5))

        while start_idx < total_units:
            end_idx = start_idx
            current_tokens = 0
            has_detected_section_body = False

            while end_idx < total_units:
                unit = units[end_idx]
                if end_idx > start_idx:
                    if current_tokens + unit.token_count > chunk_size:
                        break
                    if unit.is_heading and (
                        has_detected_section_body
                        or current_tokens >= soft_section_threshold
                    ):
                        break
                if unit.section is not None and not unit.is_heading:
                    has_detected_section_body = True
                current_tokens += unit.token_count
                end_idx += 1

            included = units[start_idx:end_idx]
            chunk_text = self._join_units(included)

            if chunk_text.strip():
                source_pages = sorted({unit.page_number for unit in included})
                chunks.append(
                    TextChunk(
                        chunk_id=str(uuid.uuid4()),
                        document_id=document_id,
                        filename=filename,
                        chunk_index=chunk_index,
                        text=chunk_text,
                        token_count=max(1, count_tokens(chunk_text)),
                        start_page=source_pages[0],
                        end_page=source_pages[-1],
                        source_pages=source_pages,
                        section=self._resolve_chunk_section(included),
                        created_at=datetime.now(timezone.utc),
                    )
                )
                chunk_index += 1

            if end_idx >= total_units:
                break

            start_idx = self._compute_next_start(
                units=units,
                start_idx=start_idx,
                end_idx=end_idx,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )

        return chunks

    @staticmethod
    def _join_units(units: list[_TextUnit]) -> str:
        """Reconstruct readable text preserving paragraph breaks."""
        parts: list[str] = []
        for idx, unit in enumerate(units):
            if idx == 0:
                parts.append(unit.text)
            elif unit.is_paragraph_start:
                parts.append(f"\n\n{unit.text}")
            else:
                parts.append(f" {unit.text}")
        return "".join(parts).strip()

    @staticmethod
    def _resolve_chunk_section(units: list[_TextUnit]) -> str | None:
        """Return the dominant detected section in a chunk, or None if unknown."""
        section_weights: dict[str, int] = {}
        for unit in units:
            if unit.section:
                section_weights[unit.section] = (
                    section_weights.get(unit.section, 0) + unit.token_count
                )

        if not section_weights:
            return None

        return max(section_weights.items(), key=lambda item: item[1])[0]

    @staticmethod
    def _compute_next_start(
        units: list[_TextUnit],
        start_idx: int,
        end_idx: int,
        chunk_size: int,
        chunk_overlap: int,
    ) -> int:
        """Select the next start unit index for token overlap while guaranteeing progress."""
        if chunk_overlap <= 0 or units[end_idx].is_heading:
            return end_idx

        next_unit_tokens = units[end_idx].token_count
        max_allowed_overlap = chunk_size - next_unit_tokens
        if max_allowed_overlap <= 0:
            return end_idx

        effective_overlap_budget = min(chunk_overlap, max_allowed_overlap)
        overlap_tokens = 0
        candidate_start = end_idx

        for idx in range(end_idx - 1, start_idx, -1):
            unit = units[idx]
            if unit.is_heading:
                break
            if overlap_tokens + unit.token_count > effective_overlap_budget:
                break
            overlap_tokens += unit.token_count
            candidate_start = idx

        # Ensure at least one unit of overlap if a single sentence is slightly over budget
        # but still safely fits together with the next unit.
        if (
            candidate_start == end_idx
            and end_idx - 1 > start_idx
            and not units[end_idx - 1].is_heading
            and units[end_idx - 1].token_count <= max_allowed_overlap
            and units[end_idx - 1].token_count <= chunk_size // 2
        ):
            return end_idx - 1

        return candidate_start
