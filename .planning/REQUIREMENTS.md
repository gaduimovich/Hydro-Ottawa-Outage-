# Requirements: Hydro Ottawa Outage Tracker

**Defined:** 2026-03-11
**Core Value:** Reliable, continuous capture of individual outage events so no outage data is lost

## v1.1 Requirements

### Analytics

- [x] **ANLY-01**: User can view outage frequency chart over time (daily/weekly aggregation)
- [x] **ANLY-02**: User can view area/neighbourhood rankings by outage history
- [x] **ANLY-03**: User can view ETR accuracy analytics (predicted vs actual resolution time)
- [x] **ANLY-04**: User can view outage duration distribution histogram
- [x] **ANLY-05**: User can filter analytics by cause category
- [x] **ANLY-06**: User can view cause breakdown by area

### Visualization

- [x] **VIZN-01**: User can view geographic heatmap of outage hotspots (replaced calendar heatmap — geographic view more useful)

### Filtering

- [x] **FILT-01**: User can filter timeline with granular presets (1hr, 6hr, 12hr, 1d, 3d)

### Export

- [x] **EXPT-01**: User can export filtered outage data to CSV
- [x] **EXPT-02**: User can export filtered outage data to JSON

## Future Requirements

### Enhanced Features

- **ENHC-03**: User can replay outage lifecycle (crew status, ETR updates over time)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Live outage map | Kubra already provides this; focus is historical analysis |
| Push notifications / alerts | Requires user accounts, notification infrastructure |
| Street-level address search | Kubra data is approximate lat/lng |
| Predictive outage forecasting | Insufficient data, speculative |
| Multi-utility aggregation | Different Kubra instances have different schemas |
| User accounts | Read-only analytical tool, no personalization needed |
| Mobile app | Web dashboard is sufficient |
| Cloud deployment | Local-first for now, cloud-ready architecture |
| Shareable URLs | Already implemented in v1.0 (URL query params) |
| Lifecycle replay | Deferred — lower priority than analytics |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| ANLY-01 | Phase 5 | Complete |
| ANLY-02 | Phase 5 | Complete |
| ANLY-03 | Phase 8 | Complete |
| ANLY-04 | Phase 7 | Complete |
| ANLY-05 | Phase 5 | Complete |
| ANLY-06 | Phase 5 | Complete |
| VIZN-01 | Phase 7 | Complete |
| FILT-01 | Phase 4 | Complete |
| EXPT-01 | Phase 6 | Complete |
| EXPT-02 | Phase 6 | Complete |

**Coverage:**
- v1.1 requirements: 10 total
- Mapped to phases: 10
- Unmapped: 0 ✓

---
*Requirements defined: 2026-03-11*
*Last updated: 2026-03-12 — VIZN-01 updated to geographic heatmap (calendar heatmap no longer relevant)*
