import pytest
import requests
from fastapi.testclient import TestClient

import db
import ingest
import queries
from api import app
from nlp_extract import extract_skills, process_postings

client = TestClient(app)


# ---------- Finding skills ----------
@pytest.mark.parametrize("text, expected", [
    ("Python, SQL and Power BI", ["power bi", "python", "sql"]),
    ("PYTHON", ["python"]),
    ("C++ and C#", ["c#", "c++"]),
    ("LLMs and Amazon Web Services", ["aws", "llm"]),
    ("Digital R…", []),            # cut-off word, not the R language
    ("This is an excel…", []),     # cut-off "excellent"
    ("Gardening and cooking", []),
    ("", []),
    (None, []),
])
def test_extract_skills(text, expected):
    assert extract_skills(text) == expected


# ---------- Saving postings ----------
def make_job(job_id, **changes):
    job = {
        "id": job_id,
        "title": "Data Analyst",
        "company": {"display_name": "Acme"},
        "location": {"display_name": "Birmingham"},
        "description": "We use Python and SQL",
        "created": "2026-12-01T09:00:00Z",
        "redirect_url": "https://example.com/job",
    }
    job.update(changes)
    return job


def test_same_job_is_saved_once():
    conn = db.init_db(":memory:")
    assert ingest.store_postings([make_job("1"), make_job("1")], conn) == 1


def test_missing_company_does_not_crash():
    conn = db.init_db(":memory:")
    assert ingest.store_postings([make_job("1", company=None)], conn) == 1


def test_job_without_id_is_skipped():
    conn = db.init_db(":memory:")
    assert ingest.store_postings([make_job(None)], conn) == 0


def test_unsafe_link_is_not_saved():
    conn = db.init_db(":memory:")
    ingest.store_postings([make_job("1", redirect_url="javascript:alert(1)")], conn)
    assert conn.execute("SELECT url FROM postings").fetchone()[0] is None


# ---------- Failed requests ----------
class BrokenSession:
    def get(self, *args, **kwargs):
        raise requests.ConnectionError("https://example.com/?app_key=SECRET")


def test_failed_requests_stop_without_showing_the_key(monkeypatch, capsys):
    monkeypatch.setattr(ingest, "make_session", lambda: BrokenSession())
    with pytest.raises(SystemExit):
        ingest.fetch_postings(pages=1, queries=["data analyst"])
    assert "SECRET" not in capsys.readouterr().out


# ---------- Queries and API (using a small test database) ----------
@pytest.fixture
def small_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    conn = db.init_db(path)
    jobs = [make_job(str(i)) for i in range(9)]
    jobs.append(make_job("9", description="No skills here"))
    ingest.store_postings(jobs, conn)
    process_postings(conn)
    conn.close()
    monkeypatch.setattr(queries, "DB_PATH", path)


def test_totals(small_db):
    totals = queries.get_totals()
    assert totals["postings"] == 10
    assert totals["with_skills"] == 9


def test_trending_share(small_db):
    python = [s for s in queries.trending_skills() if s["skill"] == "python"][0]
    assert python["postings"] == 9
    assert python["share_pct"] == 90.0


def test_trend_is_grouped_by_week(small_db):
    # 1 Dec 2026 is a Tuesday, so its week starts on Monday 30 Nov
    assert queries.skill_trend("python") == [
        {"week": "2026-11-30", "postings": 10, "mentions": 9, "share_pct": 90.0}
    ]


@pytest.mark.parametrize("url, status", [
    ("/health", 200),
    ("/skills/trending?limit=5", 200),
    ("/skills/trending?limit=0", 422),
    ("/skills/trending?limit=101", 422),
    ("/skills/trend?name=PYTHON", 200),
    ("/skills/trend?name=%20python%20", 200),
    ("/skills/trend?name=notaskill", 404),
    ("/skills/trend", 422),
])
def test_api_status_codes(small_db, url, status):
    assert client.get(url).status_code == status