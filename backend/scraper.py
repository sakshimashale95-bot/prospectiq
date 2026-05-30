"""
Core scraping & enrichment logic.
Multi-approach scraper with token-optimized AI extraction.
"""

import re
import time
import json
import random
import logging
from urllib.parse import urljoin, urlparse
from typing import Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

RELEVANT_KEYWORDS = [
    "about", "contact", "service", "services", "team", "company",
    "solution", "solutions", "who-we-are", "what-we-do", "our-work",
    "product", "products", "mission", "vision", "overview",
]

BOILERPLATE_TAGS = [
    "script", "style", "noscript", "iframe", "head",
    "nav", "footer", "aside", "form",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def _safe_get(url: str, timeout: int = 10) -> Optional[requests.Response]:
    for attempt in range(3):
        try:
            time.sleep(random.uniform(0.5, 1.5))
            r = SESSION.get(url, timeout=timeout, allow_redirects=True)
            r.raise_for_status()
            return r
        except Exception as exc:
            logger.debug(f"[{attempt+1}/3] GET {url} failed: {exc}")
    return None


def _clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(BOILERPLATE_TAGS):
        tag.decompose()
    for tag in soup.find_all(style=re.compile(r"display\s*:\s*none")):
        tag.decompose()
    text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s{2,}", " ", text)
    return text[:8000]


def _fuzzy_score(url: str) -> int:
    path = urlparse(url).path.lower()
    return sum(10 for kw in RELEVANT_KEYWORDS if kw in path)


def _extract_links_from_html(base_url: str, html: str) -> list:
    soup = BeautifulSoup(html, "lxml")
    links = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        full = urljoin(base_url, href)
        parsed = urlparse(full)
        base_parsed = urlparse(base_url)
        if parsed.netloc == base_parsed.netloc and parsed.scheme in ("http", "https"):
            links.add(full.split("#")[0].rstrip("/"))
    return list(links)


def _get_sitemap_urls(base_url: str) -> list:
    urls = []
    for path in ["/sitemap.xml", "/sitemap_index.xml", "/sitemap/"]:
        r = _safe_get(urljoin(base_url, path))
        if r and "xml" in r.headers.get("Content-Type", ""):
            soup = BeautifulSoup(r.text, "lxml-xml")
            for loc in soup.find_all("loc"):
                urls.append(loc.text.strip())
            if urls:
                return urls
    return urls


def scrape_relevant_pages(base_url: str, max_pages: int = 5) -> str:
    base_url = base_url.rstrip("/")
    candidate_urls = []

    sitemap_urls = _get_sitemap_urls(base_url)
    if sitemap_urls:
        candidate_urls = sitemap_urls

    if not candidate_urls:
        r = _safe_get(base_url)
        if r:
            candidate_urls = _extract_links_from_html(base_url, r.text)

    scored = sorted(candidate_urls, key=_fuzzy_score, reverse=True)
    top_urls = [base_url] + [u for u in scored if u != base_url][:max_pages - 1]

    chunks = []
    for url in top_urls:
        r = _safe_get(url)
        if r:
            chunk = _clean_html(r.text)
            if chunk:
                chunks.append(f"=== PAGE: {url} ===\n{chunk}")

    if not chunks:
        r = _safe_get(base_url)
        if r:
            chunks.append(_clean_html(r.text))

    combined = "\n\n".join(chunks)
    return combined[:15000]


def extract_emails_from_text(text: str) -> list:
    pattern = r"[a-zA-Z0-9_.+\-]+@[a-zA-Z0-9\-]+\.[a-zA-Z]{2,}"
    emails = list(set(re.findall(pattern, text)))
    return [e for e in emails if not e.endswith((".png", ".jpg", ".gif", ".svg", ".css", ".js"))]


def extract_phones_from_text(text: str) -> list:
    pattern = (
        r"(?:\+?\d{1,3}[\s\-.]?)?"
        r"(?:\(?\d{2,4}\)?[\s\-.]?)"
        r"(?:\d{2,4}[\s\-.]?){2,4}"
        r"\d{2,4}"
    )
    matches = re.findall(pattern, text)
    cleaned = [re.sub(r"\s+", " ", m.strip()) for m in matches if len(re.sub(r"\D", "", m)) >= 7]
    return list(set(cleaned[:5]))
