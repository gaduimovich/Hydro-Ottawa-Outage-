---
phase: quick
plan: 1
type: execute
wave: 1
depends_on: []
files_modified:
  - dashboard/templates/dashboard/index.html
autonomous: true
requirements: [QUICK-1]

must_haves:
  truths:
    - "Outage Calendar section replaced with Leaflet geographic heatmap"
    - "Heatmap centers on Ottawa and shows outage density from area_rankings data"
    - "Heatmap refreshes when cause filter or date range changes"
    - "Cal-Heatmap library (JS + CSS) removed from page"
  artifacts:
    - path: "dashboard/templates/dashboard/index.html"
      provides: "Leaflet heatmap replacing calendar heatmap"
      contains: "leaflet-heat"
  key_links:
    - from: "loadHeatmap()"
      to: "/api/analytics/area-rankings"
      via: "fetch call parsing rankings[].area into [lat, lng, count]"
      pattern: "area-rankings"
---

<objective>
Replace the Cal-Heatmap calendar visualization with a Leaflet.js geographic heatmap showing outage density across Ottawa.

Purpose: A geographic heatmap is far more useful than a calendar heatmap for understanding WHERE outages cluster. The existing area_rankings API already returns lat/lng grid coordinates with counts.

Output: Updated index.html with Leaflet heat layer instead of Cal-Heatmap.
</objective>

<execution_context>
@/Users/gduimovi/.claude/get-shit-done/workflows/execute-plan.md
@/Users/gduimovi/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@dashboard/templates/dashboard/index.html
@dashboard/analytics_queries.py (area_rankings returns {"rankings": [{"area": "45.39,-75.70", "count": 5}, ...]})
@dashboard/routes.py (existing /api/analytics/area-rankings endpoint)
</context>

<tasks>

<task type="auto">
  <name>Task 1: Replace Cal-Heatmap with Leaflet geographic heatmap</name>
  <files>dashboard/templates/dashboard/index.html</files>
  <action>
  In dashboard/templates/dashboard/index.html, make these changes:

  1. **Remove Cal-Heatmap dependencies:**
     - Remove the Cal-Heatmap CSS link (line 18: `cal-heatmap.css`)
     - Remove the D3 script tag (line 243: `d3.min.js`) — only needed by Cal-Heatmap
     - Remove the Cal-Heatmap script tag (line 246: `cal-heatmap.min.js`)

  2. **Add leaflet-heat plugin** after the existing Leaflet JS script tag (line 237):
     ```html
     <script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>
     ```

  3. **Replace the calendar heatmap HTML container** (lines 229-233). Replace:
     ```html
     <div class="bg-white dark:bg-slate-800 rounded-lg shadow p-4 mt-6">
       <h3 class="text-sm font-medium text-slate-600 dark:text-slate-400 mb-2">Outage Calendar</h3>
       <div id="cal-heatmap" class="overflow-x-auto"></div>
       <p class="text-xs text-slate-400 dark:text-slate-500 mt-2">Blank cells = no scraper data</p>
     </div>
     ```
     With:
     ```html
     <div class="bg-white dark:bg-slate-800 rounded-lg shadow p-4 mt-6">
       <h3 class="text-sm font-medium text-slate-600 dark:text-slate-400 mb-2">Outage Heatmap</h3>
       <div id="geo-heatmap" style="height: 400px; width: 100%; border-radius: 0.5rem; z-index: 0;"></div>
       <p class="text-xs text-slate-400 dark:text-slate-500 mt-2">Density based on outage location clusters</p>
     </div>
     ```

  4. **Replace the JS state and loadHeatmap() function.** Remove `let calHeatmap = null;` and replace with `let geoHeatmap = null; let heatLayer = null;`. Then replace the entire `loadHeatmap()` function with:

     ```javascript
     async function loadHeatmap() {
       const params = getUrlParams();
       const causeVal = document.getElementById('cause-select').value;

       const fetchParams = new URLSearchParams();
       if (params.has('range')) fetchParams.set('range', params.get('range'));
       if (params.has('from'))  fetchParams.set('from', params.get('from'));
       if (params.has('to'))    fetchParams.set('to', params.get('to'));
       if (causeVal) fetchParams.set('cause', encodeURIComponent(causeVal));

       const qs = fetchParams.toString() ? '?' + fetchParams.toString() : '';

       let areaData;
       try {
         const resp = await fetch('/api/analytics/area-rankings' + qs);
         if (!resp.ok) throw new Error('HTTP ' + resp.status);
         areaData = await resp.json();
       } catch {
         return;
       }

       // Parse area string "lat,lng" into [lat, lng, count] for leaflet-heat
       const heatPoints = (areaData.rankings || []).map(r => {
         const parts = r.area.split(',');
         return [parseFloat(parts[0]), parseFloat(parts[1]), r.count];
       }).filter(p => !isNaN(p[0]) && !isNaN(p[1]));

       // Initialize map once
       if (!geoHeatmap) {
         geoHeatmap = L.map('geo-heatmap', { zoomControl: true, scrollWheelZoom: true });
         L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
           attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
           maxZoom: 18,
         }).addTo(geoHeatmap);
         // Center on Ottawa
         geoHeatmap.setView([45.4215, -75.6972], 11);
       }

       // Remove old heat layer if exists
       if (heatLayer) {
         geoHeatmap.removeLayer(heatLayer);
         heatLayer = null;
       }

       // Add heat layer if we have data
       if (heatPoints.length > 0) {
         heatLayer = L.heatLayer(heatPoints, {
           radius: 25,
           blur: 15,
           maxZoom: 15,
           max: Math.max(...heatPoints.map(p => p[2])),
           gradient: {0.2: '#ffffb2', 0.4: '#fecc5c', 0.6: '#fd8d3c', 0.8: '#f03b20', 1.0: '#bd0026'}
         }).addTo(geoHeatmap);
       }

       // Invalidate size in case container was hidden
       setTimeout(() => geoHeatmap.invalidateSize(), 100);
     }
     ```

  5. **Verify refreshAnalytics() still calls loadHeatmap()** — it already does (line 921), no change needed.

  6. **Do NOT change any other charts, routes, or Python files.** This is purely a frontend swap.
  </action>
  <verify>
    <automated>cd /Users/gduimovi/dev/hydroOttawa && python -c "
# Verify Cal-Heatmap removed and leaflet-heat added
content = open('dashboard/templates/dashboard/index.html').read()
assert 'cal-heatmap' not in content.lower().replace('geo-heatmap',''), 'Cal-Heatmap references still present'
assert 'leaflet-heat' in content or 'leaflet.heat' in content, 'leaflet-heat not added'
assert 'geo-heatmap' in content, 'geo-heatmap container not found'
assert 'd3.min.js' not in content, 'D3 script still present'
assert 'area-rankings' in content, 'Not fetching from area-rankings endpoint'
print('All checks passed')
"</automated>
  </verify>
  <done>Calendar heatmap fully replaced with Leaflet geographic heatmap centered on Ottawa. Cal-Heatmap and D3 CDN scripts removed. Heatmap loads from existing area-rankings API and refreshes on cause/date changes.</done>
</task>

</tasks>

<verification>
1. Run the Flask app and visit /dashboard
2. Scroll to Analytics section — "Outage Heatmap" shows a Leaflet map centered on Ottawa
3. Heat blobs visible where outages cluster
4. Change date range preset — heatmap updates
5. Change cause filter — heatmap updates
6. No console errors related to Cal-Heatmap or D3
</verification>

<success_criteria>
- Cal-Heatmap calendar visualization completely removed (no JS, CSS, or HTML references)
- D3.js CDN removed (was only needed by Cal-Heatmap)
- Leaflet geographic heatmap renders in the same card location
- Map centers on Ottawa (45.4215, -75.6972) at zoom 11
- Heat layer uses area_rankings API data (lat/lng parsed from area string)
- Heatmap refreshes on cause filter change and date range change
</success_criteria>

<output>
After completion, create `.planning/quick/1-replace-calendar-heatmap-with-leaflet-ge/1-SUMMARY.md`
</output>
