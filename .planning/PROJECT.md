# Hydro Ottawa Outage Tracker

## What This Is

A Python-based scraper and web dashboard that continuously records outage data from Hydro Ottawa's Kubra Storm Center platform, storing individual outage markers historically in SQLite. Users can explore historical trends, area rankings, and a searchable outage timeline through a web interface.

## Core Value

Reliable, continuous capture of individual outage events so no outage data is lost — everything else depends on having the historical record.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Scrape individual outage markers from Kubra cluster tiles
- [ ] Store outage snapshots in SQLite with full event detail (cause, crew status, ETR, location, customers affected)
- [ ] Poll every 15 minutes, detecting new data generations via currentState
- [ ] Cache stable values (instanceId, viewId, deployment config, report UUIDs)
- [ ] Handle SSL verification issues with outages.hydroottawa.com
- [ ] Track outage lifecycle (first seen, updates, resolved) across polling cycles
- [ ] Web dashboard with historical trend charts (outage frequency, duration, customer impact over time)
- [ ] Web dashboard with area rankings (worst wards/neighbourhoods by outage history)
- [ ] Web dashboard with searchable outage timeline (past outages with cause, duration, ETR accuracy)
- [ ] Handle ETR edge cases: ISO timestamps, "ETR-EXP" (expired), null (not yet estimated)
- [ ] Distinguish planned outages (SO_ cause codes) from unplanned

### Out of Scope

- Live outage map — focus is historical analysis, not real-time visualization
- Mobile app — web dashboard is sufficient
- Notifications/alerts — just record and display
- Cloud deployment — local-first for now, design to be cloud-ready later
- Ward/neighbourhood summary reports — focusing on individual outage markers for granularity

## Context

Hydro Ottawa's outage map runs on Kubra Storm Center. The frontend is a JS SPA loading data from kubra.io APIs and S3 buckets. All public endpoints are anonymous — no authentication required.

**Discovery chain:** HTML page → bootstrap config (instanceId, viewId) → currentState API (deploymentId, data generation path) → configuration (report UUIDs, field schemas) → S3 data bucket (report JSON, cluster tile JSON).

**Individual outage markers** come from quadkey-tiled cluster JSON files. The URL pattern uses the last 3 chars of the quadkey reversed. These files only exist when there are active outages in that tile — 404 means no outages. Each marker includes: start_time, cause, crew_status, cust_a, etr, lat/lng.

**Data refresh cycle:** The currentState endpoint is the heartbeat. New `interval_generation_data` paths indicate fresh data. `updatedAt` is epoch millis of last refresh. Typical cycle is a few minutes.

## Constraints

- **Tech stack**: Python (scraper + web dashboard), SQLite for storage
- **Polling**: Every 15 minutes
- **SSL**: outages.hydroottawa.com cert can fail verification — must handle with verify=False
- **Deployment**: Local development initially, cloud-ready architecture
- **No auth**: All Kubra endpoints are public/anonymous

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| SQLite over PostgreSQL | Simplest for local dev, portable, no server needed | — Pending |
| Individual markers over area summaries | Finest granularity, can always aggregate up | — Pending |
| 15-minute polling interval | Balances data freshness with request volume | — Pending |
| Python | Good scraping ecosystem (requests, BS4), web frameworks (Flask/FastAPI) | — Pending |

---
*Last updated: 2026-03-11 after initialization*
