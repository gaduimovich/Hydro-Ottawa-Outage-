-- Hydro Ottawa Outage Tracker - SQLite Schema
-- WAL mode and other PRAGMAs are set in Python (init_db), not here.

-- Stable Kubra identity values (SCRP-05)
-- Keys: instance_id, view_id, deployment_id, last_generation_path, report_uuid_*
CREATE TABLE IF NOT EXISTS scraper_state (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    fetched_at  INTEGER NOT NULL   -- epoch seconds
);

-- One row per poll cycle
CREATE TABLE IF NOT EXISTS snapshots (
    id               INTEGER PRIMARY KEY,
    scraped_at       INTEGER NOT NULL,    -- epoch seconds
    generation_path  TEXT,               -- interval_generation_data path
    kubra_updated_at INTEGER,            -- Kubra updatedAt epoch millis
    markers_fetched  INTEGER DEFAULT 0
);

-- One row per unique outage (identity by fingerprint)
CREATE TABLE IF NOT EXISTS outages (
    fingerprint            TEXT PRIMARY KEY,   -- SHA256 of (start_time, cause, lat_r, lng_r)
    first_seen_snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
    start_time             TEXT NOT NULL,      -- verbatim from Kubra
    cause                  TEXT,               -- verbatim from Kubra
    is_planned             INTEGER NOT NULL DEFAULT 0,  -- 1 if cause LIKE 'SO_%'
    lat                    REAL,
    lng                    REAL,
    lat_rounded            REAL,               -- ROUND(lat, 4)
    lng_rounded            REAL               -- ROUND(lng, 4)
);

-- Junction: outage appearance per snapshot (append-only)
CREATE TABLE IF NOT EXISTS outage_snapshots (
    snapshot_id   INTEGER NOT NULL REFERENCES snapshots(id),
    fingerprint   TEXT NOT NULL REFERENCES outages(fingerprint),
    cust_affected INTEGER,
    crew_status   TEXT,               -- verbatim from Kubra
    etr           TEXT,               -- verbatim: ISO timestamp, "ETR-EXP", NULL, or unknown string
    raw_json      TEXT NOT NULL,      -- full marker JSON blob
    PRIMARY KEY (snapshot_id, fingerprint)
);

-- Operational metrics (feeds Phase 3 freshness indicator)
CREATE TABLE IF NOT EXISTS scraper_metrics (
    id              INTEGER PRIMARY KEY,
    recorded_at     INTEGER NOT NULL,
    poll_count      INTEGER DEFAULT 0,
    error_count     INTEGER DEFAULT 0,
    markers_fetched INTEGER DEFAULT 0,
    duration_ms     INTEGER
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_outage_snapshots_fingerprint ON outage_snapshots(fingerprint);
CREATE INDEX IF NOT EXISTS idx_snapshots_scraped_at ON snapshots(scraped_at);
CREATE INDEX IF NOT EXISTS idx_outages_start_time ON outages(start_time);
