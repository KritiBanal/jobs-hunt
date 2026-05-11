import time
import logging
from urllib.parse import quote_plus

from .base import build_session, safe_get, normalize_job

SOURCE = "naukri"
API_URL = "https://www.naukri.com/jobapi/v3/search"


def scrape(keywords: list[str], locations: list[str]) -> list[dict]:
    session = build_session()
    # Naukri requires specific headers for its internal API
    session.headers.update({
        "appid": "109",
        "systemid": "Naukri",
        "Accept": "application/json",
    })
    jobs = []
    for keyword in keywords:
        for location in locations:
            try:
                jobs.extend(_fetch(session, keyword, location))
            except Exception as exc:
                logging.warning("[naukri] %s / %s failed: %s", keyword, location, exc)
            time.sleep(2)
    return jobs


def _fetch(session, keyword: str, location: str) -> list[dict]:
    params = {
        "noOfResults": 20,
        "urlType": "search_by_key_loc",
        "searchType": "adv",
        "keyword": keyword,
        "location": location,
        "experience": 3,
        "pageNo": 1,
        "sort": "1",  # sort by date
    }
    resp = safe_get(session, API_URL, params=params)
    if resp is None:
        return []
    try:
        data = resp.json()
    except Exception as exc:
        logging.warning("[naukri] JSON parse error for %s / %s: %s", keyword, location, exc)
        return []

    job_details = data.get("jobDetails", [])
    jobs = []
    for item in job_details:
        try:
            title = item.get("title", "")
            company = item.get("companyName", "Unknown")
            placeholders = item.get("placeholders", [])
            loc = placeholders[0].get("label", location) if placeholders else location
            jd_url = item.get("jdURL", "")
            if not jd_url:
                continue
            full_url = "https://www.naukri.com" + jd_url if jd_url.startswith("/") else jd_url
            jobs.append(normalize_job(title, company, loc, full_url, SOURCE))
        except Exception as exc:
            logging.debug("[naukri] item parse error: %s", exc)
    logging.info("[naukri] %s / %s → %d jobs", keyword, location, len(jobs))
    return jobs
