"""Semantic text chunker preserving exact source character offsets."""

import re
from dataclasses import dataclass

_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n+")
_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class TextChunk:
    """A slice of source text with its exact character offsets."""

    index: int
    text: str
    start_offset: int
    end_offset: int
    token_estimate: int


def estimate_tokens(text: str) -> int:
    """Approximate token count using whitespace-delimited words."""
    words = text.split()
    return len(words)


def _split_segments_with_offsets(text: str) -> list[tuple[str, int, int]]:
    """Split text into paragraph/sentence spans preserving exact [start, end) offsets."""
    spans: list[tuple[str, int, int]] = []
    pos = 0
    for match in _PARAGRAPH_SPLIT_RE.finditer(text):
        part_start, part_end = pos, match.start()
        if part_end > part_start:
            spans.append((text[part_start:part_end], part_start, part_end))
        pos = match.end()
    if pos < len(text):
        spans.append((text[pos:], pos, len(text)))

    refined: list[tuple[str, int, int]] = []
    for seg_text, seg_start, _seg_end in spans:
        sub_pos = 0
        for s_match in _SENTENCE_END_RE.finditer(seg_text):
            s_end = s_match.start()
            if s_end > sub_pos:
                piece = seg_text[sub_pos:s_end]
                trimmed = piece.strip()
                if trimmed:
                    lead = len(piece) - len(piece.lstrip())
                    trail = len(piece) - len(piece.rstrip())
                    refined.append((trimmed, seg_start + sub_pos + lead, seg_start + s_end - trail))
            sub_pos = s_match.end()
        if sub_pos < len(seg_text):
            piece = seg_text[sub_pos:]
            trimmed = piece.strip()
            if trimmed:
                lead = len(piece) - len(piece.lstrip())
                trail = len(piece) - len(piece.rstrip())
                refined.append(
                    (trimmed, seg_start + sub_pos + lead, seg_start + len(seg_text) - trail)
                )
    return refined


def _split_oversized_segment(
    text: str,
    start_offset: int,
    max_tokens: int,
    overlap_tokens: int,
) -> list[tuple[str, int, int]]:
    """Split a single long segment by word boundaries while preserving exact offsets."""
    word_matches = list(re.finditer(r"\S+", text))
    if not word_matches:
        return []

    step = max(1, max_tokens - overlap_tokens)
    pieces: list[tuple[str, int, int]] = []
    idx = 0
    while idx < len(word_matches):
        end_idx = min(len(word_matches), idx + max_tokens)
        c_start = start_offset + word_matches[idx].start()
        c_end = start_offset + word_matches[end_idx - 1].end()
        pieces.append(
            (text[word_matches[idx].start() : word_matches[end_idx - 1].end()], c_start, c_end)
        )
        if end_idx >= len(word_matches):
            break
        idx += step
    return pieces


def chunk_text(
    text: str,
    *,
    max_tokens: int = 220,
    overlap_tokens: int = 30,
) -> list[TextChunk]:
    """Split text into semantically coherent chunks keeping exact source offsets."""
    if max_tokens < 1:
        raise ValueError("max_tokens must be >= 1")
    if overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be >= 0 and < max_tokens")

    if not text or not text.strip():
        return []

    raw_segments = _split_segments_with_offsets(text)
    segments: list[tuple[str, int, int]] = []
    for seg_text, seg_start, seg_end in raw_segments:
        if estimate_tokens(seg_text) > max_tokens:
            segments.extend(
                _split_oversized_segment(seg_text, seg_start, max_tokens, overlap_tokens)
            )
        else:
            segments.append((seg_text, seg_start, seg_end))

    chunks: list[TextChunk] = []
    current_group: list[tuple[str, int, int]] = []
    current_tokens = 0

    for seg_text, seg_start, seg_end in segments:
        seg_tokens = estimate_tokens(seg_text)
        if current_group and current_tokens + seg_tokens > max_tokens:
            c_start = current_group[0][1]
            c_end = current_group[-1][2]
            chunk_slice = text[c_start:c_end]
            chunks.append(
                TextChunk(
                    index=len(chunks),
                    text=chunk_slice,
                    start_offset=c_start,
                    end_offset=c_end,
                    token_estimate=estimate_tokens(chunk_slice),
                )
            )
            # Keep trailing segments for overlap if they fit
            overlap_group: list[tuple[str, int, int]] = []
            overlap_count = 0
            for prev_seg in reversed(current_group):
                prev_tokens = estimate_tokens(prev_seg[0])
                if overlap_count + prev_tokens <= overlap_tokens:
                    overlap_group.insert(0, prev_seg)
                    overlap_count += prev_tokens
                else:
                    break
            current_group = overlap_group
            current_tokens = overlap_count

        current_group.append((seg_text, seg_start, seg_end))
        current_tokens += seg_tokens

    if current_group:
        c_start = current_group[0][1]
        c_end = current_group[-1][2]
        chunk_slice = text[c_start:c_end]
        chunks.append(
            TextChunk(
                index=len(chunks),
                text=chunk_slice,
                start_offset=c_start,
                end_offset=c_end,
                token_estimate=estimate_tokens(chunk_slice),
            )
        )

    return chunks
