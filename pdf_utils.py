import random

from pypdf import PdfReader


def extract_pages(file):
    """Read every page and return a list like [{"page": 1, "text": "..."}, ...]."""
    reader = PdfReader(file)
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append({"page": number, "text": text})
    return pages


def search_pages(pages, word):
    """Find the pages that contain the word. Ignores capital/small letters."""
    word = word.strip().lower()
    results = []
    if not word:
        return results
    for p in pages:
        count = p["text"].lower().count(word)
        if count > 0:
            results.append({"page": p["page"], "count": count, "text": p["text"]})
    return results


def make_snippet(text, word, size=100):
    """Return a short piece of text around the first match."""
    word = word.strip().lower()
    position = text.lower().find(word)
    if position == -1:
        return ""
    start = max(0, position - size)
    end = min(len(text), position + len(word) + size)
    snippet = text[start:end].replace("\n", " ")
    return ("..." if start > 0 else "") + snippet + ("..." if end < len(text) else "")


def chunk_pages(pages, max_chars=600, overlap=100):
    """Cut each page into small chunks. Every chunk remembers its page number.

    max_chars: roughly how long one chunk can be.
    overlap: how many characters are repeated at the start of the next chunk,
             so a sentence cut in the middle is still found in one of them.
    """
    chunks = []
    for p in pages:
        text = p["text"].strip()
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(start + max_chars, len(text))
            if end < len(text):
                # try to cut at the last line break or space, not in the middle of a word
                cut = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
                if cut > start + max_chars // 2:
                    end = cut
            piece = text[start:end].strip()
            if piece:
                chunks.append({"id": len(chunks), "page": p["page"], "text": piece})
            if end >= len(text):
                break
            new_start = max(end - overlap, start + 1)
            # move forward to the start of a word, so a chunk never begins in the middle of one
            # (but never past the end of this chunk, or text could be skipped)
            probe = new_start
            while probe < end and not text[probe - 1].isspace():
                probe += 1
            start = probe if probe < end else new_start
    return chunks


def sample_chunks(chunks, k=6):
    """Pick k chunks spread across the whole PDF (a different mix each time)."""
    if len(chunks) <= k:
        return list(chunks)
    step = len(chunks) / k
    picked = []
    for i in range(k):
        index = min(int(i * step + random.random() * step), len(chunks) - 1)
        picked.append(chunks[index])
    return picked