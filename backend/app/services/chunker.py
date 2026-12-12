"""Split a document into overlapping chunks so each piece fits an embedding / prompt."""
import re

# Sentence endings: . ! ?  Hindi/Marathi danda  Arabic ?  (followed by a space)  and  Chinese/Japanese 。！？ (no space used)
SENTENCE_END = r"(?<=[.!?\u0964\u0965\u061f])\s+|(?<=[\u3002\uff01\uff1f])\s*"


def _split_long(piece: str, size: int) -> list[str]:
    """Break one oversized paragraph on sentence ends, then on words, never mid-word."""
    sentences = re.split(SENTENCE_END, piece)
    out, cur = [], ""
    for sent in sentences:
        while len(sent) > size:  # a single huge sentence: cut at the last space before `size`
            cut = sent.rfind(" ", 0, size)
            cut = cut if cut > 0 else size
            if cur:
                out.append(cur)
                cur = ""
            out.append(sent[:cut].strip())
            sent = sent[cut:].strip()
        if len(cur) + len(sent) + 1 <= size:
            cur = f"{cur} {sent}".strip()
        else:
            if cur:
                out.append(cur)
            cur = sent
    if cur:
        out.append(cur)
    return out


def _overlap_tail(text: str, overlap: int) -> str:
    """Last ~`overlap` characters, starting at a word boundary."""
    if overlap <= 0 or len(text) <= overlap:
        return text if overlap > 0 else ""
    tail = text[-overlap:]
    space = tail.find(" ")
    return tail[space + 1 :] if space != -1 else tail


def chunk_text(text: str, size: int = 800, overlap: int = 150) -> list[str]:
    """Paragraph-aware chunking. Each chunk is at most about size + overlap characters."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    text = text.replace("\x00", " ").replace("\r\n", "\n")
    paragraphs = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    pieces: list[str] = []
    for p in paragraphs:
        p = re.sub(r"\s*\n\s*", " ", p)  # PDFs break lines mid-sentence
        if not p:
            continue
        pieces.extend(_split_long(p, size) if len(p) > size else [p])

    chunks: list[str] = []
    cur = ""
    for piece in pieces:
        if not cur:
            cur = piece
        elif len(cur) + len(piece) + 1 <= size:
            cur = f"{cur} {piece}"
        else:
            chunks.append(cur)
            tail = _overlap_tail(cur, overlap)
            cur = f"{tail} {piece}".strip()
    if cur:
        chunks.append(cur)
    return chunks
