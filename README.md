# LE&BI Project – ISG Tunis (3rd year LNBI)

Data warehouse + ETL (pygrametl) + dashboard + OLAP + ML, driven from a Streamlit interface.

## Team

| Member | Role | Owns |
|---|---|---|
| Member 1 | Data pipeline | `sql/schema.sql`, `db.py`, `etl.py`, pages 1, 2, 3, 7, README, report assembly |
| Member 2 | Analytics | `dashboard.py`, `olap.py`, `ml.py`, pages 4, 5, 6, video |

Deadline: **Tuesday 8 December, 20:00** (target: submit by 17:00).

## Install

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

1. Create the PostgreSQL database: `createdb le_bi_dw`, then run `psql -d le_bi_dw -f sql/schema.sql`.
2. Copy `config.example.json` to `config.json` and fill in your connection (it is git-ignored).
3. Put the source data folders (P1–P11) in `data/` (git-ignored, not pushed).

## Run

```bash
streamlit run app.py
```

## Project layout

```
app.py              Home page (thin entry point)
db.py               Connection helper              (Member 1)
etl.py              pygrametl ETL                  (Member 1)
dashboard.py        Dashboard queries and charts   (Member 2)
olap.py             OLAP cube operations           (Member 2)
ml.py               Forecast model                 (Member 2)
pages/              One Streamlit page per file; each member edits only their own
sql/schema.sql      Data warehouse DDL
report/             Report sources and screenshots
data/               Raw source files (not committed)
```

## Git workflow

- `main` holds only working, merged code.
- Member 1 works on `feat/pipeline`, Member 2 on `feat/analytics`.
- Pull before you start: `git pull origin main` then merge `main` into your branch.
- Merge into `main` at each sync point (Sunday evening, Monday evening, Tuesday 14:00 freeze).
- Never rename tables or columns in `sql/schema.sql` without telling the other member.
