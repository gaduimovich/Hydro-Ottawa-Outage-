-- Migration 002: lifecycle columns
-- Adds last_seen tracking, resolution support, parsed ETR columns, and skip flag.
-- Each statement is executed individually with duplicate-column-name errors caught
-- for idempotency (see migrate_db() in scraper/storage.py).

ALTER TABLE outages ADD COLUMN last_seen_snapshot_id INTEGER REFERENCES snapshots(id);
ALTER TABLE outages ADD COLUMN resolved_at INTEGER;
ALTER TABLE outage_snapshots ADD COLUMN etr_type TEXT;
ALTER TABLE outage_snapshots ADD COLUMN etr_timestamp INTEGER;
ALTER TABLE scraper_metrics ADD COLUMN skipped INTEGER DEFAULT 0;
