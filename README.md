# Hydro Ottawa Outage Tracker (Vibe Coded)

A Python web application that scrapes and analyzes power outage data from Hydro Ottawa's Kubra Storm Center platform. It continuously records individual outage markers in SQLite and serves an interactive dashboard with analytics, geographic heatmaps, and data export.

> **Vibe Coded** with [Claude Code](https://claude.ai/claude-code) and the [Get Shit Done (GSD)](https://github.com/gsd-build/get-shit-done) workflow framework.

https://github.com/user-attachments/assets/fe2b9f68-1457-4729-894c-bd3d91529874

## Features

- **Live Scraping** — Polls Kubra cluster tiles every 15 minutes, tracking each outage from first detection through resolution
- **Outage Timeline** — Chronological feed with detail panels showing cause, crew status, ETR, duration, location, and customers affected
- **Analytics Dashboard** — Outage frequency charts, area rankings, ETR accuracy scatter plots, duration histograms, cause breakdowns, and a geographic heatmap
- **Data Export** — Streaming CSV and JSON exports with date range and cause filtering
- **Dark Mode** — Full dark mode support across all pages

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12+, Flask, APScheduler, httpx |
| Frontend | Tailwind CSS, Chart.js, Leaflet, Cal-Heatmap (all CDN, no build step) |
| Database | SQLite (WAL mode) |
| Tests | pytest (131 tests) |

## Quick Start

```bash
# Clone and install dependencies
git clone <repo-url> && cd hydroOttawa
uv sync

# Copy environment config
cp .env.example .env

# Run a one-shot scrape to populate the database
uv run python run_scraper.py

# Start the dashboard
uv run python run_api.py
# → http://localhost:5000

# (Optional) Start continuous polling every 15 minutes
uv run python run_scheduler.py
```

## Project Structure

```
├── scraper/                 # Scraping & storage logic
│   ├── kubra_client.py      # HTTP client, Kubra discovery chain
│   ├── storage.py           # SQLite init, upsert, resolution detection
│   ├── etr_parser.py        # ETR string parsing
│   └── state.py             # Cached Kubra config state
├── dashboard/               # Flask app & routes
│   ├── __init__.py          # App factory
│   ├── routes.py            # API endpoints
│   ├── queries.py           # Read helpers
│   ├── analytics_queries.py # Aggregation functions
│   ├── neighbourhoods.py    # Geographic grid lookups
│   └── templates/
├── db/
│   ├── schema.sql           # Initial schema
│   └── migrations/          # Lifecycle & analytics indexes
├── tests/                   # 12 test modules
├── run_api.py               # Flask entry point (port 5000)
├── run_scraper.py           # Single-shot scraper
└── run_scheduler.py         # Continuous polling scheduler
```

## Database Schema

| Table | Purpose |
|-------|---------|
| `snapshots` | One row per poll cycle |
| `outages` | One row per unique outage (identified by fingerprint hash) |
| `outage_snapshots` | Append-only junction table tracking per-snapshot state |
| `scraper_state` | Cached Kubra discovery values |
| `scraper_metrics` | Operational observability |

## Running Tests

```bash
uv run pytest
```

## How It Works

1. The scraper discovers Kubra's active deployment config (instance ID, layer IDs, report UUIDs)
2. It fetches vector tile clusters covering Ottawa's bounding box
3. Each outage marker is fingerprinted via SHA-256 of `(start_time, cause, lat, lng)` for identity
4. New outages are inserted; existing ones are updated; missing ones are marked resolved
5. The Flask dashboard reads from SQLite to render the timeline, analytics, and exports

## License

Private — not licensed for redistribution.
