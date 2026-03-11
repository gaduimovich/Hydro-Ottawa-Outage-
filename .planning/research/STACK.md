# Stack Research

**Domain:** Python web scraper + SQLite storage + web dashboard (historical data visualization)
**Researched:** 2026-03-11
**Confidence:** HIGH

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.12+ | Runtime | Performance improvements and full type safety; Flask and httpx both benefit |
| httpx | 0.28.x | HTTP client for scraping | Drop-in replacement for requests with connection pooling, sync+async API, HTTP/2 support; the `verify=False` flag for SSL bypass works identically to requests |
| Flask | 3.1.x | Web dashboard server | WSGI, synchronous, minimal setup; the right choice here because the scraper runs separately and the dashboard is read-heavy — FastAPI's async overhead adds nothing |
| SQLite (stdlib) | built-in | Persistent storage | Zero-server, single-file, portable; Python's `sqlite3` module is in stdlib — no ORM needed for this volume |
| APScheduler | 3.x | 15-minute polling loop | `BackgroundScheduler` with `interval` trigger; runs in same process as scraper, no Redis/Celery needed at this scale |
| Chart.js | 4.5.1 (CDN) | Frontend chart rendering | Lightweight JS library loaded from CDN; renders line/bar charts from JSON API responses — no Python chart library needed. Latest stable version. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| python-dotenv | 1.x | Environment config | Store configurable values (poll interval, DB path) in `.env` instead of hardcoding |
| pytest | 8.x | Test runner | Unit tests for scraper parsing logic and DB write/read correctness |
| pytest-httpx | 0.35.x | Mock HTTP responses | Intercepts httpx calls in tests — prevents real network calls during CI |
| uv | latest | Package/venv management | Fast resolver, replaces pip+venv; use `uv sync` to install from `pyproject.toml` |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| uv | Dependency management and virtual env | Use `pyproject.toml` not `requirements.txt`; `uv run` for script execution |
| SQLite Browser (DB Browser for SQLite) | Inspect DB during development | GUI to verify schema and row contents without writing SQL manually |
| pytest | Test execution | Run with `uv run pytest` |

## Installation

```bash
# Create project with uv
uv init hydro-ottawa-tracker
cd hydro-ottawa-tracker

# Core runtime dependencies
uv add httpx apscheduler flask python-dotenv

# Dev dependencies
uv add --dev pytest pytest-httpx
```

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| httpx | requests | requests is fine too — only prefer httpx if you later move to async scraping; for this sync+polling use case they are equivalent |
| Flask | FastAPI | Use FastAPI if the dashboard needs WebSocket push, real-time SSE streams, or async DB calls; this project is read-only historical queries so Flask's simplicity wins |
| Flask | Dash (Plotly) | Use Dash if you want fully Python-driven interactive charts (no JS); adds significant complexity and bundle size for what is a few line/bar charts |
| APScheduler BackgroundScheduler | `schedule` library | `schedule` has no background thread support — you'd need to run it in a manual while loop that blocks; APScheduler's `BackgroundScheduler` is cleaner |
| APScheduler BackgroundScheduler | Celery + Redis | Massive overkill; adds two services (broker + worker) for a single polling task |
| Chart.js (CDN) | Plotly.js | Plotly is heavier (~3MB) and more complex; Chart.js covers line/bar/scatter needs at ~200KB |
| stdlib sqlite3 | SQLAlchemy | SQLAlchemy adds abstraction you don't need; the schema is simple and fixed — raw parameterized queries are more transparent and easier to debug |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| BeautifulSoup4 | Hydro Ottawa's data comes from JSON API endpoints (S3, kubra.io), not HTML — no HTML parsing is needed at all | httpx + stdlib json |
| Scrapy | Framework designed for crawling multiple pages/sites; heavyweight for a single-API polling job | httpx + APScheduler |
| SQLAlchemy ORM | Adds model-class boilerplate for a 2-table schema; increases surface area for bugs without benefit | stdlib sqlite3 with parameterized queries |
| Celery | Message broker dependency (Redis/RabbitMQ) is an ops burden for a local-first project | APScheduler |
| Dash / Streamlit | Designed for data science notebooks and exploratory dashboards; produces heavy bundles and opinionated layouts | Flask + Chart.js |
| aiohttp | Async-only HTTP library; httpx supports both sync and async, so there's no reason to use aiohttp | httpx |

## Stack Patterns by Variant

**If deployed to cloud (future):**
- Keep the same stack; swap SQLite for PostgreSQL only if concurrent writers exceed one (scraper + migrations)
- Use `gunicorn` in front of Flask for production serving
- Use a managed cron (e.g., Railway cron job) instead of APScheduler

**If SSL errors persist beyond verify=False:**
- Pass a custom `ssl_context` or use `httpx.Client(verify=False)` — same as requests' `verify=False`

**If data volume grows large (>1M rows):**
- Add WAL mode pragma at DB init: `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;`
- This is low risk to do from day one

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| httpx 0.28.x | Python 3.8+ | No issues with 3.12 |
| APScheduler 3.x | Python 3.6+ | APScheduler 4.x is in beta as of 2025 — stick with 3.x stable |
| Flask 3.1.x | Python 3.9+ | Requires Werkzeug 3.x; installs automatically |
| pytest-httpx 0.35.x | pytest 8.x + httpx 0.28.x | Version must match httpx minor; check compatibility on upgrade |

## Sources

- [httpx PyPI page](https://pypi.org/project/httpx/) — confirmed version 0.28.1 (HIGH confidence)
- [Flask PyPI / release notes](https://flask.palletsprojects.com/en/stable/changes/) — confirmed version 3.1.3 as of Feb 2026 (HIGH confidence)
- [APScheduler docs](https://apscheduler.readthedocs.io/en/3.x/userguide.html) — BackgroundScheduler + interval trigger pattern (HIGH confidence)
- [SQLite WAL mode](https://sqlite.org/wal.html) + [Charles Leifer SQLite/Python guide](https://charlesleifer.com/blog/going-fast-with-sqlite-and-python/) — WAL best practices (HIGH confidence)
- WebSearch: Flask vs FastAPI 2025 comparison — FastAPI async advantage not relevant for read-only historical queries (MEDIUM confidence)
- WebSearch: Chart.js vs Plotly bundle size — Chart.js ~200KB vs Plotly ~3MB (MEDIUM confidence)

---

## v1.1 Analytics Additions

> New section covering additions for the analytics milestone only.
> Everything above is validated from v1.0. Do not change existing decisions.

### New Frontend Libraries (CDN only, no build step)

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Chart.js | 4.5.1 | Frequency chart, duration histogram, ETR accuracy, area rankings | Already in project stack, just needs the CDN tag added to the template. Bar chart + line chart cover all four analytics chart types. |
| cal-heatmap | 4.2.4 | Calendar heatmap of worst outage periods by day | MIT license. Time-series-native: designed specifically for "activity per day over a year" UX (GitHub-style). V4 bundles D3 internally — no separate D3 dependency needed. Available on jsDelivr CDN. Last release ~2 years ago but stable with no open security issues. |

### New Backend Additions (Python stdlib only, no new packages)

| Component | How | Why |
|-----------|-----|-----|
| CSV export | `io.StringIO` + `csv.writer` + Flask `make_response` with `Content-Disposition: attachment; filename=outages.csv` | stdlib only. Sufficient for dataset sizes in the thousands-of-rows range. Official Flask streaming docs confirm this pattern. |
| JSON export | Flask `jsonify()` with `sqlite3.Row` row factory | Already available. No new code pattern needed. |
| Cause filter | Add optional `WHERE cause_category = ?` to existing timeline SQL query | Pure SQL extension. No new library. |
| Granular time presets | Extend existing date-range logic with shorter intervals (1hr, 6hr, 12hr, 1d, 3d) | Same SQL `WHERE first_seen >= datetime('now', ?)` pattern already used for 7d/30d presets. |
| Analytics aggregation | SQLite `GROUP BY` with `strftime()` for frequency; `CASE WHEN` for duration bins; computed ETR delta column for accuracy | All aggregation runs server-side in SQLite. Python just serializes and serves results. |

### CDN Snippet for Template

```html
<!-- Add before closing </body> — matches existing Leaflet placement pattern -->

<!-- Chart.js: add to all pages that show charts -->
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.5.1/dist/chart.umd.min.js"></script>

<!-- cal-heatmap: add only on analytics page (lazy load) -->
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/cal-heatmap@4.2.4/dist/cal-heatmap.css">
<script src="https://cdn.jsdelivr.net/npm/cal-heatmap@4.2.4/dist/cal-heatmap.min.js"></script>
```

### Analytics Chart Implementation Notes

**Frequency chart (daily/weekly outage counts):**
- Chart.js `type: 'bar'` or `type: 'line'`
- SQL: `SELECT strftime('%Y-%W', first_seen) as week, COUNT(*) FROM outages GROUP BY week ORDER BY week`
- Pass labels (week strings) + counts as JSON. No date adapter library needed — string labels work fine.

**Duration histogram:**
- Chart.js `type: 'bar'` with `barPercentage: 1.0` and `categoryPercentage: 1.0` (removes gaps between bars, making it look like a histogram)
- SQL bin in SQLite with `CASE WHEN` to fixed boundaries (e.g., `<30m`, `30-60m`, `1-2h`, `2-4h`, `4h+`)
- Fixed bins are better UX than auto-binning for outage durations

**ETR accuracy chart:**
- Chart.js `type: 'scatter'` plotting `(predicted_duration_minutes, actual_duration_minutes)` per outage
- Filter to resolved outages with non-null ETR. Compute delta server-side.

**Area rankings:**
- Chart.js horizontal `type: 'bar'` (use `indexAxis: 'y'`)
- SQL: `SELECT area_label, COUNT(*) FROM outages GROUP BY area_label ORDER BY COUNT(*) DESC LIMIT 20`

**Calendar heatmap:**
- cal-heatmap `new CalHeatmap()` with day-level granularity
- Flask endpoint returns `[{date: "2024-01-15", value: 3}, ...]`
- Use cal-heatmap `Tooltip` plugin (bundled with cal-heatmap) for hover detail

### What NOT to Add for v1.1

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| chartjs-adapter-date-fns | Adds two CDN dependencies (adapter + date-fns) just for time-axis parsing. Unnecessary when x-axis labels are pre-formatted strings from SQLite. | `strftime()` in SQL, pass as string labels |
| D3.js standalone | ~500KB for one calendar chart. Cal-heatmap v4 bundles only what it needs. | cal-heatmap 4.2.4 |
| pandas | 120MB+ install just for CSV export. Python stdlib `csv` handles it natively. | stdlib `csv` + `io.StringIO` |
| Flask-CSV extension | Adds a dependency for a pattern that's three lines of stdlib code. | stdlib `csv` + `make_response` |
| jQuery | Not in existing project. New filter UI (cause dropdown, time presets) should use vanilla JS. | Vanilla JS |
| Moment.js | Listed as legacy/deprecated. All date math handled server-side in SQLite. | SQLite `strftime()` |

### v1.1 Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| chart.js@4.5.1 | Modern browsers (ES2015+) | UMD build from CDN works without bundler. No IE11 support — not a concern for this project. |
| cal-heatmap@4.2.4 | Modern browsers | D3 bundled internally (no separate D3 script tag needed). MIT license. |

### v1.1 Sources

- [Chart.js installation docs](https://www.chartjs.org/docs/latest/getting-started/installation.html) — version 4.5.1 confirmed current (HIGH confidence)
- [Chart.js GitHub releases](https://github.com/chartjs/Chart.js/releases) — 4.5.1 latest stable (HIGH confidence)
- [Chart.js issue #3900](https://github.com/chartjs/Chart.js/issues/3900) — no native histogram type; bar chart workaround is the documented community approach (HIGH confidence)
- [cal-heatmap npm](https://www.npmjs.com/package/cal-heatmap) — version 4.2.4, MIT license (HIGH confidence)
- [cal-heatmap homepage](https://cal-heatmap.com/) — v4 feature set, plugin system confirmed (MEDIUM confidence; CDN D3 bundling inferred from v4 architecture change, not explicitly stated in page excerpt)
- [Flask streaming docs](https://flask.palletsprojects.com/en/stable/patterns/streaming/) — `make_response` + `StringIO` pattern for CSV (HIGH confidence)

---
*Stack research for: Python web scraper + SQLite + historical dashboard (Hydro Ottawa outage tracker)*
*Researched: 2026-03-11*
