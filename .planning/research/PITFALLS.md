# Pitfalls Research

**Domain:** Adding analytics charts, aggregation queries, calendar heatmap, and data export to existing Flask/SQLite outage dashboard
**Researched:** 2026-03-11
**Confidence:** HIGH — SQLite/Flask/Chart.js pitfalls verified from official docs and community sources; ETR accuracy pitfalls derived from schema analysis + known Kubra edge cases

---

## Critical Pitfalls

### Pitfall 1: Aggregation Queries Without Indexes Scan the Entire Table

**What goes wrong:**
Analytics queries — `GROUP BY cause`, `GROUP BY DATE(start_time)`, `COUNT(*)` over time ranges — run as full table scans because the existing schema only has indexes on `fingerprint`, `scraped_at`, and `start_time`. As outage history accumulates (months of 15-minute polls), queries that join `outages` to `outage_snapshots` and group/filter take seconds rather than milliseconds. The dashboard feels fine in development with a small dataset and degrades silently in production.

**Why it happens:**
The v1.0 schema was designed for the timeline (ORDER BY `scraped_at DESC` + pagination). Analytics queries access different columns (`cause`, `is_planned`, `resolved_at`) and different join paths. Developers assume existing indexes will cover new query patterns because the columns were already indexed for something.

**How to avoid:**
Run `EXPLAIN QUERY PLAN` on every new analytics query before shipping. Add composite indexes specifically for analytics access patterns:
```sql
CREATE INDEX idx_outages_cause ON outages(cause);
CREATE INDEX idx_outages_is_planned ON outages(is_planned);
CREATE INDEX idx_outages_resolved_at ON outages(resolved_at);
-- Composite for ETR accuracy queries joining outage_snapshots:
CREATE INDEX idx_outage_snapshots_fp_etr ON outage_snapshots(fingerprint, etr_timestamp);
```
Run `ANALYZE` after adding indexes so the query planner has current statistics.

**Warning signs:**
- Any analytics endpoint takes >200ms in development with a full year of data
- `EXPLAIN QUERY PLAN` shows `SCAN TABLE outages` without `USING INDEX`
- Dashboard slows down progressively as the database grows

**Phase to address:**
Analytics foundation phase (before any chart endpoints are built)

---

### Pitfall 2: ETR Accuracy Numerics Are Silently Wrong When ETR Is NULL or ETR-EXP

**What goes wrong:**
ETR accuracy = `etr_timestamp - resolved_at`. This calculation silently returns NULL for every row where `etr_timestamp` is NULL (not yet estimated) or where `etr` is `"ETR-EXP"` (promise expired). If the query does not filter these rows out before averaging, the average accuracy metric is computed over a fraction of the dataset without any warning. Charts show plausible-looking numbers that are actually wrong.

**Why it happens:**
SQL `AVG()` ignores NULLs silently. `ETR-EXP` rows have `etr_type = 'etr_exp'` and `etr_timestamp = NULL`. Developers write `AVG(etr_timestamp - resolved_at)` and it appears to work — but is only averaging the subset of outages that had a concrete ETR.

How to avoid:
Always be explicit about which rows contribute to ETR accuracy:
```sql
SELECT
    COUNT(*) FILTER (WHERE etr_timestamp IS NOT NULL AND resolved_at IS NOT NULL) AS with_etr,
    COUNT(*) FILTER (WHERE etr IS NULL) AS no_etr,
    COUNT(*) FILTER (WHERE etr_type = 'etr_exp') AS etr_expired,
    AVG(CAST(etr_timestamp AS REAL) - CAST(resolved_at AS REAL))
        FILTER (WHERE etr_timestamp IS NOT NULL AND resolved_at IS NOT NULL) AS avg_accuracy_seconds
FROM outages o
JOIN outage_snapshots os_latest ON ...
```
Display coverage rate alongside accuracy metric: "ETR accuracy measured for X of Y outages (Z% had usable ETR)." Omit the chart or show a disclaimer when coverage is below 30%.

**Warning signs:**
- ETR accuracy chart renders for all time periods even when the data is sparse
- Calculated average accuracy appears artificially low (ETR-EXP rows would skew toward "very late" if miscounted)
- No denominator/coverage number shown alongside the average

**Phase to address:**
ETR accuracy chart phase; the calculation logic should have a dedicated test for each `etr_type` value.

---

### Pitfall 3: Calendar Heatmap Breaks at Density Extremes

**What goes wrong:**
Two failure modes at opposite ends:
1. **Empty day cells show as zero but zero ≠ no data.** A day with zero recorded outages could mean "no outages occurred" or "the scraper was down." Displaying zero as green is misleading — a scraper downtime day looks like a good reliability day.
2. **High-density days break color scale.** If one major storm produces 300 outages in a day and typical days have 1–5, a linear color scale makes all non-storm days look identical (near-zero shade). The heatmap becomes a binary storm/no-storm indicator with no gradation.

**Why it happens:**
Heatmap implementations assume continuous data coverage and linear distribution. Both assumptions fail for outage data: coverage has gaps, and distribution is highly skewed (power-law-like: most days quiet, rare storm days extreme).

**How to avoid:**
- Join calendar data against `snapshots` to distinguish "zero outages but scraper active" from "no scraper data" — render missing-data days with a distinct hatch or gray color.
- Use a log or square-root scale for the color mapping instead of linear: `Math.log1p(count)` normalizes the distribution without losing gradation on quiet days.
- Cap the color scale at the 95th percentile of daily counts to prevent one outlier storm day from washing out all others.

**Warning signs:**
- Any scraper downtime period (e.g., the gap when the power went out) shows as zero-outage (green) rather than missing-data (gray)
- All non-storm days are the same color on the heatmap
- A single major storm day completely dominates the color scale

**Phase to address:**
Calendar heatmap phase; the scraper-downtime gap detection is a prerequisite.

---

### Pitfall 4: Chart.js Rendering Locks the Browser with Undownsampled Time-Series Data

**What goes wrong:**
A frequency chart that plots daily outage counts for 1 year renders ~365 data points — fine. But the same chart rendered with hourly buckets for 90 days is ~2,160 points, and hourly for 1 year is ~8,760 points. With Chart.js animations enabled and no `parsing: false`, the browser main thread stalls for 2–5 seconds rendering the chart. Adding tooltips with rich data makes it worse. Users on lower-end hardware see the tab freeze briefly on every filter change.

**Why it happens:**
Chart.js renders synchronously on the main thread. Animations are enabled by default. Developers test with current data (small date range) and don't test the worst case (1y hourly).

**How to avoid:**
- Disable animations by default: `animation: false` for all analytics charts.
- Set `parsing: false` and provide data already in Chart.js internal format (sorted `{x, y}` objects).
- Cap the maximum number of data points returned from the API at 500. On the server side, choose the bucket size (hourly vs. daily vs. weekly) based on the requested time range: `<7d → hourly`, `7–90d → daily`, `>90d → weekly`.
- Never let the frontend decide bucket size without a backend cap.

**Warning signs:**
- Chart re-renders cause noticeable jank when the filter changes
- Chrome DevTools shows JS execution time >100ms on chart `update()` calls
- The charts feel fast in dev (small SQLite file) but slow after months of data

**Phase to address:**
Frequency chart phase; bucket-size selection logic must be in the API layer, not the frontend.

---

### Pitfall 5: CSV Export Loads Entire Result Set Into Memory

**What goes wrong:**
A naive CSV export fetches all matching rows into a Python list, formats them, and returns the entire string as a Flask response. With a year of 15-minute polling and multiple outage snapshots per outage, a full export can be 50,000+ rows. Loading this into memory spikes RAM, holds the SQLite connection open for the full duration, and blocks the process while serializing. Under the default Flask development server, this hangs all other requests.

**Why it happens:**
`db.execute(sql).fetchall()` followed by `csv.writer` writing to a `StringIO` is the obvious pattern. It works for small datasets. Nobody tests the full-year export.

**How to avoid:**
Use Flask's streaming response with a generator:
```python
from flask import Response, stream_with_context
import csv, io

def generate_csv(db, from_epoch, to_epoch):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(HEADERS)
    yield buf.getvalue()
    buf.truncate(0); buf.seek(0)

    cursor = db.execute(EXPORT_SQL, (from_epoch, to_epoch))
    for row in cursor:
        writer.writerow(row)
        yield buf.getvalue()
        buf.truncate(0); buf.seek(0)

@app.route("/export.csv")
def export_csv():
    db = get_db()
    return Response(
        stream_with_context(generate_csv(db, from_epoch, to_epoch)),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=outages.csv"}
    )
```
Iterate the cursor row-by-row. Never call `.fetchall()` in an export endpoint.

**Warning signs:**
- Export endpoint takes >10 seconds for large date ranges
- Flask process RAM spikes during export
- Other dashboard requests time out while an export is in progress

**Phase to address:**
Data export phase; streaming must be the initial implementation, not a retrofit.

---

### Pitfall 6: New Analytics Routes Break Existing Filter State in URL Params

**What goes wrong:**
The v1.0 dashboard uses URL query params (`?range=30d`, `?from=...&to=...`) for shareable filter state. New analytics pages that add their own params (`?cause=...`, `?granularity=1hr`) can conflict with or stomp on the existing param-parsing logic if `epoch_range_from_params()` is called on routes that now have additional params it does not understand. A missing guard raises a `ValueError` ("Unknown range preset") on a valid analytics URL.

**Why it happens:**
`epoch_range_from_params()` is written to be called on any route, but analytics routes may legitimately have params that the existing function treats as invalid range presets. The function raises on unrecognised `range=` values rather than ignoring them.

**How to avoid:**
Extend `epoch_range_from_params()` to also accept the new granularity presets (`1hr`, `6hr`, `12hr`, `1d`, `3d`) in `_PRESET_DAYS` before adding any routes that use them. Add a test: verify all existing 7d/30d/90d/1y presets still work after the new presets are added. Analytics-specific params (`cause`, `granularity`) should be parsed by their own helpers, separate from the range parser.

**Warning signs:**
- Existing timeline filter links return 400 errors after adding a new analytics route
- `epoch_range_from_params()` receives unexpected `range=` values from analytics pages
- Tests for `epoch_range_from_params()` were not run after adding new routes

**Phase to address:**
Granular time filter phase (first analytics phase); must be backward-compatible.

---

### Pitfall 7: Area Rankings Are Geographically Inaccurate Due to Approximate Coordinates

**What goes wrong:**
Kubra outage coordinates are approximate lat/lng (rounded to 4 decimal places in the schema: `lat_rounded`, `lng_rounded`). Using these coordinates to derive neighbourhood names via reverse geocoding, or grouping outages by rounded coordinate buckets, produces results that don't match real Ottawa neighbourhoods. Two outage records 50 metres apart in real life may fall into different coordinate buckets. Rankings based on these buckets are misleading.

**Why it happens:**
The schema stores `lat_rounded` and `lng_rounded` for deduplication purposes — this is the right column for identity, but not for geographic display. Developers use whichever coordinate column is convenient for the area ranking without thinking about what "area" means.

**How to avoid:**
For area rankings, do not attempt reverse geocoding to street-level accuracy — the data does not support it. Instead, use a coarser geographic grouping (e.g., 0.05-degree lat/lng grid cells, roughly 3–5km), give those cells neutral labels ("Area NW-1"), or use the `cause` breakdown as a proxy for area segmentation. Explicitly document in the UI: "Areas are approximate. Coordinate precision is ~100m." Do not label clusters as specific Ottawa neighbourhoods.

**Warning signs:**
- Area ranking shows the same physical location as two different "areas"
- Neighbourhood labels appear on rankings despite the data not having neighbourhood fields
- Outages at a known problematic intersection are split across multiple area buckets

**Phase to address:**
Area rankings phase; the geographic precision limitation should be documented in the dashboard before rankings are implemented.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Inline SQL in route handlers instead of `queries.py` | Faster to write one-off analytics queries | Analytics queries become untestable; no single place to add indexes or optimize | Never — all SQL belongs in `queries.py` |
| `fetchall()` in export endpoints | Simpler code, works with small datasets | OOM crash on large exports; blocks all requests | Never — streaming is equally simple to write once |
| Linear color scale in heatmap | One line of code | Storm outliers dominate; all normal days look identical | Acceptable for MVP only if a note states "scale may be dominated by storm events" |
| `animation: false` deferred to "optimization later" | Looks more polished in demos | Breaks on large datasets; requires retrofit across all chart configs | Never — disable animations from the start |
| Hardcoding `GROUP BY DATE(scraped_at/86400)` without index | Quick daily aggregation | Full table scan on every chart load | Never — add index before shipping first analytics query |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Chart.js + Flask JSON API | Returning raw ISO timestamp strings for time-axis data | Return epoch milliseconds; Chart.js time scale expects ms, not seconds or ISO strings |
| Chart.js time axis | Not setting `type: 'time'` on x-axis with time-series data | Explicitly set `scales.x.type = 'time'`; without it, timestamps render as numbers |
| SQLite `AVG()` on epoch diffs | Assuming AVG ignores nulls silently in a benign way | It does ignore nulls — but silently inflates or deflates the metric; always show N alongside AVG |
| Flask `stream_with_context` | Forgetting `stream_with_context` wrapper on generator responses | Without it, request context (and therefore `get_db()`) disappears mid-stream, causing 500 errors |
| CSV quoting | Not using Python `csv.writer` — using manual f-string formatting | `cause` field values can contain commas (e.g., "ANIMAL, SQUIRREL"); `csv.writer` handles quoting correctly |
| Cause filter + URL params | Adding `cause=` filter that conflicts with reserved param names | Audit all existing param names before adding new ones; `range`, `from`, `to`, `page` are taken |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| No index on `outages.cause` for cause-breakdown queries | `GROUP BY cause` scans all rows | `CREATE INDEX idx_outages_cause ON outages(cause)` | ~5,000 rows — noticeable after 2–3 months of polling |
| Computing calendar heatmap without bounding the date range | Query spans entire table for "all time" view | Always require a date range param; default to 1 year max | Immediately on full-table GROUP BY DAY without index |
| Chart.js rendering >500 data points with animations | Browser jank on filter change | Cap API response at 500 points; disable animations | Noticeable at 90d hourly (~2,160 points); severe at 1y hourly (~8,760 points) |
| Duration histogram with no bucket boundaries | Histogram buckets computed in Python from all rows in memory | Pre-define bucket edges server-side; use SQL CASE to bin | ~10,000 outages; each histogram render fetches all durations |
| Fetching raw_json in analytics queries | raw_json is large; joining outage_snapshots to get it for analytics is wasteful | Analytics queries should never SELECT raw_json | Every query that touches outage_snapshots; raw_json is stored but should be excluded from analytics selects |

---

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| f-string SQL with cause filter value | SQLite injection via `?cause=` URL param | Always use parameterized queries: `WHERE o.cause = ?` not `WHERE o.cause = '{cause}'` |
| No output escaping in CSV cause field | Cause values written directly to CSV; formula injection if opened in Excel | Python `csv.writer` handles quoting; never build CSV strings manually |
| Unbounded export without date range validation | Exporting entire database history in one request; denial-of-service possible | Enforce max export range (e.g., 1 year); return 400 if range exceeds limit |

---

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| ETR accuracy chart with no coverage indicator | User assumes accuracy is measured over all outages; actually measured over 30% with valid ETR | Always show "Measured for N outages (X%)" below the ETR accuracy chart |
| Calendar heatmap scraper-downtime days shown as zero outages | Gap periods look like reliable days; misleading for any reliability analysis | Distinguish zero-outage days from no-data days using a different color/hatch |
| Duration histogram with open-ended last bucket | "24h+" bucket hides storm outliers; user can't see how long the worst outages were | Show longest outlier as a tooltip or annotation; don't hide tail data |
| Cause filter with raw Kubra cause codes | "OH_TREE" is not user-readable; users don't know what to filter by | Map Kubra cause codes to human labels before rendering filter options |
| Granular time presets (1hr, 6hr) mixed with date-range presets (7d, 30d) | Users confused about what the filter controls | Group presets by type: "Recent" (1hr–3d) vs "Historical" (7d–1y); separate UI sections |

---

## "Looks Done But Isn't" Checklist

- [ ] **ETR accuracy chart:** Chart renders — verify it shows coverage rate (N of M outages had usable ETR) alongside the average
- [ ] **Calendar heatmap:** Heatmap displays — verify scraper-downtime periods are marked as no-data, not zero
- [ ] **Calendar heatmap color scale:** Colors vary — verify a single storm day does not wash out all other days (use log scale)
- [ ] **Frequency chart:** Chart loads — verify bucket size is chosen server-side based on range, and data points are capped at 500
- [ ] **CSV export:** Download works — verify the export uses streaming (generator + `stream_with_context`), not `fetchall()`
- [ ] **CSV export cause field:** CSV downloads — verify cause values with commas are properly quoted (use `csv.writer`, not f-strings)
- [ ] **Cause filter:** Filter applies — verify `?cause=` uses parameterized SQL, not string interpolation
- [ ] **Granular time presets:** New presets appear — verify existing 7d/30d/90d/1y presets still work after adding 1hr/6hr/12hr/1d/3d
- [ ] **Area rankings:** Rankings display — verify coordinate precision limitation is documented; no neighbourhood names claimed
- [ ] **All analytics indexes:** Queries are fast in dev — run `EXPLAIN QUERY PLAN` on each analytics query with production-scale data

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Missing analytics indexes shipped to production | LOW | `CREATE INDEX` is non-blocking in SQLite WAL mode; add indexes in a migration, run `ANALYZE`, redeploy |
| ETR accuracy chart with incorrect denominator | LOW | Fix the SQL filter, no data migration needed; add test to prevent regression |
| CSV export OOM crash in production | MEDIUM | Hotfix the export endpoint to use streaming; restart Flask process; no data loss |
| Calendar heatmap showing downtime as zero-outage | MEDIUM | Requires adding a scraper-activity check to the heatmap query; surface area is contained to one query function |
| Cause filter SQL injection vulnerability | HIGH | Emergency patch; audit all other filter params for same pattern; no data loss if caught quickly |

---

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Aggregation queries without indexes | Analytics foundation (Phase 1 of v1.1) | `EXPLAIN QUERY PLAN` shows index usage for every analytics query |
| ETR accuracy NULL/ETR-EXP silent miscounting | ETR accuracy chart phase | Unit test: query with known mix of null/etr-exp/valid rows; verify coverage denominator matches |
| Calendar heatmap density extremes | Calendar heatmap phase | Manual test: inject a simulated downtime gap; verify it renders as no-data, not zero |
| Calendar heatmap color scale outlier domination | Calendar heatmap phase | Test with synthetic data including a 10x spike day; verify other days still show gradation |
| Chart.js large dataset browser lock | Frequency chart phase | Load test with 1y hourly data; verify no jank; check JS execution time in DevTools |
| CSV export memory spike | Data export phase | Export 1y date range; verify Flask process RAM stays flat; verify streaming response headers present |
| New routes breaking existing filter state | Granular time filter phase (first) | Run existing timeline filter tests after adding new presets; verify 7d/30d/90d/1y still work |
| Area rankings geographic inaccuracy | Area rankings phase | UI disclaimer present; no neighbourhood names in output |

---

## Sources

- [Chart.js Performance Docs](https://www.chartjs.org/docs/latest/general/performance.html) — `parsing: false`, `animation: false`, decimation plugin (HIGH confidence)
- [Chart.js GitHub Issue #3410 — Large dataset performance](https://github.com/chartjs/Chart.js/issues/3410) — confirmed slowness at large point counts (HIGH confidence)
- [Flask Streaming Patterns Docs](https://flask.palletsprojects.com/en/stable/patterns/streaming/) — `stream_with_context`, generator response pattern (HIGH confidence)
- [Streaming CSV Downloads over HTTP — Medium, Nov 2025](https://medium.com/@maidachikan/streaming-csv-downloads-over-http-buffering-the-smart-way-76c945c9f4d2) — `io.StringIO` buffer + yield pattern (MEDIUM confidence)
- [SQLite Common Indexing Mistakes — Sling Academy](https://www.slingacademy.com/article/common-mistakes-in-indexing-and-how-to-avoid-them-in-sqlite/) — composite index gaps, low-cardinality pitfalls (HIGH confidence)
- [SQLite Group By index not used — SQLite Forum](https://sqlite.org/forum/info/0f41f6119002e0e9a5c3a679e952d8a8e91cb375b9d984660331487de92f20a9) — GROUP BY may not use expected index without ANALYZE (HIGH confidence)
- [High Performance SQLite — Aggregates](https://highperformancesqlite.com/watch/aggregates) — SUM vs TOTAL, NULL handling in aggregates (MEDIUM confidence)
- [Customers Expect ETR Accuracy — Chartwellinc](https://www.chartwellinc.com/customers-expect-etr-accuracy-and-timeliness/) — ETR accuracy as key utility metric; importance of showing revision count (MEDIUM confidence)
- Schema analysis of `db/schema.sql` and `dashboard/queries.py` — direct codebase verification (HIGH confidence)

---
*Pitfalls research for: v1.1 Analytics additions to Flask/SQLite outage dashboard*
*Researched: 2026-03-11*
