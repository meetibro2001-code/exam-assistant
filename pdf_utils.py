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