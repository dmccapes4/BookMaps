# AudioBook Maps

A chapter-by-chapter geographic companion for historical audiobooks. Paste or load a plain-text book, and the app uses a local LLM (via Ollama) to identify **all** mappable locations in each chapter and displays them as interactive OpenStreetMap tiles.

---

## Requirements

| Tool | Purpose |
|------|---------|
| Python 3.11+ | Runs the Flask server |
| [Ollama](https://ollama.com) | Local LLM inference |
| Internet access | Nominatim geocoding + OSM map tiles |

---

## Quick start

### 1. Install Ollama and pull a model

```bash
# Download Ollama from https://ollama.com, then:
ollama pull llama3.1:8b
```

Any 7–14 B model works. The app runs fine on a 4-bit quantised 8 B model.

### 2. Install Python dependencies

```bash
cd C:\AudioBookMaps
pip install -r requirements.txt
```

### 3. Start the app

```bash
python app.py
```

Open **http://localhost:5000** in your browser.

---

## Usage

1. **Title page** — enter the book title, choose how to supply the text:
   - **Paste Text** — copy-paste from any source
   - **Upload File** — drag & drop or click to browse for a `.txt` file
   - **Gutenberg URL** — paste the "Plain Text UTF-8" link from Project Gutenberg and the app fetches it automatically
2. Select the Ollama model (auto-detected from your installation).
3. Click **Begin Journey**.
4. Navigate chapters with the **← Prev / Next →** buttons or the sidebar list.
5. Each chapter is processed on first visit (30–90 s depending on model speed). Results are cached for the session so revisiting a chapter is instant.

---

## Good books to try

All available as free plain-text from [Project Gutenberg](https://www.gutenberg.org):

| Book | Author |
|------|--------|
| The Gallic War | Julius Caesar |
| The History of the Peloponnesian War | Thucydides |
| The Anabasis of Alexander | Arrian |
| The Persian Wars | Herodotus |
| Seven Pillars of Wisdom | T.E. Lawrence |
| The Campaigns of Napoleon | David Chandler |

---

## Configuration

| Environment variable | Default | Description |
|---------------------|---------|-------------|
| `OLLAMA_URL` | `http://localhost:11434` | Ollama server URL |
| `ABM_MODEL` | `audiobookmaps` | Default model (overridden in UI) |
| `ABM_EXCERPT_CHARS` | `32000` | Max characters of chapter text sent to the LLM (`0` = unlimited, capped by RAM/context) |
| `ABM_NUM_PREDICT` | `4096` | Ollama max tokens for the JSON response (raise if many locations × long quotes) |
| `ABM_LLM_TIMEOUT` | `600` | Seconds to wait for one chapter’s LLM response |

---

## Notes

- **Rate limiting**: Nominatim (OpenStreetMap's free geocoder) allows 1 request/second. Each geocoded place adds ~1.1 s after the LLM finishes (e.g. 12 places ≈ 13 s of geocoding).
- **Map tiles**: Displayed via OpenStreetMap embeds. Each card also has a "Google Maps ↗" link that opens the location in Google Maps.
- **No API keys needed**: OSM and Nominatim are free and open.
- **Book text is never sent externally**: all LLM work happens locally via Ollama.
# BookMaps
# BookMaps
