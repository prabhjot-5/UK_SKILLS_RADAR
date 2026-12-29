import os
import requests
from dotenv import load_dotenv
from db import init_db
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

load_dotenv()

QUERIES = [
    "data scientist",
    "machine learning engineer",
    "data analyst",
    "data engineer",
    "python developer",
]

def make_session():
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session

def fetch_postings(pages=2, queries=QUERIES):
    session = make_session()
    all_jobs = []
    failed = 0
    for query in queries:
        for page in range(1, pages + 1):
            url = f"https://api.adzuna.com/v1/api/jobs/gb/search/{page}"
            params = {
                "app_id": os.getenv("ADZUNA_APP_ID"),
                "app_key": os.getenv("ADZUNA_APP_KEY"),
                "what": query,
                "results_per_page": 50
            }
            try:
                response = session.get(url, params=params, timeout=30)
                response.raise_for_status()
                all_jobs.extend(response.json().get("results", []))
            except requests.RequestException as e:
                # don't print e itself, its message contains the API key
                failed += 1
                status = "no response"
                if e.response is not None:
                    status = e.response.status_code
                print(f"Skipped '{query}' page {page}: {type(e).__name__} ({status})")

    if failed == len(queries) * pages:
        raise SystemExit("All requests failed, nothing was fetched.")
    return all_jobs

def store_postings(jobs, conn):
    c = conn.cursor()
    inserted = 0
    for job in jobs:
        # without an id we can't spot duplicates, so skip it
        if not job.get("id"):
            continue
        # only keep normal web links
        url = job.get("redirect_url") or ""
        if not url.startswith("https://"):
            url = None
        c.execute("""INSERT OR IGNORE INTO postings
            (adzuna_id, title, company, location, description, date_posted, url, salary_min, salary_max, category)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                job.get("id"),
                job.get("title"),
                (job.get("company") or {}).get("display_name"),
                (job.get("location") or {}).get("display_name"),
                job.get("description"),
                job.get("created"),
                url,
                job.get("salary_min"),
                job.get("salary_max"),
                (job.get("category") or {}).get("label")
            )
        )
        if c.rowcount > 0:
            inserted += 1
    conn.commit()
    return inserted
if __name__ == "__main__":
    conn = init_db()
    jobs = fetch_postings(pages=2)
    inserted = store_postings(jobs, conn)
    print(f"Fetched {len(jobs)} postings, inserted {inserted} new rows.")
    conn.close()