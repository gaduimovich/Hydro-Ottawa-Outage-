# Requirements: Hydro Ottawa Outage Tracker

**Defined:** 2026-03-11
**Core Value:** Reliable, continuous capture of individual outage events so no outage data is lost

## v1 Requirements

### Scraper

- [x] **SCRP-01**: System discovers instanceId and viewId from outages.hydroottawa.com bootstrap
- [x] **SCRP-02**: System fetches currentState to get deploymentId and data generation path
- [x] **SCRP-03**: System fetches deployment configuration to get report UUIDs and field schemas
- [x] **SCRP-04**: System scrapes individual outage markers from cluster tile JSON
- [x] **SCRP-05**: System caches stable values (instanceId, viewId, deploymentId, report UUIDs) in SQLite
- [x] **SCRP-06**: System polls every 15 minutes, skipping when data generation path unchanged
- [x] **SCRP-07**: System tracks outage lifecycle (first_seen, last_seen, resolved) using composite fingerprint (start_time, lat, lng)
- [x] **SCRP-08**: System parses ETR correctly: ISO timestamps, "ETR-EXP", and null
- [x] **SCRP-09**: System distinguishes planned (SO_ cause codes) from unplanned outages
- [x] **SCRP-10**: System handles SSL verification failure on outages.hydroottawa.com without affecting kubra.io requests
- [x] **SCRP-11**: System stores raw Kubra values verbatim in SQLite, normalizing on read

### Dashboard

- [x] **DASH-01**: User can view a chronological timeline of past outages
- [x] **DASH-02**: User can filter outages by date range (presets: 7d, 30d, 90d, 1y, custom)
- [x] **DASH-03**: User can view outage detail: cause, crew status, ETR, duration, location, customers affected
- [x] **DASH-04**: User can see data freshness indicator (last successful scrape timestamp)
- [x] **DASH-05**: User can distinguish planned vs unplanned outages in the timeline

## v2 Requirements

### Analytics

- **ANLY-01**: User can view outage frequency chart over time (daily/weekly aggregation)
- **ANLY-02**: User can view area/neighbourhood rankings by outage history
- **ANLY-03**: User can view ETR accuracy analytics (predicted vs actual resolution time)
- **ANLY-04**: User can view outage duration distribution histogram
- **ANLY-05**: User can filter by cause category

### Enhanced Features

- **ENHC-01**: User can view cause breakdown by area
- **ENHC-02**: User can view calendar heatmap of worst outage periods
- **ENHC-03**: User can replay outage lifecycle (crew status, ETR updates over time)
- **ENHC-04**: User can share dashboard views via persistent URL state
- **ENHC-05**: User can export data to CSV/JSON

## Out of Scope

| Feature | Reason |
|---------|--------|
| Live outage map | Kubra already provides this; focus is historical analysis |
| Push notifications / alerts | Requires user accounts, notification infrastructure — scope explosion |
| Street-level address search | Kubra data is approximate lat/lng, not address-indexed |
| Predictive outage forecasting | Insufficient data, speculative, creates liability |
| Multi-utility aggregation | Different Kubra instances have different schemas |
| User accounts | Read-only analytical tool, no personalization needed |
| Mobile app | Web dashboard is sufficient |
| Cloud deployment | Local-first for now, cloud-ready architecture |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SCRP-01 | Phase 1 | Complete |
| SCRP-02 | Phase 1 | Complete |
| SCRP-03 | Phase 1 | Complete |
| SCRP-04 | Phase 1 | Complete |
| SCRP-05 | Phase 1 | Complete |
| SCRP-06 | Phase 2 | Complete |
| SCRP-07 | Phase 2 | Complete |
| SCRP-08 | Phase 2 | Complete |
| SCRP-09 | Phase 2 | Complete |
| SCRP-10 | Phase 1 | Complete |
| SCRP-11 | Phase 1 | Complete |
| DASH-01 | Phase 3 | Complete |
| DASH-02 | Phase 3 | Complete |
| DASH-03 | Phase 3 | Complete |
| DASH-04 | Phase 3 | Complete |
| DASH-05 | Phase 3 | Complete |

**Coverage:**
- v1 requirements: 16 total
- Mapped to phases: 16
- Unmapped: 0 ✓

---
*Requirements defined: 2026-03-11*
*Last updated: 2026-03-11 after roadmap creation*
