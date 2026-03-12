-- Migration 003: Analytics indexes for Phase 5 aggregation queries.
-- Safe to run on existing databases (CREATE INDEX IF NOT EXISTS).

CREATE INDEX IF NOT EXISTS idx_outages_cause ON outages(cause);
CREATE INDEX IF NOT EXISTS idx_outages_resolved_at ON outages(resolved_at);
CREATE INDEX IF NOT EXISTS idx_outage_snapshots_etr_timestamp ON outage_snapshots(etr_timestamp);
