"""Context assembly service: deduplication, overlap filtering, token budget, and citations."""

from dataclasses import dataclass
import re

from app.models.retrieval import RetrievedPassage
from app.services.chunking.tokenizer import count_tokens
from app.services.retrieval.fusion import FusedCandidate

_WORD_RE = re.compile(r"[A-Za-z0-9]+")


@dataclass(frozen=True)
class AssembledContext:
    """Assembled ranked passages ready for downstream RAG prompt construction."""

    passages: list[RetrievedPassage]
    total_tokens: int


class ContextAssembler:
    """Deduplicates, limits overlap repetition, and enforces token budgets safely."""

    def __init__(self, overlap_similarity_threshold: float = 0.85) -> None:
        self.overlap_similarity_threshold = overlap_similarity_threshold

    def assemble(
        self,
        candidates: list[FusedCandidate],
        top_k: int = 5,
        max_context_tokens: int | None = None,
    ) -> AssembledContext:
        """Select up to top_k distinct passages within an optional token budget."""
        selected: list[RetrievedPassage] = []
        seen_chunk_ids: set[str] = set()
        seen_normalized_texts: set[str] = set()
        selected_word_sets_by_doc: dict[str, list[set[str]]] = {}
        total_tokens = 0

        for cand in candidates:
            if len(selected) >= top_k:
                break

            if cand.chunk_id in seen_chunk_ids:
                continue

            norm_text = " ".join(cand.text.split())
            if not norm_text or norm_text in seen_normalized_texts:
                continue

            cand_words = set(_WORD_RE.findall(norm_text.lower()))
            if self._is_redundant_overlap(
                cand_words, selected_word_sets_by_doc.get(cand.document_id, [])
            ):
                continue

            # Measure token count accurately via Knowlith's token-aware counter.
            passage_tokens = max(1, count_tokens(cand.text))
            if max_context_tokens is not None and total_tokens + passage_tokens > max_context_tokens:
                # Never truncate passage text or citation metadata; skip passages over budget.
                continue

            seen_chunk_ids.add(cand.chunk_id)
            seen_normalized_texts.add(norm_text)
            selected_word_sets_by_doc.setdefault(cand.document_id, []).append(cand_words)
            total_tokens += passage_tokens

            selected.append(
                RetrievedPassage(
                    chunk_id=cand.chunk_id,
                    document_id=cand.document_id,
                    filename=cand.filename,
                    text=cand.text,
                    token_count=passage_tokens,
                    section=cand.section,
                    start_page=cand.start_page,
                    end_page=cand.end_page,
                    source_pages=list(cand.source_pages),
                    dense_rank=cand.dense_rank,
                    dense_score=cand.dense_score,
                    bm25_rank=cand.bm25_rank,
                    bm25_score=cand.bm25_score,
                    rrf_score=cand.rrf_score,
                    reranker_score=cand.reranker_score,
                    final_rank=len(selected) + 1,
                    retrieval_sources=list(cand.retrieval_sources),
                )
            )

        return AssembledContext(passages=selected, total_tokens=total_tokens)

    def _is_redundant_overlap(
        self, candidate_words: set[str], existing_doc_word_sets: list[set[str]]
    ) -> bool:
        """Return True if candidate_words is nearly subsumed by an already selected chunk."""
        if not candidate_words or not existing_doc_word_sets:
            return False

        for existing in existing_doc_word_sets:
            if not existing:
                continue
            overlap_count = len(candidate_words & existing)
            containment = overlap_count / len(candidate_words)
            novel_words = len(candidate_words - existing)
            if containment >= self.overlap_similarity_threshold and novel_words < 15:
                return True
        return False
