# Feature Research

**Domain:** Utility outage historical tracking and analysis dashboard
**Researched:** 2026-03-11
**Confidence:** MEDIUM — based on analysis of comparable projects (openkentuckiana Kubra scraper + Datasette, open-austin energy-outage, PowerOutage.us, DataCapable), industry patterns, and first-party PROJECT.md requirements. No user research yet.

## Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist. Missing these = product feels incomplete.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Outage timeline list | Primary reason users visit — "what outages happened near me?" | LOW | Sortable, filterable list of past outages with cause, start time, duration, customers affected |
| Date range filtering | Can't analyze trends without narrowing time window | LOW | Presets (last 7d, 30d, 90d, 1y) + custom date picker |
| Cause category filter | Users want to distinguish storm vs equipment failure vs planned | LOW | Map SO_ prefixes to human-readable labels (planned/unplanned) |
| Outage frequency chart (over time) | Visual trend is more useful than raw numbers | MEDIUM | Line/bar chart, daily or weekly aggregation |
| Customers affected over time | Scale matters as much as frequency | MEDIUM | Aggregate `cust_a` per period |
| Area/neighbourhood ranking | "Which ward is worst?" is the most common analytical question | MEDIUM | Ranked table by total outages and/or total customer-hours lost |
| ETR accuracy display | Shows whether utility estimates are reliable | MEDIUM | Planned ETR vs actual resolution time per outage |
| Outage detail view | Users need full context on a specific outage event | LOW | Cause, crew status history, ETR timeline, location, duration |
| Planned vs unplanned distinction | Scheduled maintenance is a completely different signal from faults | LOW | SO_ cause code detection already in PROJECT.md requirements |
| Empty state handling | Users visiting during quiet periods need to understand data freshness | LOW | Show last scrape time, "no active outages" message |

### Differentiators (Competitive Advantage)

Features that set the product apart. Not required, but valuable.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| ETR accuracy analytics | No public tool tracks how often Hydro Ottawa's ETR estimates are wrong — this is genuinely novel for Ottawa residents | HIGH | Requires matching first-seen ETR to actual resolution time across polling snapshots |
| Outage lifecycle replay | Show how a single outage event evolved — crew status changes, ETR updates, customer count changes in 15-min increments | MEDIUM | Query all snapshots for a given outage_id and render as timeline |
| Worst-period heatmap | Calendar heatmap (GitHub-style) showing which days/months historically have most outages | MEDIUM | High visual impact, immediately communicates seasonal patterns |
| Cause breakdown by area | Not just "Ward 15 is bad" but "Ward 15 has mostly equipment failures" — actionable for infrastructure advocacy | MEDIUM | Cross-tab of cause category vs geographic area |
| Outage duration distribution | Histogram showing "most outages resolve in X hours" — sets realistic expectations | LOW | Simple aggregation, high analytical value |
| Data freshness indicator | Visible "last updated N minutes ago" builds trust that the data is live | LOW | Show last successful scrape timestamp prominently |
| Persistent URL state | Shareable URLs that encode filter state (date range, area, cause) — enables users to share specific views | MEDIUM | Query string encoding of filter params |

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem good but create problems.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Live outage map | Hydro Ottawa already has one; seems natural to replicate | Out of scope per PROJECT.md; competes with Kubra's own map rather than complementing it with history; real-time rendering adds significant complexity | Show "current active outages" as a simple list/count pulled from latest scrape snapshot |
| Push notifications / alerts | "Tell me when my street loses power" | Requires user accounts, address geocoding, notification infrastructure — enormous scope expansion for v1; also legally grey (re-distributing utility data for commercial-adjacent alerting) | Display current outage data clearly so users can self-check; defer notifications to v2+ |
| Street-level address search | "Is my house affected?" | Kubra data is markers at approximate lat/lng, not address-indexed; geocoding reverse-lookup adds API cost and complexity; results would be imprecise and erode trust | Ward/neighbourhood-level granularity is honest about data precision |
| Predictive outage forecasting | ML-driven "your area is at risk" | Requires substantially more training data than one city's history; results are speculative; creates liability if users make decisions based on predictions | Surface historical frequency clearly and let users draw their own conclusions |
| Multi-utility aggregation | "Show Ontario-wide outages" | Out of scope; each Kubra instance has different instance/view IDs and data schemas; maintenance burden multiplies | Keep scope to Hydro Ottawa only; document scraper architecture to enable forks |
| User accounts / saved preferences | Personalization | Authentication infrastructure, password management, session handling — pure overhead for a read-only analytical tool | Use URL state (persistent filters in query string) for shareability without accounts |
| Social/crowdsourced reports | "I can report an outage myself" | Creates moderation burden; pollutes data quality; Hydro Ottawa's own data is more authoritative | Trust the utility data source; add data source attribution |

## Feature Dependencies

```
[SQLite historical record]
    └──requires──> [Outage timeline list]
    └──requires──> [Outage frequency chart]
    └──requires──> [Area/neighbourhood ranking]
    └──requires──> [ETR accuracy analytics]
    └──requires──> [Outage lifecycle replay]
    └──requires──> [Cause breakdown by area]

[Outage lifecycle tracking (first_seen / last_seen / resolved)]
    └──requires──> [ETR accuracy analytics]
    └──requires──> [Outage lifecycle replay]
    └──requires──> [Outage duration distribution]

[Outage timeline list]
    └──enhanced by──> [Date range filtering]
    └──enhanced by──> [Cause category filter]
    └──enhanced by──> [Planned vs unplanned distinction]
    └──links to──> [Outage detail view]

[Area/neighbourhood ranking]
    └──enhanced by──> [Cause breakdown by area]

[Date range filtering] ──shared by──> [Outage frequency chart]
[Date range filtering] ──shared by──> [Area/neighbourhood ranking]
[Date range filtering] ──shared by──> [Customers affected over time]

[Persistent URL state] ──enhances──> [Date range filtering]
[Persistent URL state] ──enhances──> [Cause category filter]
```

### Dependency Notes

- **SQLite historical record requires everything:** Every dashboard feature is downstream of the scraper storing outage snapshots. The scraper is not optional infrastructure — it is the product's core value.
- **Lifecycle tracking requires multi-snapshot correlation:** Features like ETR accuracy and lifecycle replay require matching an outage across multiple polling cycles by a stable identifier. This logic must exist before analytics features can be built.
- **Filtering is foundational to charts and rankings:** Date range and cause filters should be implemented as shared state (URL query params) before charts are built, so charts consume the same filter context as the timeline list.
- **Outage detail view links from timeline:** The timeline is the entry point; detail view is the drill-down. Build them together or the timeline feels like a dead end.

## MVP Definition

### Launch With (v1)

Minimum viable product — validates that captured data is useful and browsable.

- [ ] Outage timeline list with date range filtering — the primary interface; proves data capture is working and useful
- [ ] Planned vs unplanned distinction — immediately meaningful to Ottawa residents (construction vs fault)
- [ ] Outage detail view — without it the timeline is a list of numbers with no context
- [ ] Outage frequency chart (over time) — visual confirmation that historical accumulation is working
- [ ] Area/neighbourhood ranking — the "killer feature" justifying the project's existence
- [ ] Data freshness indicator — builds trust; shows the scraper is running

### Add After Validation (v1.x)

Features to add once core browsing is working and real users provide feedback.

- [ ] ETR accuracy analytics — requires sufficient historical data to be meaningful (weeks of data minimum); add once baseline history exists
- [ ] Cause category filter — add when the timeline list has enough volume to make filtering useful
- [ ] Customers affected over time — complement to outage frequency; add as second chart
- [ ] Outage duration distribution — quick win after lifecycle tracking is stable
- [ ] Persistent URL state — add when users start wanting to share specific views

### Future Consideration (v2+)

Features to defer until product-market fit is established.

- [ ] Outage lifecycle replay — high complexity, niche use case; defer until core analytics are validated
- [ ] Worst-period calendar heatmap — requires at least 6 months of data to be meaningful
- [ ] Cause breakdown by area — cross-tab analysis; useful but not v1 material
- [ ] Export to CSV/JSON — researcher use case; valid but low urgency

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Outage timeline list | HIGH | LOW | P1 |
| Date range filtering | HIGH | LOW | P1 |
| Planned vs unplanned distinction | HIGH | LOW | P1 |
| Outage detail view | HIGH | LOW | P1 |
| Data freshness indicator | HIGH | LOW | P1 |
| Outage frequency chart | HIGH | MEDIUM | P1 |
| Area/neighbourhood ranking | HIGH | MEDIUM | P1 |
| Cause category filter | MEDIUM | LOW | P2 |
| Customers affected over time | MEDIUM | LOW | P2 |
| ETR accuracy analytics | HIGH | HIGH | P2 |
| Outage duration distribution | MEDIUM | LOW | P2 |
| Persistent URL state | MEDIUM | MEDIUM | P2 |
| Outage lifecycle replay | MEDIUM | HIGH | P3 |
| Worst-period calendar heatmap | MEDIUM | MEDIUM | P3 |
| Cause breakdown by area | MEDIUM | MEDIUM | P3 |
| Export to CSV/JSON | LOW | LOW | P3 |

**Priority key:**
- P1: Must have for launch
- P2: Should have, add when possible
- P3: Nice to have, future consideration

## Competitor Feature Analysis

| Feature | PowerOutage.us | openkentuckiana/Datasette | Hydro Ottawa's own map | Our Approach |
|---------|----------------|--------------------------|------------------------|--------------|
| Historical timeline | Yes (county-level, paid tiers) | Yes (raw SQL queries only) | No — live only | Human-readable timeline list with filters |
| Area rankings | Yes (county/state) | No | No | Ward/neighbourhood ranking table |
| ETR accuracy | No | No | No | Novel differentiator |
| Cause breakdown | No (US data lacks cause codes) | Partial (raw cause codes) | Live view only | Map SO_ codes to human labels |
| Lifecycle tracking | No | 15-min snapshots stored | No | Full lifecycle from scraper polling |
| Planned vs unplanned | No | No | No | First-class filter based on SO_ prefix |
| Export | Yes (paid) | Yes (Datasette CSV export) | No | v2+ |
| Real-time map | Yes | No | Yes (Kubra) | Explicitly out of scope |

## Sources

- [fgregg/kubra scraper (PyPI + GitHub)](https://github.com/fgregg/kubra) — reference implementation confirming 15-min snapshot pattern and SQLite storage
- [openkentuckiana/power-outage-data](https://github.com/openkentuckiana/power-outage-data) — comparable Kubra + Datasette deployment, informs what "raw" looks like vs polished dashboard
- [open-austin/energy-outage](https://github.com/open-austin/energy-outage) — confirms generic Kubra scraper applicability
- [PowerOutage.us enterprise platform](https://poweroutage.us/use-our-data) — commercial benchmark for what paid outage analytics looks like
- [DataCapable outage event mapping](https://datacapable.com/solutions/power-outage-event-mapping/) — enterprise OMS feature reference
- [ETAP Outage Analytics](https://etap.com/product/outage-analytics-reporting) — confirms SAIDI/CAIDI/SAIFI as utility KPIs (out of scope for consumer dashboard)
- [Illuminating_US_Outage_Landscape (GitHub)](https://github.com/ericsun153/Illuminating_US_Outage_Landscape) — academic outage analysis patterns (choropleth, cause bar charts, customer impact over time)
- [Google SRE Book — Outalator](https://sre.google/sre-book/tracking-outages/) — outage tracking philosophy (annotate, group, analyze)

---
*Feature research for: Hydro Ottawa outage scraper and historical tracker*
*Researched: 2026-03-11*
