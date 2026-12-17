"""Persistent SQLite FTS5 BM25 lexical store for research chunks."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from threading import Lock

from app.models.embedding import EmbeddedChunk
from app.models.retrieval import RetrievalFilters
from app.services.retrieval.exceptions import LexicalStoreError, RetrievalValidationError

_SAFE_QUERY_TOKEN_RE = re.compile(r"[A-Za-z0-9]+", re.UNICODE)


@dataclass(frozen=True)
class LexicalCandidate:
    """Single BM25-ranked passage returned from SQLite FTS5."""

    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    text: str
    token_count: int
    start_page: int
    end_page: int
    source_pages: list[int]
    section: str | None
    bm25_rank: int
    bm25_score: float


def build_safe_fts5_match_query(raw_query: str) -> str | None:
    """Convert arbitrary user input into a safe FTS5 MATCH expression.

    Returns None when the query contains no alphanumeric searchable tokens
    (e.g. punctuation-only input).
    """
    tokens = _SAFE_QUERY_TOKEN_RE.findall(raw_query or "")
    if not tokens:
        return None

    # Deduplicate preserving order while quoting every token to avoid FTS5 syntax errors.
    seen: set[str] = set()
    quoted: list[str] = []
    for tok in tokens:
        lower = tok.lower()
        if lower not in seen:
            seen.add(lower)
            quoted.append(f'"{tok}"')

    return " OR ".join(quoted)


class BM25LexicalStore:
    """Thread-safe persistent SQLite FTS5 index supporting BM25 ranking and filtering."""

    def __init__(self, db_path: Path | str = "./data/knowlith_lexical.db") -> None:
        self.db_path = Path(db_path)
        self._conn: sqlite3.Connection | None = None
        self._lock = Lock()

    def _get_connection_locked(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn

        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._ensure_schema_locked(conn)
            self._conn = conn
            return self._conn
        except sqlite3.Error as exc:
            raise LexicalStoreError(
                f"Failed to initialize SQLite FTS5 lexical store at '{self.db_path}': {exc}"
            ) from exc

    @staticmethod
    def _ensure_schema_locked(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS chunks_meta (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                text TEXT NOT NULL,
                token_count INTEGER NOT NULL,
                start_page INTEGER NOT NULL,
                end_page INTEGER NOT NULL,
                source_pages_json TEXT NOT NULL,
                section TEXT,
                embedding_model TEXT NOT NULL,
                embedding_dimension INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_chunks_meta_document_id
                ON chunks_meta (document_id);
            CREATE INDEX IF NOT EXISTS idx_chunks_meta_filename
                ON chunks_meta (filename);
            CREATE INDEX IF NOT EXISTS idx_chunks_meta_section
                ON chunks_meta (section);
            CREATE INDEX IF NOT EXISTS idx_chunks_meta_pages
                ON chunks_meta (start_page, end_page);

            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                chunk_id UNINDEXED,
                text,
                tokenize = 'porter unicode61'
            );
            """
        )

    def upsert_records(self, records: list[dict]) -> int:
        """Insert or replace lexical records atomically using stable chunk_id keys."""
        if not records:
            return 0

        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock:
            conn = self._get_connection_locked()
            try:
                with conn:
                    for rec in records:
                        chunk_id = str(rec["chunk_id"])
                        source_pages = [int(p) for p in rec["source_pages"]]
                        conn.execute(
                            """
                            INSERT INTO chunks_meta (
                                chunk_id, document_id, filename, chunk_index,
                                text, token_count, start_page, end_page,
                                source_pages_json, section, embedding_model,
                                embedding_dimension, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(chunk_id) DO UPDATE SET
                                document_id = excluded.document_id,
                                filename = excluded.filename,
                                chunk_index = excluded.chunk_index,
                                text = excluded.text,
                                token_count = excluded.token_count,
                                start_page = excluded.start_page,
                                end_page = excluded.end_page,
                                source_pages_json = excluded.source_pages_json,
                                section = excluded.section,
                                embedding_model = excluded.embedding_model,
                                embedding_dimension = excluded.embedding_dimension,
                                updated_at = excluded.updated_at
                            """,
                            (
                                chunk_id,
                                str(rec["document_id"]),
                                str(rec["filename"]),
                                int(rec["chunk_index"]),
                                str(rec["text"]),
                                int(rec["token_count"]),
                                int(rec["start_page"]),
                                int(rec["end_page"]),
                                json.dumps(source_pages),
                                rec.get("section"),
                                str(rec["embedding_model"]),
                                int(rec["embedding_dimension"]),
                                now_iso,
                            ),
                        )
                        conn.execute(
                            "DELETE FROM chunks_fts WHERE chunk_id = ?",
                            (chunk_id,),
                        )
                        conn.execute(
                            "INSERT INTO chunks_fts (chunk_id, text) VALUES (?, ?)",
                            (chunk_id, str(rec["text"])),
                        )
                return len(records)
            except sqlite3.Error as exc:
                raise LexicalStoreError(
                    f"Failed to upsert chunks into SQLite FTS5 store: {exc}"
                ) from exc

    def upsert_chunks(self, chunks: list[EmbeddedChunk]) -> int:
        """Persist EmbeddedChunk records into SQLite FTS5."""
        records = [
            {
                "chunk_id": c.chunk_id,
                "document_id": c.document_id,
                "filename": c.filename,
                "chunk_index": c.chunk_index,
                "text": c.text,
                "token_count": c.token_count,
                "start_page": c.start_page,
                "end_page": c.end_page,
                "source_pages": c.source_pages,
                "section": c.section,
                "embedding_model": c.embedding_model,
                "embedding_dimension": c.embedding_dimension,
            }
            for c in chunks
        ]
        return self.upsert_records(records)

    def delete_document(self, document_id: str) -> int:
        """Delete every lexical chunk belonging to document_id atomically."""
        cleaned_id = (document_id or "").strip()
        if not cleaned_id:
            raise RetrievalValidationError("document_id cannot be empty.")

        with self._lock:
            conn = self._get_connection_locked()
            try:
                with conn:
                    rows = conn.execute(
                        "SELECT chunk_id FROM chunks_meta WHERE document_id = ?",
                        (cleaned_id,),
                    ).fetchall()
                    chunk_ids = [row["chunk_id"] for row in rows]
                    if not chunk_ids:
                        return 0

                    placeholders = ",".join("?" for _ in chunk_ids)
                    conn.execute(
                        f"DELETE FROM chunks_fts WHERE chunk_id IN ({placeholders})",
                        chunk_ids,
                    )
                    conn.execute(
                        "DELETE FROM chunks_meta WHERE document_id = ?",
                        (cleaned_id,),
                    )
                    return len(chunk_ids)
            except sqlite3.Error as exc:
                raise LexicalStoreError(
                    f"Failed to delete document '{cleaned_id}' from lexical store: {exc}"
                ) from exc

    def delete_by_chunk_ids(self, chunk_ids: list[str]) -> int:
        """Delete specific chunk_ids from both chunks_meta and chunks_fts."""
        if not chunk_ids:
            return 0
        with self._lock:
            conn = self._get_connection_locked()
            try:
                with conn:
                    placeholders = ",".join("?" for _ in chunk_ids)
                    conn.execute(
                        f"DELETE FROM chunks_fts WHERE chunk_id IN ({placeholders})",
                        chunk_ids,
                    )
                    cur = conn.execute(
                        f"DELETE FROM chunks_meta WHERE chunk_id IN ({placeholders})",
                        chunk_ids,
                    )
                    return int(cur.rowcount or 0)
            except sqlite3.Error as exc:
                raise LexicalStoreError(
                    f"Failed to remove stale chunks from lexical store: {exc}"
                ) from exc

    def list_chunk_ids(self) -> set[str]:
        """Return all chunk_ids currently indexed in chunks_meta."""
        with self._lock:
            conn = self._get_connection_locked()
            try:
                rows = conn.execute("SELECT chunk_id FROM chunks_meta").fetchall()
                return {str(row["chunk_id"]) for row in rows}
            except sqlite3.Error as exc:
                raise LexicalStoreError(
                    f"Failed to list lexical chunk IDs: {exc}"
                ) from exc

    def count_chunks(self) -> int:
        """Return total number of indexed lexical chunks."""
        with self._lock:
            conn = self._get_connection_locked()
            try:
                row = conn.execute("SELECT COUNT(*) AS cnt FROM chunks_meta").fetchone()
                return int(row["cnt"]) if row else 0
            except sqlite3.Error as exc:
                raise LexicalStoreError(
                    f"Failed to count lexical chunks: {exc}"
                ) from exc

    def search(
        self,
        query: str,
        top_k: int = 20,
        filters: RetrievalFilters | None = None,
    ) -> list[LexicalCandidate]:
        """Run BM25 search with parameterized metadata filters."""
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            raise RetrievalValidationError("Search query cannot be empty or whitespace.")
        if top_k < 1 or top_k > 100:
            raise RetrievalValidationError("top_k must be between 1 and 100.")

        fts_query = build_safe_fts5_match_query(cleaned_query)
        if fts_query is None:
            return []

        where_clauses = ["chunks_fts MATCH ?"]
        params: list[object] = [fts_query]

        if filters is not None:
            if filters.document_id and filters.document_id.strip():
                where_clauses.append("m.document_id = ?")
                params.append(filters.document_id.strip())
            if filters.filename and filters.filename.strip():
                where_clauses.append("LOWER(m.filename) = LOWER(?)")
                params.append(filters.filename.strip())
            if filters.section and filters.section.strip():
                where_clauses.append("LOWER(COALESCE(m.section, '')) = LOWER(?)")
                params.append(filters.section.strip())
            if filters.start_page is not None:
                where_clauses.append("m.end_page >= ?")
                params.append(int(filters.start_page))
            if filters.end_page is not None:
                where_clauses.append("m.start_page <= ?")
                params.append(int(filters.end_page))

        sql = f"""
            SELECT
                m.chunk_id,
                m.document_id,
                m.filename,
                m.chunk_index,
                m.text,
                m.token_count,
                m.start_page,
                m.end_page,
                m.source_pages_json,
                m.section,
                bm25(chunks_fts) AS raw_bm25
            FROM chunks_fts
            INNER JOIN chunks_meta AS m ON m.chunk_id = chunks_fts.chunk_id
            WHERE {' AND '.join(where_clauses)}
            ORDER BY raw_bm25 ASC, m.chunk_index ASC
            LIMIT ?
        """
        params.append(int(top_k))

        with self._lock:
            conn = self._get_connection_locked()
            try:
                rows = conn.execute(sql, params).fetchall()
            except sqlite3.Error as exc:
                raise LexicalStoreError(
                    f"SQLite FTS5 BM25 query failed: {exc}"
                ) from exc

        results: list[LexicalCandidate] = []
        for rank_idx, row in enumerate(rows, start=1):
            source_pages = json.loads(row["source_pages_json"])
            # SQLite FTS5 bm25() returns negative values where lower = more relevant.
            positive_score = round(-float(row["raw_bm25"]), 6)
            results.append(
                LexicalCandidate(
                    chunk_id=str(row["chunk_id"]),
                    document_id=str(row["document_id"]),
                    filename=str(row["filename"]),
                    chunk_index=int(row["chunk_index"]),
                    text=str(row["text"]),
                    token_count=int(row["token_count"]),
                    start_page=int(row["start_page"]),
                    end_page=int(row["end_page"]),
                    source_pages=[int(p) for p in source_pages],
                    section=row["section"],
                    bm25_rank=rank_idx,
                    bm25_score=positive_score,
                )
            )
        return results

    def is_available(self) -> bool:
        """Return True if SQLite FTS5 store can be opened and queried."""
        try:
            with self._lock:
                conn = self._get_connection_locked()
                conn.execute("SELECT 1").fetchone()
            return True
        except Exception:
            return False

    def close(self) -> None:
        """Close the underlying SQLite connection cleanly on shutdown."""
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except Exception:
                    pass
                self._conn = None
