import time
import random
import logging

from bs4 import BeautifulSoup

from .base import build_session, safe_get, normalize_job

SOURCE = "linkedin"
BASE_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"


def scrape(keywords: list[str], locations: list[str]) -> list[dict]:
    session = build_session()
    jobs = []
    for keyword in keywords:
        for location in locations:
            try:
                jobs.extend(_fetch(session, keyword, location))
            except Exception as exc:
                logging.warning("[linkedin] %s / %s failed: %s", keyword, location, exc)
    return jobs


def _fetch(session, keyword: str, location: str) -> list[dict]:
    jobs = []
    for start in [0, 25]:
        params = {
            "keywords": keyword,
            "location": location,
            "start": start,
            "count": 25,
            "f_TPR": "r86400",  # past 24 hours
        }
        resp = safe_get(session, BASE_URL, params=params)
        if resp is None:
            logging.warning("[linkedin] no response for %s / %s start=%d", keyword, location, start)
            break
        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.find_all("div", class_="base-card")
        if not cards:
            break
        for card in cards:
            try:
                link_tag = card.find("a", class_="base-card__full-link")
                url = link_tag["href"] if link_tag else ""
                if not url:
                    continue
                title = _text(card, "h3", "base-search-card__title")
                company = _text(card, "h4", "base-search-card__subtitle")
                loc = _text(card, "span", "job-search-card__location")
                jobs.append(normalize_job(title, company, loc, url, SOURCE))
            except Exception as exc:
                logging.debug("[linkedin] card parse error: %s", exc)
        logging.info("[linkedin] %s / %s start=%d → %d cards", keyword, location, start, len(cards))
        time.sleep(random.uniform(1.5, 3.0))
    return jobs


def _text(soup, tag: str, class_: str) -> str:
    el = soup.find(tag, class_=class_)
    return el.get_text(strip=True) if el else ""
