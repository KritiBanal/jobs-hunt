#!/usr/bin/env python3
"""Daily job monitor — scrapes LinkedIn, Indeed, Naukri, and Wellfound."""

import csv
import json
import logging
import os
import sys
from datetime import date
from itertools import product

from scrapers import indeed, linkedin, naukri, wellfound

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)

# ---------------------------------------------------------------------------
# Search configuration
# ---------------------------------------------------------------------------
SEARCH_QUERIES = [
    "Senior Software Engineer",
    "Software Engineer II",
    "Full Stack Engineer",
    "Backend Engineer Java",
    "Spring Boot Developer",
]

LOCATIONS = [
    "Gurugram",
    "Delhi NCR",
    "Bengaluru",
    "Hyderabad",
    "Pune",
    "Mumbai",
    "Remote India",
]

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
SEEN_PATH = os.path.join(DATA_DIR, "seen_jobs.json")
CSV_PATH = os.path.join(DATA_DIR, "all_jobs.csv")
RUNS_DIR = os.path.join(DATA_DIR, "runs")
CSV_FIELDS = ["title", "company", "location", "url", "source", "date_found"]


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------
def load_seen() -> dict:
    if not os.path.exists(SEEN_PATH):
        return {}
    with open(SEEN_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_seen(seen: dict) -> None:
    with open(SEEN_PATH, "w", encoding="utf-8") as f:
        json.dump(seen, f, indent=2)


def filter_new(jobs: list[dict], seen: dict) -> list[dict]:
    new_jobs = []
    seen_in_run = set()
    for job in jobs:
        url = job["url"]
        if url and url not in seen and url not in seen_in_run:
            new_jobs.append(job)
            seen_in_run.add(url)
    return new_jobs


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------
def write_daily_snapshot(jobs: list[dict], run_date: str) -> None:
    os.makedirs(RUNS_DIR, exist_ok=True)
    path = os.path.join(RUNS_DIR, f"{run_date}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(jobs, f, indent=2, ensure_ascii=False)
    logging.info("Wrote %d jobs to %s", len(jobs), path)


def append_to_csv(jobs: list[dict]) -> None:
    file_exists = os.path.exists(CSV_PATH) and os.path.getsize(CSV_PATH) > 0
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, quoting=csv.QUOTE_ALL)
        if not file_exists:
            writer.writeheader()
        for job in jobs:
            writer.writerow({k: job.get(k, "") for k in CSV_FIELDS})


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    today = date.today().isoformat()
    logging.info("=== Job Monitor run: %s ===", today)

    seen = load_seen()
    logging.info("Loaded %d previously seen jobs", len(seen))

    all_raw: list[dict] = []

    scrapers = [
        ("indeed", indeed),
        ("linkedin", linkedin),
        ("naukri", naukri),
        ("wellfound", wellfound),
    ]

    for name, module in scrapers:
        logging.info("--- Scraping %s ---", name)
        try:
            results = module.scrape(SEARCH_QUERIES, LOCATIONS)
            logging.info("[%s] returned %d raw jobs", name, len(results))
            all_raw.extend(results)
        except Exception as exc:
            logging.error("[%s] scraper crashed entirely: %s", name, exc)

    new_jobs = filter_new(all_raw, seen)
    logging.info("New jobs after dedup: %d / %d raw", len(new_jobs), len(all_raw))

    if new_jobs:
        write_daily_snapshot(new_jobs, today)
        append_to_csv(new_jobs)
        for job in new_jobs:
            seen[job["url"]] = today
        save_seen(seen)
    else:
        # Write an empty snapshot so the run is still recorded
        write_daily_snapshot([], today)
        logging.info("No new jobs found today.")

    sources = {j["source"] for j in new_jobs}
    logging.info(
        "=== Done: %d new job(s) from %s ===",
        len(new_jobs),
        ", ".join(sorted(sources)) if sources else "none",
    )


if __name__ == "__main__":
    main()
