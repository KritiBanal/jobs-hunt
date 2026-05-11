import time
import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import build_session, safe_get, normalize_job

SOURCE = "indeed"
RSS_BASE = "https://in.indeed.com/rss"


def scrape(keywords: list[str], locations: list[str]) -> list[dict]:
    session = build_session()
    jobs = []
    for keyword in keywords:
        for location in locations:
            try:
                jobs.extend(_fetch(session, keyword, location))
            except Exception as exc:
                logging.warning("[indeed] %s / %s failed: %s", keyword, location, exc)
            time.sleep(1)
    return jobs


def _fetch(session, keyword: str, location: str) -> list[dict]:
    params = {"q": keyword, "l": location, "sort": "date"}
    resp = safe_get(session, RSS_BASE, params=params)
    if resp is None:
        return []

    # Parse RSS with lxml-xml parser (robust for malformed XML)
    try:
        soup = BeautifulSoup(resp.content, "lxml-xml")
    except Exception:
        soup = BeautifulSoup(resp.content, "lxml")

    items = soup.find_all("item")
    jobs = []
    for item in items:
        try:
            raw_title = _tag(item, "title")
            link = _tag(item, "link") or _tag(item, "guid")
            if not link:
                continue
            # RSS title format: "Job Title - Company Name"
            if " - " in raw_title:
                parts = raw_title.rsplit(" - ", 1)
                title, company = parts[0].strip(), parts[1].strip()
            else:
                title, company = raw_title.strip(), "Unknown"
            loc = _tag(item, "indeed:city") or location
            jobs.append(normalize_job(title, company, loc, link, SOURCE))
        except Exception as exc:
            logging.debug("[indeed] item parse error: %s", exc)

    logging.info("[indeed] %s / %s → %d jobs", keyword, location, len(jobs))
    return jobs


def _tag(soup, name: str) -> str:
    el = soup.find(name)
    return el.get_text(strip=True) if el else ""
