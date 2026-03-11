# Hydro Ottawa Outage Tracker

## What This Is

A Python-based scraper and web dashboard that continuously records outage data from Hydro Ottawa's Kubra Storm Center platform, storing individual outage markers historically in SQLite. Users can explore a searchable outage timeline with detail panels, date filtering, and map views through a Flask web interface.

## Core Value

Reliable, continuous capture of individual outage events so no outage data is lost — everything else depends on having the historical record.

## Requirements

### Validated

- Scrape individual outage markers from Kubra cluster tiles — v1.0
- Store outage snapshots in SQLite with full event detail — v1.0
- Poll every 15 minutes, detecting new data generations via currentState — v1.0
- Cache stable values (instanceId, viewId, deployment config, report UUIDs) — v1.0
- Handle SSL verification issues with outages.hydroottawa.com — v1.0
- Track outage lifecycle (first seen, updates, resolved) across polling cycles — v1.0
- Handle ETR edge cases: ISO timestamps, "ETR-EXP", null — v1.0
- Distinguish planned outages (SO_ cause codes) from unplanned — v1.0
- Web dashboard with chronological outage timeline — v1.0
- Web dashboard with date range filtering (7d, 30d, 90d, 1y, custom) — v1.0
- Outage detail view (cause, crew status, ETR, duration, location, customers) — v1.0
- Data freshness indicator visible on every page — v1.0
- Planned vs unplanned visual distinction in timeline — v1.0

### Active

- [ ] Outage frequency chart over time (daily/weekly aggregation)
- [ ] Area/neighbourhood rankings by outage history
- [ ] ETR accuracy analytics (predicted vs actual resolution time)
- [ ] Outage duration distribution histogram
- [ ] Filter by cause category
- [ ] Cause breakdown by area
- [ ] Calendar heatmap of worst outage periods
- [ ] Export data to CSV/JSON
- [ ] Granular time filters (1hr, 6hr, 12hr, 1d, 3d) in addition to existing presets

## Current Milestone: v1.1 Analytics

**Goal:** Add analytics visualizations, granular filtering, and data export to the existing dashboard

**Target features:**
- Analytics charts: frequency, area rankings, ETR accuracy, duration distribution
- Enhanced filtering: cause category filter, granular time presets (1hr–3d)
- Data enrichment: cause breakdown by area, calendar heatmap
- Data export: CSV/JSON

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
- Shareable URLs — already implemented in v1.0 (URL query params drive filter state)

## Context

Shipped v1.0 with 3,179 LOC Python across 66 files.
Tech stack: Python 3, httpx, mercantile, SQLite (WAL mode), APScheduler, Flask 3.1, Jinja2, Tailwind CSS, Leaflet, Chart.js.
Architecture: Two separate processes (run_scraper.py + run_api.py) sharing single SQLite file via WAL mode.

## Constraints

- **Tech stack**: Python (scraper + web dashboard), SQLite for storage
- **Polling**: Every 15 minutes
- **SSL**: outages.hydroottawa.com cert can fail verification — must handle with verify=False
- **Deployment**: Local development initially, cloud-ready architecture
- **No auth**: All Kubra endpoints are public/anonymous

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| SQLite over PostgreSQL | Simplest for local dev, portable, no server needed | Good |
| Individual markers over area summaries | Finest granularity, can always aggregate up | Good |
| 15-minute polling interval | Balances data freshness with request volume | Good |
| Python + httpx | Good scraping ecosystem, scoped verify=False | Good |
| Two separate processes | Scraper and dashboard don't interfere; WAL enables concurrent reads | Good |
| Flask app factory pattern | Testable with tmp_path DB injection | Good |
| Fingerprint hash (start_time, cause, lat, lng) | Unique outage identity without server-side ID | Good |

---
*Last updated: 2026-03-11 after v1.1 milestone start*
