---
created: 2026-03-11T22:33:30.846Z
title: Fix scraper zoom level to fetch individual markers
area: scraper
files:
  - scraper/kubra_client.py:172
  - scraper/kubra_client.py:206
---

## Problem

The scraper runs successfully but returns zero outage markers even when outages are visible on the Hydro Ottawa site. At zoom level 8 (current default in `get_ottawa_quadkeys`), Kubra returns cluster/aggregate tiles rather than individual outage marker JSON.

The `cluster_generation_template` field is fetched from currentState (line 172) but never used. Kubra uses two different data paths: one for cluster/summary tiles (low zoom) and one for individual marker tiles (higher zoom). The `interval_generation_data` path used now may be the cluster path, which at zoom 8 returns aggregate counts instead of individual markers.

## Solution

Two possible approaches:

1. **Increase zoom level to ~11** — more tiles (~50 for Ottawa) but still efficient. At higher zoom, the current `interval_generation_data` path should return individual markers instead of clusters.

2. **Use `cluster_interval_generation_data` path** — this may be the correct data path for individual markers at zoom 8 (naming is counterintuitive in Kubra's API).

Recommend trying option 1 first as it's the simpler change. Test against live site to confirm markers are returned.
