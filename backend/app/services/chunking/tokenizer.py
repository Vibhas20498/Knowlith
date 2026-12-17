"""Offline, deterministic token-aware counter and splitter."""

import re

# Matches alphabetic words, numeric runs, or standalone non-whitespace symbols.
_TOKEN_PATTERN = re.compile(r"[A-Za-z]+|\d+|[^\w\s]", re.UNICODE)


def _estimate_piece_tokens(piece: str) -> int:
    """Estimate BPE-like subword token count for a single lexical piece."""
    if piece.isdigit():
        # Typical BPE tokenizers group up to 3 digits per token.
        return max(1, (len(piece) + 2) // 3)

    if piece.isalpha():
        length = len(piece)
        if length <= 6:
            return 1
        # Longer academic/technical words split into ~4-char subword pieces.
        return 1 + (length - 6 + 3) // 4

    return 1


def count_tokens(text: str) -> int:
    """Count approximate subword tokens in text without fixed char/token assumptions."""
    if not text or not text.strip():
        return 0
    return sum(_estimate_piece_tokens(match.group(0)) for match in _TOKEN_PATTERN.finditer(text))


def split_text_by_token_limit(text: str, max_tokens: int) -> list[str]:
    """Split a long single block on word boundaries so each piece fits max_tokens."""
    if max_tokens <= 0:
        raise ValueError("max_tokens must be greater than 0.")

    words = text.split()
    if not words:
        return []

    segments: list[str] = []
    current_words: list[str] = []
    current_tokens = 0

    for word in words:
        word_tokens = max(1, count_tokens(word))

        # Handle an unusually long unbroken token (e.g. a very long URL/identifier).
        if word_tokens > max_tokens:
            if current_words:
                segments.append(" ".join(current_words))
                current_words = []
                current_tokens = 0
            segments.extend(_split_oversized_token(word, max_tokens))
            continue

        if current_words and current_tokens + word_tokens > max_tokens:
            segments.append(" ".join(current_words))
            current_words = [word]
            current_tokens = word_tokens
        else:
            current_words.append(word)
            current_tokens += word_tokens

    if current_words:
        segments.append(" ".join(current_words))

    return segments


def _split_oversized_token(token: str, max_tokens: int) -> list[str]:
    """Split an unbroken string exceeding max_tokens without losing characters."""
    # Approximately 4 characters per subword token for worst-case unbroken strings.
    approx_chars = max(4, max_tokens * 4)
    pieces: list[str] = []
    idx = 0
    while idx < len(token):
        end = min(len(token), idx + approx_chars)
        chunk = token[idx:end]
        while len(chunk) > 1 and count_tokens(chunk) > max_tokens:
            end -= 1
            chunk = token[idx:end]
        pieces.append(chunk)
        idx = end
    return pieces
