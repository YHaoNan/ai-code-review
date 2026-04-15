# Backend Bootstrap

## Tech Stack

- Python 3.11+
- Flask
- Flask-SQLAlchemy
- LangChain
- SQLAlchemy
- uv

## Setup

1. Prepare local config:
   - Copy `.env.example` to `.env`
   - Fill MySQL fields: `DB_HOST` `DB_PORT` `DB_USER` `DB_PASSWORD` `DB_NAME` (`DB_CHARSET` optional)
   - Optional pool settings: `DB_POOL_SIZE` `DB_MAX_OVERFLOW` `DB_POOL_RECYCLE`
2. Install dependencies:
   - `uv sync`
3. Run backend:
   - `uv run python run.py`

Backend default URL: `http://127.0.0.1:5000`

## Health Endpoint

- `GET /api/health`
- Returns machine-readable service and database status.
- DB access is initialized via Flask-SQLAlchemy (`db.init_app`) and uses SQLAlchemy connection pooling.

## Configuration Management APIs

Base path: `/api/config`

- Issue Categories
  - `GET /issue-categories`
  - `POST /issue-categories`
  - `PUT /issue-categories/<id>`
  - `DELETE /issue-categories/<id>`
- Severity Levels
  - `GET /severity-levels`
  - `POST /severity-levels`
  - `PUT /severity-levels/<id>`
  - `DELETE /severity-levels/<id>`
- Rules
  - `GET /rules?query=&tag=`
  - `POST /rules`
  - `PUT /rules/<id>`
  - `DELETE /rules/<id>` (referenced rule returns `409`)
- Other Config
  - `GET /other/ignorefiles`
  - `PUT /other/ignorefiles`
- Dictionary
  - `GET /dictionaries/colors`

Key constraints:
- Category/Severity prompt max length: `2000`
- Rule content max length: `2000`
- Rules supports dynamic tags and returns `reference_count`
- Category/Severity color must come from backend dictionary values returned by `GET /dictionaries/colors`

## Unit Tests

- `uv run pytest`
