import time
import logging
from datetime import date
from urllib.parse import urlparse, urlunparse, urlencode, parse_qs

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from fake_useragent import UserAgent
    _ua = UserAgent()
    def _get_ua():
        return _ua.random
except Exception:
    def _get_ua():
        return (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )


def build_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=0)  # retries handled manually in safe_get
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    })
    return session


def safe_get(session: requests.Session, url: str, params: dict = None, retries: int = 2, timeout: int = 10):
    for attempt in range(retries + 1):
        try:
            session.headers["User-Agent"] = _get_ua()
            resp = session.get(url, params=params, timeout=timeout)
            if resp.status_code == 200:
                return resp
            # Don't retry client errors (4xx) — only network errors warrant a retry
            logging.warning("GET %s returned HTTP %s", url, resp.status_code)
            return None
        except requests.RequestException as exc:
            logging.warning("GET %s attempt %d failed: %s", url, attempt + 1, exc)
            if attempt < retries:
                time.sleep(2)
    return None


def normalize_job(title: str, company: str, location: str, url: str, source: str) -> dict:
    return {
        "title": title.strip(),
        "company": company.strip(),
        "location": location.strip(),
        "url": strip_tracking(url),
        "source": source,
        "date_found": date.today().isoformat(),
    }


def strip_tracking(url: str) -> str:
    """Remove query parameters that are tracking-only, keeping stable job identifiers."""
    parsed = urlparse(url)
    # For Indeed, keep only the jk param (job key)
    if "indeed.com" in parsed.netloc:
        qs = parse_qs(parsed.query)
        jk = qs.get("jk", [""])[0]
        clean_query = urlencode({"jk": jk}) if jk else ""
        return urlunparse(parsed._replace(query=clean_query))
    # For others, strip all query params to get the canonical path
    if any(d in parsed.netloc for d in ["linkedin.com", "naukri.com", "wellfound.com"]):
        return urlunparse(parsed._replace(query="", fragment=""))
    return url
