# Pitfalls Research

**Domain:** Web scraper + SQLite historical tracker for Kubra Storm Center outage data
**Researched:** 2026-03-11
**Confidence:** MEDIUM — Kubra-specific pitfalls verified from community scrapers (fgregg/kubra, openkentuckiana/kubra-scraper, open-austin/energy-outage); general scraper/SQLite patterns verified from multiple sources

---

## Critical Pitfalls

### Pitfall 1: Outage Identity and Lifecycle Tracking Without a Stable ID

**What goes wrong:**
Kubra individual outage markers do not have a guaranteed stable unique ID across polling cycles. Two poll cycles may contain the same physical outage represented as different objects (different internal IDs, or no ID at all), causing the tracker to create duplicate outage records rather than updating the existing lifecycle. The historical record becomes fragmented and unusable — counts double, durations are wrong, "first seen" timestamps are incorrect.

**Why it happens:**
Developers assume the data model has a primary key they can rely on (like a database row ID). Kubra's cluster tile JSON is a live snapshot, not a changelog. Field values like lat/lng, start_time, and cause are the only stable anchors. Without a deliberate identity resolution strategy at insertion time, every poll snapshot looks like new data.

**How to avoid:**
Design a composite natural key for identity before writing a single row to SQLite. Candidates: `(start_time, lat, lng)` or `(start_time, cause, lat_rounded, lng_rounded)`. Store a `fingerprint` hash of these stable fields. On each poll, match incoming markers against existing open outages by fingerprint, then update rather than insert. Only create a new record when no fingerprint match exists.

**Warning signs:**
- Outage count for a single day far exceeds what the Hydro Ottawa outage map showed
- Duplicate outages in SQLite with slightly different `first_seen` but identical `start_time` and coordinates
- Outage durations appear shorter than expected (new record on every cycle)

**Phase to address:**
Data ingestion / scraper core (Phase 1 or equivalent foundation phase)

---

### Pitfall 2: Missing Short-Duration Outages Due to Polling Interval

**What goes wrong:**
A 15-minute polling interval means any outage that starts and resolves between two poll cycles is never recorded. On Kubra, the `currentState` refresh cycle is typically a few minutes — meaning outages can appear and disappear in the source data between your polls. The historical record has a structural blind spot: brief outages (under 15 min) are invisible.

**Why it happens:**
Polling interval is chosen for operational convenience (rate limiting, server load) without considering the data completeness implications. Kubra updates every few minutes but the scraper only checks every 15. No one notices the gap until doing post-event analysis.

**How to avoid:**
Accept the blind spot explicitly and document it in the dashboard. Do not claim "all outages" — claim "outages visible during polling windows." Add a metadata note in the UI: "Outages shorter than ~15 minutes may not appear." Consider whether a tighter polling interval (5 min) is feasible without causing load concerns — Kubra is a public S3/CDN endpoint so rate limiting is not a major concern.

**Warning signs:**
- Post-incident reports from Hydro Ottawa mention outages that do not appear in your database
- Outage duration distribution shows a suspicious cliff at the 15-minute mark

**Phase to address:**
Scraper core design (Phase 1), Dashboard disclaimer copy (Dashboard phase)

---

### Pitfall 3: Stale `currentState` Cache Causing Repeated Processing of Old Data

**What goes wrong:**
The scraper's change-detection logic compares `interval_generation_data` paths from `currentState` to decide whether new data exists. If this comparison is implemented incorrectly (e.g., checking the wrong field, caching the value in memory across restarts), the scraper either re-processes old data on every poll or permanently skips new data after a restart.

**Why it happens:**
`currentState` returns multiple generation paths. It is easy to cache `updatedAt` (epoch millis) rather than the full `interval_generation_data` path, or to compare only the top-level path and miss sub-paths that changed. After a scraper restart, the in-memory cache is gone — the scraper re-processes everything or skips to "latest" without knowing what it already has.

**How to avoid:**
Persist the last-seen `interval_generation_data` path to SQLite (a `scraper_state` table), not in memory. On startup, read from SQLite to resume where polling left off. Compare the full path string for change detection, not just `updatedAt`. Add a test: after restarting the scraper, verify it does not duplicate records from the pre-restart period.

**Warning signs:**
- Duplicate records in the database with identical content but different `scraped_at` timestamps, clustered around scraper restart times
- The scraper logs "new data found" on every poll even during quiet periods

**Phase to address:**
Scraper core / state management (Phase 1)

---

### Pitfall 4: Scraper Infrastructure Goes Down During the Events You Are Trying to Capture

**What goes wrong:**
Ottawa ice storms and major weather events are exactly when power goes out at the location running the scraper. The scraper records nothing during the peak of the event — the most historically interesting data is missing.

**Why it happens:**
The project is scoped as local-first but the problem is self-referential: the infrastructure that monitors power outages is vulnerable to power outages.

**How to avoid:**
Design for cloud deployment from the start even if deploying locally initially. Use environment variables and a `requirements.txt` / `pyproject.toml` so the scraper can be moved to a VPS or cloud service in one step. Keep cloud-readiness as a non-functional requirement tracked from Phase 1. As a short-term mitigation: run on a laptop with a UPS or a machine on a different circuit. Document the deployment gap openly.

**Warning signs:**
- A major Ottawa storm event has no entries in the database for a multi-hour window
- Scraper process requires manual restart after system sleep/reboot

**Phase to address:**
Scraper core (design constraint), Deployment phase (remediation)

---

### Pitfall 5: ETR Field Parsing Breaks on Edge Cases and Silent Corruption

**What goes wrong:**
The ETR field from Kubra has at least three formats: ISO 8601 timestamp string, the string `"ETR-EXP"` (expired), and `null` (not yet estimated). A naive parser that assumes ISO strings will silently corrupt or crash on the non-ISO values. Worse, if a fourth undocumented format appears (e.g., a relative duration, a localized string), the parser stores garbage without error.

**Why it happens:**
Initial development tests against real data that happens to have ISO ETRs. The edge cases only appear later. The `"ETR-EXP"` sentinel is a non-standard string that looks like a bug but is intentional.

**How to avoid:**
Build a defensive ETR parser from day one with explicit handling for each known format and a fallback that stores the raw string in a separate `etr_raw` column rather than dropping the value. Write unit tests against each known variant: ISO timestamp, `"ETR-EXP"`, `null`, and an unknown string. Log a warning (not an exception) when an unrecognized format is encountered so new formats surface quickly.

**Warning signs:**
- ETR columns in SQLite contain `None`, `NaN`, or `0` for records that should have ETR values
- Analysis of ETR accuracy is impossible because the column type is inconsistent

**Phase to address:**
Scraper core / data modeling (Phase 1)

---

### Pitfall 6: Quadkey URL Pattern Breaks When There Are No Active Outages in a Tile

**What goes wrong:**
Kubra tile JSON files for cluster quadkeys only exist when there are active outages in that tile. A 404 from the tile URL is not an error — it is a valid "no outages here" signal. A scraper that treats 404 as an error will generate noisy failure logs, potentially trigger circuit-breaker logic, and may skip re-checking tiles after raising an exception.

**Why it happens:**
Standard HTTP error handling treats 4xx as failures. The semantic inversion (404 = success/empty) is counter-intuitive and easy to miss when the scraper is developed during a period of active outages.

**How to avoid:**
Explicitly handle HTTP 404 from tile URLs as an empty result, not an error. Document this in code comments. Test the tile fetcher with a mock that returns 404 and verify it returns an empty list, not an exception. This was a known pattern in open-austin/energy-outage and fgregg/kubra implementations.

**Warning signs:**
- Logs full of 404 error messages during quiet periods
- The scraper stops polling tiles after the first quiet cycle

**Phase to address:**
Scraper core (Phase 1)

---

### Pitfall 7: SSL Verification Disabled Without Scope Limit

**What goes wrong:**
The `outages.hydroottawa.com` SSL certificate can fail verification, so `verify=False` is needed for that host. If this is applied globally to all requests rather than scoped to the specific host, the scraper silently disables certificate verification for all downstream requests, including kubra.io and S3 — creating a security blind spot and suppressing legitimate SSL warnings about other hosts.

**Why it happens:**
`verify=False` is the quickest fix and is applied to a shared `requests.Session` object used everywhere rather than scoped to the specific problematic domain.

**How to avoid:**
Use separate `requests.Session` objects: one with `verify=False` strictly for `outages.hydroottawa.com` (bootstrap config fetch only), and a default session with `verify=True` for all kubra.io and S3 requests. Log a visible warning at startup when `verify=False` mode is active for the Ottawa host.

**Warning signs:**
- A single session object shared across all hosts in the codebase
- No SSL warnings at startup despite known cert issues

**Phase to address:**
Scraper core (Phase 1)

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Store all data in a single `outages` table, no lifecycle separation | Simpler schema, faster MVP | Can't distinguish "same outage, updated" from "new outage"; duration calculation becomes guesswork | Never — lifecycle tracking is the core value of this project |
| Poll all quadkeys at every cycle regardless of whether `currentState` changed | Simpler control flow | 4x–10x unnecessary S3 requests; burns through any rate limits faster | Never — `currentState` change detection is designed exactly for this |
| Parse all Kubra fields as strings | Avoids type mismatch errors | Breaks aggregation queries (sum, avg) in SQLite and Pandas; ETR accuracy analysis impossible | Only acceptable as a transitional measure while building the typed parser |
| In-memory state for "last seen generation" | No SQLite reads on startup | Entire dedup state lost on every restart; restarts cause duplicate records | Never — state must be persisted |
| Skip `planned_outage` flag (SO_ cause codes) | Simpler schema | Planned outages distort reliability metrics; can't filter them in dashboard | Only acceptable if dashboard explicitly states "includes planned outages" |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Kubra `currentState` API | Treating `updatedAt` as the change signal | Compare the full `interval_generation_data` path string; `updatedAt` can increment without meaningful data change |
| Kubra S3 tile URLs | Constructing URLs manually from quadkeys without the reversed-last-3-chars transform | Use the documented URL construction rule: last 3 chars of quadkey, reversed, as the subdirectory segment |
| `outages.hydroottawa.com` SSL | Applying `verify=False` globally | Scope `verify=False` only to the hydroottawa.com bootstrap request |
| Kubra tile 404s | Raising exception on 404 | Return empty list; 404 is "no outages in this tile" |
| ETR field | Passing directly to `datetime.fromisoformat()` | Defensive parser with explicit branches for ISO string, `"ETR-EXP"`, `null`, and unknown fallback |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Fetching all quadkeys unconditionally on every poll | High request volume during quiet periods; redundant S3 reads | Gate quadkey fetch behind `currentState` change detection | Immediately at scale; subtle in dev where there are few tiles |
| No index on `outage_fingerprint` or `(lat, lng, start_time)` | Dashboard queries slow as history grows | Add index at table creation; do not retrofit later | ~10k+ rows; noticeable at 6 months of history |
| Dashboard runs aggregation queries on every page load | Page load time grows linearly with history | Pre-aggregate summary stats into a `daily_stats` table; refresh after each scrape cycle | After ~3-6 months of 15-minute data |
| Storing full raw JSON tile response per poll cycle | Database grows very large quickly | Only store normalized outage fields; keep raw JSON in a separate debug table or not at all | After 1 week of polling |

---

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| `verify=False` globally | MITM attack on kubra.io or S3 responses silently accepted | Scope `verify=False` to hydroottawa.com bootstrap only |
| Logging full HTTP responses at DEBUG level indefinitely | Response bodies written to disk; disk exhaustion after weeks | Log only status codes and byte counts in production; use rotating log files |
| No input validation on dashboard search/filter parameters | SQLite injection via URL parameters | Use parameterized queries everywhere; never f-string SQL |

---

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Showing outage counts without clarifying "15-min polling may miss short outages" | Users trust the data as complete; misleading for reliability analysis | Add a data completeness disclaimer on every chart |
| Displaying raw ETR values without normalized format | ETR-EXP, null, and ISO strings all appear mixed in timeline | Normalize display: "Not estimated", "Expired", or formatted datetime — never raw strings |
| "Area ranking" calculated from outage count only | High-density areas rank worse simply because more outages are reportable there | Offer ranking by both raw count and customers-affected; let user switch |
| Timezone not displayed on all timestamps | Users in EDT vs EST see different times than stored UTC | Store UTC, display with explicit Ottawa timezone label everywhere |

---

## "Looks Done But Isn't" Checklist

- [ ] **Outage lifecycle tracking:** The scraper inserts records — verify it also updates existing open outages on subsequent polls and marks them resolved when they disappear
- [ ] **ETR accuracy analysis:** ETR column is populated — verify it correctly handles `ETR-EXP`, `null`, and ISO string variants without silent nulling
- [ ] **Change detection:** `currentState` is polled — verify scraper does NOT re-fetch tile data when generation path is unchanged
- [ ] **SSL scoping:** `verify=False` is present — verify it is NOT applied to kubra.io or S3 requests
- [ ] **Planned outage flag:** `cause` field is stored — verify SO_ prefix codes are correctly flagged as `is_planned=True`
- [ ] **Scraper state persistence:** Scraper runs successfully — verify it resumes from last seen generation path after restart without creating duplicates
- [ ] **Dashboard timezone:** Timestamps display correctly — verify Ottawa local time (EDT/EST) is shown, not UTC
- [ ] **404 handling:** Scraper fetches tiles — verify 404 responses return empty list, not logged as errors

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Outage identity fragmentation (duplicate records) | HIGH | Write a migration script to detect and merge duplicates by fingerprint; manual review required for ambiguous cases; lost duration data cannot be recovered |
| Stale generation state after restart (duplicates) | LOW | Run deduplication query against fingerprints; clear `scraper_state` table and let the next poll rebuild it |
| Missing data during scraper downtime | HIGH | Cannot be recovered retroactively from Kubra — data is only live; historical gap must be documented with timestamp range |
| ETR column corruption from bad parser | MEDIUM | Write a repair migration using `etr_raw` column (if preserved); re-parse with corrected logic |
| Global `verify=False` deployed | LOW | Scope to hydroottawa.com session and redeploy; no data loss |

---

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Outage identity / lifecycle tracking | Foundation / data model phase | Fingerprint dedup test: run scraper twice against same source data, verify zero new records on second run |
| Missing short-duration outages | Foundation phase (accept and document) | Dashboard disclaimer present; polling interval documented |
| Stale `currentState` cache | Foundation / scraper core phase | Restart scraper mid-session, verify no duplicate records appear |
| Scraper downtime during events | Foundation (design constraint) + Deployment phase | Cloud deploy runbook exists; scraper has systemd/process restart on failure |
| ETR edge cases | Foundation / data model phase | Unit tests cover ETR-EXP, null, ISO string, and unknown string variants |
| Quadkey 404 handling | Foundation / scraper core phase | Mock 404 test returns empty list without exception |
| SSL scoping | Foundation / scraper core phase | Integration test confirms kubra.io requests use `verify=True` |

---

## Sources

- [fgregg/kubra — Python Kubra scraper](https://github.com/fgregg/kubra)
- [openkentuckiana/kubra-scraper — Original scraper with quadkey logic](https://github.com/openkentuckiana/kubra-scraper)
- [open-austin/energy-outage — Kubra adaptation notes (MIN_ZOOM, quadkey pitfalls)](https://github.com/open-austin/energy-outage)
- [codeforkyana/power-outage-data — kubra_scraper.py source](https://github.com/codeforkyana/power-outage-data/blob/master/kubra_scraper.py)
- [Simon Willison — Tracking PG&E outages, schema: outages/snapshots/outage_snapshots](https://simonwillison.net/2019/Oct/10/pge-outages/)
- [SQLite concurrency / SQLITE_BUSY in metrics-scraper](https://github.com/kubernetes/dashboard/issues/9452)
- [eRT API docs — timezone-naive pitfall in outage APIs](https://reliability.api.publicpower.org/docs/api/outages/index.html)
- [Web scraping mistakes 2025 — Firecrawl](https://www.firecrawl.dev/blog/web-scraping-mistakes-and-fixes)
- [Web scraping disasters — ScrapeGraphAI](https://medium.com/@scrapegraphai/my-most-embarrassing-web-scraping-disasters-and-how-you-can-avoid-them-023c66d84b9d)
- [KUBRA Today release notes](https://today.kubra.com/news/index.html)

---
*Pitfalls research for: Kubra Storm Center scraper + SQLite historical outage tracker*
*Researched: 2026-03-11*
