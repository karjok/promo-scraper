from curl_cffi import Session
from curl_cffi.requests.impersonate import BrowserTypeLiteral
from typing import get_args
from bs4 import BeautifulSoup
from importlib.resources import files
from promo.agent import generate_text
import logging
import random

impersonate_list = list(get_args(BrowserTypeLiteral))
_logger = logging.getLogger("PromoScraper")
if not _logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(name)s - %(levelname)s - %(message)s"))
    _logger.addHandler(_handler)
    _logger.setLevel(logging.DEBUG)

class PromoScraper:
    """Scraper for https://katalogpromosi.com/ with optional AI-generated promo copy.

    Fetches daily promo listings from the website, extracts detailed information
    from each promo page, and can enrich the result with AI-generated marketing
    text via OpenRouter.

    Logging behavior:
        - If a ``logger`` is provided, ``PromoScraper`` creates a child logger
          via ``logger.getChild("PromoScraper")``, inheriting the parent's
          handlers and level.
        - Otherwise, a default ``"PromoScraper"`` logger with a ``StreamHandler``
          and ``DEBUG`` level is used.

    Typical usage::

        scraper = PromoScraper()
        result = scraper.get_promo_data(max_words=200)
        if result:
            print(result["title"], result["ai_promo"])
    """

    def __init__(self, logger: logging.Logger = None):
        """Initialise the scraper with a browser-impersonated HTTP session.

        Args:
            logger: Optional parent logger. When provided, a child logger named
                ``"PromoScraper"`` is created under it.
        """
        self.logger = logger.getChild("PromoScraper") if logger else _logger
        self.base_url = "https://katalogpromosi.com/"
        self.session = Session(impersonate=random.choice(impersonate_list))

    def get_page(self, url: str) -> BeautifulSoup | None:
        """Fetch a URL and return its parsed HTML.

        Args:
            url: The page to fetch.

        Returns:
            A ``BeautifulSoup`` object, or ``None`` if the request fails.
        """
        self.logger.debug("Fetching %s", url)
        try:
            resp = self.session.get(url, timeout=30)
            resp.raise_for_status()
            self.logger.debug("Fetched %s (status %s)", url, resp.status_code)
            return BeautifulSoup(resp.text, "html.parser")
        except Exception as e:
            self.logger.error("Failed to fetch %s: %s", url, e)
            return None

    def get_promo_list(self) -> list:
        """Scrape the homepage and return a list of today's promos.

        Each promo is a dict with the following keys:

        - ``title``  — promo title
        - ``desc``   — short excerpt
        - ``url``    -- link to the full promo page
        - ``cover``  — cover image URL
        - ``date``   — publication date

        Malformed or missing entries are silently skipped.

        Returns:
            A list of promo dicts. Empty if the page could not be fetched or
            the expected container element is missing.
        """
        self.logger.info("Fetching promo list from %s", self.base_url)
        html = self.get_page(self.base_url)
        if html is None:
            self.logger.warning("Could not retrieve homepage")
            return []

        wrapper = html.find("div", {"id": "mh_posts_list-20"})
        if wrapper is None:
            self.logger.warning("Promo list container #mh_posts_list-20 not found")
            return []

        articles = wrapper.find_all("article")
        self.logger.info("Found %d promo articles", len(articles))

        promo_list = []
        for i, article in enumerate(articles):
            try:
                header_link = article.find("header").find("a") if article.find("header") else None
                excerpt_div = article.find("div", {"class": "mh-excerpt"})
                figure_img = article.find("figure").find("img") if article.find("figure") else None
                date_span = article.find("span", {"class": "entry-meta-date"})

                promo_data = {
                    "title": header_link.get("title") if header_link else None,
                    "desc": excerpt_div.get_text(strip=True) if excerpt_div else "",
                    "url": header_link.get("href") if header_link else None,
                    "cover": figure_img.get("data-lazy-src") if figure_img else None,
                    "date": date_span.get_text(strip=True) if date_span else "",
                }
                if promo_data["url"]:
                    promo_list.append(promo_data)
                    self.logger.debug("Parsed promo #%d: %s", i + 1, promo_data["title"])
                else:
                    self.logger.warning("Skipping promo #%d: missing URL", i + 1)
            except Exception as e:
                self.logger.warning("Skipping malformed promo element #%d: %s", i + 1, e)
                continue

        self.logger.info("Successfully parsed %d promos", len(promo_list))
        return promo_list

    def get_promo_detail(self, promo_page_url: str) -> dict | None:
        """Fetch a promo detail page and extract its text and first image.

        The text body has the last ~430 characters (site footer) stripped.

        Args:
            promo_page_url: The URL of the individual promo page.

        Returns:
            A dict with ``text`` (trimmed body) and ``image`` (first image src),
            or ``None`` if the page could not be fetched or parsed.
        """
        self.logger.debug("Fetching promo page: %s", promo_page_url)
        page = self.get_page(promo_page_url)
        if page is None:
            self.logger.warning("Could not retrieve promo page: %s", promo_page_url)
            return None
        content = page.find("div", {"class": "entry-content"})
        if content is None:
            self.logger.warning("Entry content not found in %s", promo_page_url)
            return None

        text_parts = [
            t.get_text(strip=True)
            for t in content.find_all(lambda tag: tag.get_text(strip=True) and tag.name != "script")
        ]
        text = " ".join(text_parts)
        trimmed = text[:-430] if len(text) > 430 else text

        image = None
        for img in content.find_all("img"):
            src = img.get("data-lazy-src") or img.get("src") or img.get("data-src")
            if src and "data:image/svg" not in src:
                image = src
                break

        self.logger.debug("Extracted %d characters from promo page", len(trimmed))
        return {"text": trimmed, "image": image}

    def generate_ai_promo(self, promo_data: str) -> str | None:
        """Generate a short WhatsApp-style marketing message from raw promo text.

        Reads the system prompt from the bundled ``prompt.txt`` and sends it
        together with the promo data to the OpenRouter API.

        Args:
            promo_data: Raw text content of the promo to summarise.

        Returns:
            The AI-generated message, or ``None`` on failure.
        """
        self.logger.info("Generating AI promo text")
        try:
            prompt = files("promo").joinpath("prompt.txt").read_text(encoding="utf-8")
            user_prompt = f"data promo: {promo_data}"
            result = generate_text(system_prompt=prompt, user_prompt=user_prompt)
            if result:
                self.logger.info("AI promo generated successfully (%d chars)", len(result))
            else:
                self.logger.warning("AI promo returned empty result")
            return result
        except Exception as e:
            self.logger.error("AI generation failed: %s", e)
            return None

    def get_raw_promo_list(self) -> list:
        """Return the unprocessed list of today's promos from the homepage.

        This is an alias of :meth:`get_promo_list` — use it when you only
        need the raw listing without any content scraping or AI generation::

            scraper = PromoScraper()
            promos = scraper.get_raw_promo_list()
            for p in promos:
                print(p["title"], p["url"])

        Returns:
            A list of promo dicts (title, desc, url, cover, date).
            Empty if the page could not be fetched.
        """
        return self.get_promo_list()

    def get_promo_data(self, max_words: int = 200, generate_ai: bool = True) -> dict | None:
        """High-level helper: fetch a random promo and optionally enrich it with AI copy.

        Combines :meth:`get_promo_list`, :meth:`get_promo_detail` and
        :meth:`generate_ai_promo` into a single call.

        The returned dict contains all keys from :meth:`get_promo_list` plus:

        - ``text``     — first *max_words* words of the promo body
        - ``image``    — first image URL from the promo page
        - ``ai_promo`` — AI-generated marketing message (only when ``generate_ai=True``)

        Args:
            max_words: Maximum number of words to keep from the raw promo text.
            generate_ai: When ``True`` (default), also generate AI marketing copy.

        Returns:
            A single randomly-selected promo dict with enriched fields, or
            ``None`` if no promos are available.
        """
        self.logger.info("Getting promo data (max_words=%d, generate_ai=%s)", max_words, generate_ai)
        promo_list = self.get_promo_list()
        if not promo_list:
            self.logger.warning("No promos available")
            return None
        selected = random.choice(promo_list)
        self.logger.info("Selected promo: %s", selected["title"])
        page_data = self.get_promo_detail(selected["url"])
        if page_data:
            selected["text"] = " ".join(page_data["text"].split()[:max_words]) if page_data["text"] else ""
            selected["image"] = page_data["image"]
        else:
            selected["text"] = ""
            selected["image"] = None
        selected["ai_promo"] = self.generate_ai_promo(selected["text"]) if generate_ai else None
        self.logger.info("Promo data ready for: %s", selected["title"])
        return selected
