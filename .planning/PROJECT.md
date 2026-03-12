# Hydro Ottawa Outage Tracker

## What This Is

A Python-based scraper and web dashboard that continuously records outage data from Hydro Ottawa's Kubra Storm Center platform, storing individual outage markers historically in SQLite. Users can explore a searchable outage timeline with detail panels, date filtering, map views, and analytics visualizations (frequency charts, cause breakdowns, area rankings, duration histograms, ETR accuracy, geographic heatmaps) with CSV/JSON export through a Flask web interface.

## Core Value

Reliable, continuous capture of individual outage events so no outage data is lost — everything else depends on having the historical record.

## Requirements

### Validated

- ✓ Scrape individual outage markers from Kubra cluster tiles — v1.0
- ✓ Store outage snapshots in SQLite with full event detail — v1.0
- ✓ Poll every 15 minutes, detecting new data generations via currentState — v1.0
- ✓ Cache stable values (instanceId, viewId, deployment config, report UUIDs) — v1.0
- ✓ Handle SSL verification issues with outages.hydroottawa.com — v1.0
- ✓ Track outage lifecycle (first seen, updates, resolved) across polling cycles — v1.0
- ✓ Handle ETR edge cases: ISO timestamps, "ETR-EXP", null — v1.0
- ✓ Distinguish planned outages (SO_ cause codes) from unplanned — v1.0
- ✓ Web dashboard with chronological outage timeline — v1.0
- ✓ Web dashboard with date range filtering (7d, 30d, 90d, 1y, custom) — v1.0
- ✓ Outage detail view (cause, crew status, ETR, duration, location, customers) — v1.0
- ✓ Data freshness indicator visible on every page — v1.0
- ✓ Planned vs unplanned visual distinction in timeline — v1.0
- ✓ Outage frequency chart over time (daily/weekly aggregation) — v1.1
- ✓ Area/neighbourhood rankings by outage history — v1.1
- ✓ ETR accuracy analytics (predicted vs actual resolution time) — v1.1
- ✓ Outage duration distribution histogram — v1.1
- ✓ Filter analytics by cause category — v1.1
- ✓ Cause breakdown by area — v1.1
- ✓ Geographic heatmap of outage hotspots — v1.1
- ✓ Export data to CSV/JSON — v1.1
- ✓ Granular time filters (1hr, 6hr, 12hr, 1d) — v1.1

### Active

(None — define in next milestone)

### Out of Scope

- Live outage map — Kubra already provides this; focus is historical analysis
- Push notifications / alerts — requires user accounts, notification infrastructure
- Street-level address search — Kubra data is approximate lat/lng
- Predictive outage forecasting — insufficient data, speculative
- Multi-utility aggregation — different Kubra instances have different schemas
- User accounts — read-only analytical tool, no personalization needed
- Mobile app — web dashboard is sufficient
- Cloud deployment — local-first for now, cloud-ready architecture
- Outage lifecycle replay — descoped from v1.1, low priority

## Context

Shipped v1.1 with ~5,000 LOC Python across 54+ files.
Tech stack: Python 3, httpx, mercantile, SQLite (WAL mode), APScheduler, Flask 3.1, Jinja2, Tailwind CSS, Leaflet, Chart.js, Cal-Heatmap (CDN).
Architecture: Two separate processes (run_scraper.py + run_api.py) sharing single SQLite file via WAL mode.
Test suite: 131 tests passing.

## Constraints

- **Tech stack**: Python (scraper + web dashboard), SQLite for storage
- **Polling**: Every 15 minutes
- **SSL**: outages.hydroottawa.com cert can fail verification — must handle with verify=False
- **Deployment**: Local development initially, cloud-ready architecture
- **No auth**: All Kubra endpoints are public/anonymous
- **CDN-only JS**: No npm build step — Chart.js, Leaflet, Cal-Heatmap all via CDN

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| SQLite over PostgreSQL | Simplest for local dev, portable, no server needed | ✓ Good |
| Individual markers over area summaries | Finest granularity, can always aggregate up | ✓ Good |
| 15-minute polling interval | Balances data freshness with request volume | ✓ Good |
| Python + httpx | Good scraping ecosystem, scoped verify=False | ✓ Good |
| Two separate processes | Scraper and dashboard don't interfere; WAL enables concurrent reads | ✓ Good |
| Flask app factory pattern | Testable with tmp_path DB injection | ✓ Good |
| Fingerprint hash (start_time, cause, lat, lng) | Unique outage identity without server-side ID | ✓ Good |
| All aggregation in SQLite | No new Python packages for analytics; keep stack minimal | ✓ Good |
| stream_with_context for exports | Memory-safe from day one, no OOM on large ranges | ✓ Good |
| Chart.js 4 via CDN | No build step, destroy-before-recreate pattern | ✓ Good |
| Geographic heatmap over calendar heatmap | Spatial analysis more useful than temporal calendar view | ✓ Good |
| ETR selection: last snapshot before resolution | Business rule documented in code; coverage threshold at 30% | ✓ Good |

---
*Last updated: 2026-03-12 after v1.1 Analytics milestone*
