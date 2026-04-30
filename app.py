import os
import re
import json
import time
import hashlib

from flask import Flask, render_template, request, jsonify
import requests

app = Flask(__name__)

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
DEFAULT_MODEL = os.environ.get("ABM_MODEL", "audiobookmaps")
# Max chapter characters sent to the model (full chapter for typical books; raise if needed).
EXCERPT_CHARS = int(os.environ.get("ABM_EXCERPT_CHARS", "32000"))
LLM_NUM_PREDICT = int(os.environ.get("ABM_NUM_PREDICT", "4096"))
LLM_TIMEOUT = int(os.environ.get("ABM_LLM_TIMEOUT", "600"))

# In-memory cache: book_id -> {title, chapters, processed}
_books = {}

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

# Full self-contained prompt for generic models (llama3.1:8b, mistral, etc.)
EXTRACT_PROMPT_FULL = """\
You are a geographic location extractor for historical texts.
The text may be from an OCR scan — ignore stray characters and extra spaces between letters.

Chapter title: {title}

Chapter excerpt:
{text}

Identify every distinct named geographic location in the excerpt that is worth showing on a \
map (battles, cities, rivers, capes, regions, etc.). There is no maximum count — include \
all that appear meaningfully; merge duplicates that refer to the same place.

Reply with ONLY a valid JSON array — no markdown fences, no explanation. Each object must have:
- "title": short display title for the place
- "search_query": modern geocodable place name with region/country
- "caption": one or two sentences on how this map ties to the chapter
- "quote": a short verbatim quote from the excerpt that mentions or clearly implies this place
- "page_number": if the excerpt shows a printed page number (e.g. "11" on its own line, or [p. 12]), use that; otherwise null

Example:
[
  {{"title": "Jamestown", "search_query": "Jamestown, Virginia, USA", "caption": "The colony the ship is supplying; the chapter centres on the James River approach.", "quote": "the infant colony at Jamestown, planted seven months before.", "page_number": 12}},
  {{"title": "James River", "search_query": "James River, Virginia, USA", "caption": "The waterway the Sea Gull ascends toward the settlement.", "quote": "a ship was working its way up the James River in Virginia.", "page_number": null}}
]

Return [] if there are no specific named places."""

# Lean prompt for the custom audiobookmaps model — system prompt is baked into
# the Modelfile, so we just need to supply the chapter data.
EXTRACT_PROMPT_LEAN = """\
Chapter title: {title}

Chapter excerpt:
{text}"""


# ---------------------------------------------------------------------------
# Chapter splitting
# ---------------------------------------------------------------------------

# Each pattern pair: (split_regex, normalise_heading_fn)
# OCR scans often have doubled spaces — \s+ handles them uniformly.
_CHAPTER_PATTERNS = [
    r"(?m)^\s*(CHAPTER\s+[IVXLCDM0-9]+[\s.:—\u2014]*[^\n]*)\s*$",
    r"(?m)^\s*(Chapter\s+[IVXLCDM0-9]+[\s.:—\u2014]*[^\n]*)\s*$",
    r"(?m)^\s*(BOOK\s+[IVXLCDM0-9]+[\s.:—\u2014]*[^\n]*)\s*$",
    r"(?m)^\s*(Book\s+[IVXLCDM0-9]+[\s.:—\u2014]*[^\n]*)\s*$",
    r"(?m)^\s*(PART\s+[IVXLCDM0-9]+[\s.:—\u2014]*[^\n]*)\s*$",
    r"(?m)^\s*(Part\s+[IVXLCDM0-9]+[\s.:—\u2014]*[^\n]*)\s*$",
]


def _normalise_ocr(s: str) -> str:
    """Collapse runs of whitespace inside OCR'd headings to single spaces."""
    return re.sub(r"\s+", " ", s).strip()


def split_chapters(text: str) -> list[dict]:
    """Split plain-text book into chapters. Falls back to word-count chunks."""
    for pattern in _CHAPTER_PATTERNS:
        parts = re.split(pattern, text)
        if len(parts) >= 5:  # heading + body at least twice
            chapters = []
            intro = parts[0].strip()
            if len(intro) > 150:
                chapters.append({"title": "Preface / Introduction", "text": intro})
            for i in range(1, len(parts) - 1, 2):
                heading = _normalise_ocr(parts[i])
                body = (parts[i + 1].strip()) if i + 1 < len(parts) else ""
                if len(body) > 80:
                    chapters.append({"title": heading, "text": body})
            if len(chapters) >= 2:
                for idx, ch in enumerate(chapters):
                    ch["index"] = idx
                return chapters

    # Fallback: 2 000-word sections
    words = text.split()
    chunk_size = 2000
    chapters = []
    for start in range(0, len(words), chunk_size):
        body = " ".join(words[start : start + chunk_size])
        n = start // chunk_size + 1
        chapters.append({"title": f"Section {n}", "text": body, "index": n - 1})
    return chapters


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------


_CUSTOM_MODEL = "audiobookmaps"


def _extract_json_array(raw: str) -> str | None:
    """Find the first top-level JSON array in `raw` (handles strings with ] inside)."""
    start = raw.find("[")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(raw)):
        c = raw[i]
        if in_string:
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                in_string = False
        else:
            if c == '"':
                in_string = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    return raw[start : i + 1]
    return None


def call_llm(chapter_title: str, chapter_text: str, model: str) -> list[dict]:
    """Ask the local Ollama instance to extract locations. Returns a list of dicts."""
    # The custom audiobookmaps model has the full system prompt baked into its
    # Modelfile, so we only need to send the chapter data.
    is_custom = model.lower().startswith(_CUSTOM_MODEL)
    template = EXTRACT_PROMPT_LEAN if is_custom else EXTRACT_PROMPT_FULL

    # OCR text can have excessive whitespace — condense it before sending
    clean_text = re.sub(r"[ \t]{2,}", " ", chapter_text)
    clean_text = re.sub(r"\n{3,}", "\n\n", clean_text)

    if EXCERPT_CHARS <= 0:
        excerpt = clean_text[:200_000]  # safety cap when "unlimited"
    else:
        excerpt = clean_text[:EXCERPT_CHARS]
    prompt = template.format(
        title=_normalise_ocr(chapter_title),
        text=excerpt,
    )
    try:
        resp = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.05, "num_predict": LLM_NUM_PREDICT},
            },
            timeout=LLM_TIMEOUT,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "").strip()
        print(f"[LLM] raw response: {raw[:400]}")

        chunk = _extract_json_array(raw)
        if chunk:
            data = json.loads(chunk)
            return [loc for loc in data if isinstance(loc, dict)]
    except Exception as exc:
        print(f"[LLM] error: {exc}")
    return []


# ---------------------------------------------------------------------------
# Geocoding (Nominatim / OSM)
# ---------------------------------------------------------------------------


def geocode(query: str) -> tuple[float, float, str] | None:
    """Return (lat, lon, display_name) or None."""
    time.sleep(1.1)  # Nominatim rate-limit: 1 req/s
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "json", "limit": 1},
            headers={"User-Agent": "AudioBookMaps/1.0 (educational project)"},
            timeout=12,
        )
        resp.raise_for_status()
        data = resp.json()
        if data:
            lat = float(data[0]["lat"])
            lon = float(data[0]["lon"])
            return lat, lon, data[0]["display_name"]
    except Exception as exc:
        print(f"[Geocode] '{query}': {exc}")
    return None


def osm_embed_url(lat: float, lon: float, delta: float = 0.28) -> str:
    return (
        f"https://www.openstreetmap.org/export/embed.html"
        f"?bbox={lon - delta},{lat - delta},{lon + delta},{lat + delta}"
        f"&layer=mapnik&marker={lat},{lon}"
    )


def gmaps_url(lat: float, lon: float) -> str:
    return f"https://www.google.com/maps/@{lat},{lon},12z"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    """Check whether Ollama is reachable and list available models."""
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=4)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        return jsonify({"ok": True, "models": models})
    except Exception:
        return jsonify({"ok": False, "models": []})


@app.route("/api/upload", methods=["POST"])
def api_upload():
    """Receive book text, split into chapters, return chapter manifest."""
    body = request.get_json(force=True)
    text = (body.get("text") or "").strip()
    title = (body.get("title") or "Untitled Book").strip()

    if not text:
        return jsonify({"error": "No text provided"}), 400

    chapters = split_chapters(text)
    book_id = hashlib.md5(text[:600].encode()).hexdigest()[:10]

    _books[book_id] = {
        "title": title,
        "chapters": chapters,
        "processed": {},
    }

    return jsonify(
        {
            "book_id": book_id,
            "chapter_count": len(chapters),
            "chapters": [
                {"index": ch["index"], "title": ch["title"]} for ch in chapters
            ],
        }
    )


@app.route("/api/process", methods=["POST"])
def api_process():
    """
    Run LLM + geocoding for a single chapter.
    Results are cached per book_id + chapter_index.
    """
    body = request.get_json(force=True)
    book_id = body.get("book_id")
    chapter_index = int(body.get("chapter_index", 0))
    model = body.get("model") or DEFAULT_MODEL

    if book_id not in _books:
        return jsonify({"error": "Book not found — upload first"}), 404

    book = _books[book_id]

    # Return cached result if available
    if chapter_index in book["processed"]:
        return jsonify(book["processed"][chapter_index])

    chapters = book["chapters"]
    if chapter_index >= len(chapters):
        return jsonify({"error": "Chapter index out of range"}), 400

    chapter = chapters[chapter_index]
    raw_locs = call_llm(chapter["title"], chapter["text"], model)

    locations = []
    for loc in raw_locs:
        query = loc.get("search_query") or loc.get("name", "") or loc.get("title", "")
        title = loc.get("title") or loc.get("name") or query
        caption = loc.get("caption") or loc.get("description", "")
        quote = loc.get("quote", "")
        page = loc.get("page_number", loc.get("page"))
        if page is not None and not isinstance(page, (int, float, str)):
            page = str(page)

        coords = geocode(query)
        if coords:
            lat, lon, display = coords
            locations.append(
                {
                    "title": title or display,
                    "caption": caption,
                    "quote": quote,
                    "page_number": page,
                    "search_query": query,
                    "lat": lat,
                    "lon": lon,
                    "osm_embed": osm_embed_url(lat, lon),
                    "gmaps": gmaps_url(lat, lon),
                }
            )

    result = {
        "chapter_index": chapter_index,
        "chapter_title": chapter["title"],
        "locations": locations,
        "link_titles": [L["title"] for L in locations],
    }
    book["processed"][chapter_index] = result
    return jsonify(result)


@app.route("/api/fetch-url", methods=["POST"])
def api_fetch_url():
    """Fetch plain text from a URL (Project Gutenberg, etc.)."""
    body = request.get_json(force=True)
    url = (body.get("url") or "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400
    try:
        resp = requests.get(
            url,
            timeout=30,
            headers={"User-Agent": "AudioBookMaps/1.0"},
        )
        resp.raise_for_status()
        text = resp.text
        # Strip HTML tags if the response looks like HTML
        if re.search(r"<html", text[:2000], re.I):
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"&[a-z#0-9]+;", " ", text)
            text = re.sub(r" {2,}", " ", text).strip()
        return jsonify({"text": text[:600_000]})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    print("AudioBook Maps — starting on http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
