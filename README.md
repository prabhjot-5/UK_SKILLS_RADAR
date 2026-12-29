# UK Skills Radar

A live data pipeline that tracks which skills UK data and machine learning
job adverts are asking for.

Every morning it collects new job adverts from the Adzuna API, finds the
skills mentioned in them, and updates the database behind a dashboard and
an API.

## How it works

```
Adzuna API -> ingest.py -> skills_radar.db -> nlp_extract.py
                                 |
                             queries.py
                             /        \
                        dash.py      api.py
```

| File | What it does |
|---|---|
| `ingest.py` | Downloads job adverts and saves the new ones |
| `db.py` | Creates the SQLite tables |
| `nlp_extract.py` | Finds skills in the adverts with spaCy's PhraseMatcher |
| `queries.py` | All the SQL used by the dashboard and the API |
| `dash.py` | Streamlit dashboard |
| `api.py` | FastAPI service |
| `test_radar.py` | Tests |

GitHub Actions runs `ingest.py` and `nlp_extract.py` every day at 06:00 UTC
and commits the updated database. It also runs the tests on every push.

## Run it on your computer

You need Python 3.11. These commands are for Windows PowerShell.

```powershell
git clone https://github.com/prabhjot-5/UK_SKILLS_RADAR.git
cd UK_SKILLS_RADAR
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

The repo already includes the latest database, so you can start straight away.

Dashboard:

```powershell
.\venv\Scripts\python.exe -m streamlit run dash.py
```

API (then open http://localhost:8000/docs):

```powershell
.\venv\Scripts\python.exe -m uvicorn api:app
```

To collect new adverts yourself, get a free key from
[Adzuna](https://developer.adzuna.com/) and put it in a file called `.env`:

```
ADZUNA_APP_ID=your_id
ADZUNA_APP_KEY=your_key
```

## API

| Endpoint | What it returns |
|---|---|
| `/health` | Whether the API is running |
| `/skills/trending?limit=20` | The most mentioned skills |
| `/skills/trend?name=python` | One skill's share of adverts, week by week |
| `/postings/latest?limit=10` | The newest adverts |

## Run the tests

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\venv\Scripts\python.exe -m pytest
```

## Limits of the data

- Adzuna only gives about the first 500 characters of each advert. A skill is
  found in roughly half of them, so the real percentages are probably higher.
- Only skills on a fixed list are found, so brand new skills are missed until
  they are added.
- Some words are ambiguous. For example, "ReAct" (an AI agent method) is
  counted as React.
- Some jobs are advertised more than once, and each copy is counted.
- The adverts come from five searches for data, machine learning and Python
  jobs, so this is not the whole UK job market.

## Data source

Job adverts come from the [Adzuna](https://www.adzuna.co.uk/) API.