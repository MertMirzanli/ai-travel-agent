"""Searches a destination's Wikivoyage guide by meaning (RAG): the guide is cut into
passages, the passages are embedded once and kept on disk, and a question gets the
passages closest to it."""
import json
import logging
import os
import re
import tempfile
import time
from operator import mul
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

WIKIVOYAGE_API = "https://en.wikivoyage.org/w/api.php"
EMBEDDING_MODEL = "gemini-embedding-2"
EMBEDDING_API = f"https://generativelanguage.googleapis.com/v1beta/models/{EMBEDDING_MODEL}:batchEmbedContents"
EMBEDDING_SIZE = 768
EMBEDDING_BATCH = 100
PASSAGE_CHARS = 1500
MAX_PASSAGES = 60  # the free tier embeds 100 texts a minute
PASSAGES_PER_QUERY = 3
STORY_CHARS = 600
CACHE_DAYS = 30
CACHE_DIR = Path(tempfile.gettempdir()) / "travel-guides"
# Parts of a guide that don't help with a day-by-day plan.
SKIPPED_SECTIONS = {"Districts", "Get in", "Learn", "Work", "Talk", "Connect", "Go next", "Understand", "Sleep"}
HEADING = re.compile(r"^(={2,5}) (.+?) \1$")


class NoGuide(ValueError):
    """Wikivoyage has no guide for this place."""


def guide_url(title: str) -> str:
    return "https://en.wikivoyage.org/wiki/" + requests.utils.quote(title.replace(" ", "_"))


def split_passages(title: str, text: str) -> list[str]:
    """Cuts a guide into passages of whole lines, each starting with its headings."""
    passages: list[str] = []
    path: list[str] = []
    lines: list[str] = []

    def close() -> None:
        if lines:
            passages.append(f"{' > '.join([title, *path])}\n" + "\n".join(lines))
            lines.clear()

    for line in text.splitlines():
        heading = HEADING.match(line.strip())
        if heading:
            close()
            path[len(heading[1]) - 2:] = [heading[2]]
        elif line.strip() and path and path[0] not in SKIPPED_SECTIONS:
            if sum(map(len, lines)) + len(line) > PASSAGE_CHARS:
                close()
            lines.append(line.strip()[:PASSAGE_CHARS])
    close()
    if len(passages) <= MAX_PASSAGES:
        return passages
    # A long guide has many short parts: join neighbours until few enough are left.
    size = -(-len(passages) // MAX_PASSAGES)
    return ["\n".join(passages[i:i + size]) for i in range(0, len(passages), size)]


def _fetch_guide(destination: str, headers: dict) -> tuple[str, str]:
    response = requests.get(WIKIVOYAGE_API, params={
        "action": "query", "format": "json", "formatversion": 2, "redirects": 1, "titles": destination,
        "prop": "extracts|pageprops", "explaintext": 1, "ppprop": "disambiguation",
    }, headers=headers, timeout=8)
    response.raise_for_status()
    page = response.json()["query"]["pages"][0]
    if not page.get("extract") or "disambiguation" in page.get("pageprops", {}):
        raise NoGuide(destination)
    return page["title"], page["extract"]


def embed(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBEDDING_BATCH):
        response = requests.post(EMBEDDING_API, headers={"x-goog-api-key": os.environ["GOOGLE_API_KEY"]}, json={
            "requests": [{
                "model": f"models/{EMBEDDING_MODEL}", "content": {"parts": [{"text": text}]},
                "outputDimensionality": EMBEDDING_SIZE,
            } for text in texts[start:start + EMBEDDING_BATCH]],
        }, timeout=20)
        response.raise_for_status()
        vectors += [item["values"] for item in response.json()["embeddings"]]
    return vectors


def _similarity(a: list[float], b: list[float]) -> float:
    return sum(map(mul, a, b)) / ((sum(map(mul, a, a)) * sum(map(mul, b, b))) ** 0.5 or 1)


def _load_index(destination: str, headers: dict) -> dict:
    """The guide's title, passages and vectors, from disk when it was read before."""
    file = CACHE_DIR / (re.sub(r"\W+", "-", destination.lower()) + ".json")
    if file.exists() and time.time() - file.stat().st_mtime < CACHE_DAYS * 86400:
        return json.loads(file.read_text(encoding="utf-8"))
    title, text = _fetch_guide(destination, headers)
    passages = split_passages(title, text)
    if not passages:
        raise NoGuide(destination)
    index = {"title": title, "passages": passages}
    try:
        index["vectors"] = embed(passages)
    except requests.RequestException as exc:
        logger.warning("Guide not embedded, searching it by words: %s", type(exc).__name__)
        return index  # not kept, so the next plan tries again
    CACHE_DIR.mkdir(exist_ok=True)
    part = file.with_suffix(f".{os.getpid()}.part")  # two plans may read the same guide at once
    part.write_text(json.dumps(index), encoding="utf-8")
    part.replace(file)
    return index


def _by_words(query: str, passage: str) -> float:
    """How much of the query's words the passage has, for when embeddings are not available."""
    words = {word[:5] for word in re.findall(r"\w{3,}", query.lower())}
    return sum(passage.lower().count(word) > 0 for word in words) / (len(words) or 1)


def search(destination: str, queries: list[str], stories: list[str], headers: dict) -> dict:
    """The passages of the guide, and the travelers' stories, that answer the queries best."""
    index = _load_index(destination.split(",")[0].strip(), headers)
    try:
        vectors = embed([*queries, *stories]) if "vectors" in index else None
    except requests.RequestException:
        vectors = None

    def closest(texts: list[str], text_vectors: list | None, limit: int) -> list[str]:
        best: dict[str, None] = {}
        for number, query in enumerate(queries):
            if vectors:
                scores = [_similarity(vectors[number], vector) for vector in text_vectors]
            else:
                scores = [_by_words(query, text) for text in texts]
            ranked = sorted(range(len(texts)), key=scores.__getitem__, reverse=True)
            best |= dict.fromkeys(texts[i] for i in ranked[:limit])
        return list(best)

    result = {
        "guide": index["title"],
        "url": guide_url(index["title"]),
        "passages": closest(index["passages"], index.get("vectors"), PASSAGES_PER_QUERY),
    }
    if stories:
        result["traveler_stories"] = closest(
            [story[:STORY_CHARS] for story in stories], vectors and vectors[len(queries):], 1)
    return result
