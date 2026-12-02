"""Part 2a — Chunking.

Two strategies so you can *measure* the difference in the benchmark:

  fixed    - sliding window of N characters (the naive baseline, provided)
  heading  - one chunk per markdown section, prefixed with a breadcrumb
             "Page title > H2 > H3" so a chunk still makes sense out of context (you write it)

Every chunk is a dict:
    {"id": "graph-nexus-features-pdf-export#3", "slug": ..., "title": ..., "section": ...,
     "breadcrumb": "PDF Export > Dependencies", "text": "PDF Export > Dependencies\n\nNone. ..."}
"""
from __future__ import annotations

import re

from .crawl import load_pages

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE = re.compile(r"^```")


def fixed_chunks(page: dict, size: int = 1200, overlap: int = 200) -> list[dict]:
    """Naive baseline: cut the page body every `size` characters with `overlap`."""
    body = page["markdown"]
    out, start, i = [], 0, 0
    while start < len(body):
        text = body[start:start + size]
        out.append(_chunk(page, i, page["title"], text))
        i += 1
        start += size - overlap
    return out


def heading_chunks(page: dict, max_chars: int = 2000) -> list[dict]:
    """One chunk per section, text prefixed with its breadcrumb.

    Rules:
      * A heading line (`## Foo`) starts a new section. Lines inside ``` code fences are
        never headings (code comments often start with '#').
      * The breadcrumb is the page title followed by the *current* H2/H3/... path, e.g.
        "Combos > Arrangements > Lens". The H1 is the page title, do not repeat it.
      * Skip sections whose body (without the breadcrumb) is empty.
      * If a section is longer than `max_chars`, split it on blank lines into pieces of at
        most ~max_chars, each piece keeping the same breadcrumb.
      * Chunk text = breadcrumb + "\\n\\n" + body. Use _chunk() to build the dict.
    """
    chunks: list[dict] = []
    path: list[tuple[int, str]] = []
    section_lines: list[str] = []
    in_code = False

    def flush() -> None:
        body = "\n".join(section_lines).strip()
        if not body:
            return
        breadcrumb = " > ".join([page["title"]] + [title for _, title in path])

        # A blank line inside a code fence belongs to that same paragraph.
        paragraphs: list[str] = []
        lines: list[str] = []
        fenced = False
        for line in body.splitlines():
            if not fenced and not line.strip():
                if lines:
                    paragraphs.append("\n".join(lines).strip())
                    lines = []
                continue
            lines.append(line)
            if _FENCE.match(line.strip()):
                fenced = not fenced
        if lines:
            paragraphs.append("\n".join(lines).strip())

        pieces: list[str] = []
        for paragraph in paragraphs:
            if "```" in paragraph:
                pieces.append(paragraph)  # Keep a fenced code block together.
                continue
            while len(paragraph) > max_chars:
                cut = max(paragraph.rfind(" ", 0, max_chars + 1),
                          paragraph.rfind("\n", 0, max_chars + 1))
                cut = cut if cut > 0 else max_chars
                pieces.append(paragraph[:cut].strip())
                paragraph = paragraph[cut:].strip()
            if paragraph:
                pieces.append(paragraph)

        piece = ""
        for paragraph in pieces:
            if piece and len(piece) + 2 + len(paragraph) > max_chars:
                chunks.append(_chunk(page, len(chunks), breadcrumb, f"{breadcrumb}\n\n{piece}"))
                piece = ""
            piece = f"{piece}\n\n{paragraph}" if piece else paragraph
        if piece:
            chunks.append(_chunk(page, len(chunks), breadcrumb, f"{breadcrumb}\n\n{piece}"))

    for line in page["markdown"].splitlines():
        if _FENCE.match(line.strip()):
            in_code = not in_code
            section_lines.append(line)
            continue
        heading = _HEADING.match(line) if not in_code else None
        if heading:
            flush()
            section_lines = []
            level, title = len(heading.group(1)), heading.group(2).strip()
            if level == 1:
                path = []
            else:
                path = [(n, name) for n, name in path if n < level]
                path.append((level, title))
        else:
            section_lines.append(line)
    flush()
    return chunks


def _chunk(page: dict, i: int, breadcrumb: str, text: str) -> dict:
    return {"id": f"{page['slug']}#{i}", "slug": page["slug"], "title": page["title"],
            "section": page.get("section", ""), "breadcrumb": breadcrumb, "text": text}


def build_chunks(strategy: str = "heading", pages: list[dict] | None = None) -> list[dict]:
    pages = pages if pages is not None else load_pages()
    fn = heading_chunks if strategy == "heading" else fixed_chunks
    return [c for p in pages for c in fn(p)]


if __name__ == "__main__":
    for strategy in ("fixed", "heading"):
        chunks = build_chunks(strategy)
        sizes = sorted(len(c["text"]) for c in chunks)
        print(f"{strategy:8s} {len(chunks):5d} chunks, median {sizes[len(sizes) // 2]} chars, max {sizes[-1]}")
    sample = [c for c in build_chunks("heading") if c["slug"].endswith("pdf-export")][:3]
    for c in sample:
        print("\n---", c["id"], "|", c["breadcrumb"], "\n", c["text"][:300])
