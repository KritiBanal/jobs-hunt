import json
import time
import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import build_session, safe_get, normalize_job

SOURCE = "wellfound"
BASE_URL = "https://wellfound.com/jobs"


def scrape(keywords: list[str], locations: list[str]) -> list[dict]:
    session = build_session()
    jobs = []
    # Wellfound location is coarse — use "India" to cover all Indian locations
    seen_queries = set()
    for keyword in keywords:
        if keyword in seen_queries:
            continue
        seen_queries.add(keyword)
        try:
            jobs.extend(_fetch(session, keyword))
        except Exception as exc:
            logging.warning("[wellfound] %s failed: %s", keyword, exc)
        time.sleep(2)
    return jobs


def _fetch(session, keyword: str) -> list[dict]:
    params = {"q": keyword, "location": "India"}
    resp = safe_get(session, BASE_URL, params=params)
    if resp is None:
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    script_tag = soup.find("script", id="__NEXT_DATA__")
    if not script_tag:
        logging.warning("[wellfound] __NEXT_DATA__ not found for '%s'", keyword)
        return []

    try:
        data = json.loads(script_tag.string)
    except Exception as exc:
        logging.warning("[wellfound] JSON parse error for '%s': %s", keyword, exc)
        return []

    jobs = []
    # Navigate the Next.js page props — path may vary; try common structures
    listings = _dig(data, [
        ["props", "pageProps", "jobListings"],
        ["props", "pageProps", "jobs"],
        ["props", "pageProps", "startupJobs"],
    ])
    if not listings:
        logging.warning("[wellfound] no listings found in __NEXT_DATA__ for '%s'", keyword)
        return []

    for item in listings:
        try:
            title = item.get("title", "") or item.get("role", "")
            startup = item.get("startup", {}) or {}
            company = startup.get("name", item.get("companyName", "Unknown"))
            loc = item.get("locationNames", ["India"])
            if isinstance(loc, list):
                loc = ", ".join(loc)
            url = item.get("url", "") or item.get("jobUrl", "")
            if url and not url.startswith("http"):
                url = "https://wellfound.com" + url
            if not url:
                continue
            jobs.append(normalize_job(title, company, loc, url, SOURCE))
        except Exception as exc:
            logging.debug("[wellfound] item parse error: %s", exc)

    logging.info("[wellfound] '%s' → %d jobs", keyword, len(jobs))
    return jobs


def _dig(data: dict, paths: list[list[str]]):
    """Try multiple key paths in a nested dict, return first non-empty result."""
    for path in paths:
        node = data
        for key in path:
            if not isinstance(node, dict):
                break
            node = node.get(key)
        if node:
            return node
    return None
