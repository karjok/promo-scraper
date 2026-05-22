# promo-scraper

Scraper for [katalogpromosi.com](https://katalogpromosi.com/) with optional AI-generated promo copy via OpenRouter.

## Installation

```bash
uv add git+https://github.com/karjok/promo-scraper.git
```

## Quick Start

```python
from dotenv import load_dotenv
from promo import PromoScraper

load_dotenv()

scraper = PromoScraper()
result = scraper.get_promo_data()

if result:
    print(result["title"])
    print(result["text"])
    print(result["image"])
    print(result["ai_promo"])
```

## API

### `PromoScraper(logger=None)`

Create a new scraper instance. Optionally pass a parent logger (see Logging).

### `get_promo_list() -> list[dict]`

Scrape homepage and return raw promo listings.

```python
promos = scraper.get_promo_list()
for p in promos:
    print(p["title"], p["url"])
```

Each item contains: `title`, `desc`, `url`, `cover`, `date`.

### `get_raw_promo_list() -> list[dict]`

Alias for `get_promo_list()`.

### `get_promo_detail(url: str) -> dict | None`

Fetch a single promo page and return its text content + first image.

```python
detail = scraper.get_promo_detail("https://katalogpromosi.com/promo-jsm-superindo-terbaru/")
# {"text": "...", "image": "https://..."}
```

The text body has the last ~430 characters (site footer) stripped.

### `get_promo_data(max_words=200, generate_ai=True) -> dict | None`

High-level helper — picks a random promo, fetches its detail, and optionally generates AI marketing copy.

```python
# With AI copy (default)
data = scraper.get_promo_data()

# Skip AI generation
data = scraper.get_promo_data(generate_ai=False)
```

Returns a dict with all keys from `get_promo_list()` plus:
- `text` — first `max_words` words of the promo body
- `image` — first image URL from the promo page
- `ai_promo` — AI-generated WhatsApp-style message (only when `generate_ai=True`)

### `generate_ai_promo(text: str) -> str | None`

Generate marketing copy for a given promo text using OpenRouter.

## Configuration

Set the following environment variable (via `.env` or otherwise):

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes (for AI features) | OpenRouter API key |

## Logging

By default, `PromoScraper` uses a logger named `"PromoScraper"` with a `StreamHandler` at `DEBUG` level.

To integrate with your app's logger, pass a parent logger:

```python
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MyApp")

scraper = PromoScraper(logger=logger)
# → logs under "MyApp.PromoScraper"
```

## Development

```bash
git clone https://github.com/karjok/promo-scraper.git
cd promo-scraper
uv sync
```
