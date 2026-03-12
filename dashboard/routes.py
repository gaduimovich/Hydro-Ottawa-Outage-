"""
dashboard/routes.py — Blueprint with API routes and dashboard page.

Exports:
  dashboard_bp — Flask Blueprint registered on the app factory.
"""
import csv
import io
import json

from flask import Blueprint, Response, jsonify, render_template, request, stream_with_context

from .analytics_queries import (
    area_rankings,
    cause_breakdown,
    cause_filter_options,
    daily_outage_counts,
    duration_histogram,
    etr_accuracy,
    heatmap_data,
    outage_frequency,
)
from .queries import (
    epoch_range_from_params,
    get_db,
    get_freshness,
    get_outage_detail,
    get_timeline_page,
)

dashboard_bp = Blueprint(
    "dashboard",
    __name__,
    template_folder="templates",
)


@dashboard_bp.route("/dashboard")
def dashboard_page():
    """Render the dashboard HTML page."""
    return render_template("dashboard/index.html")


@dashboard_bp.route("/api/timeline")
def api_timeline():
    """Return paginated outage timeline as JSON.

    Query params:
      range     — preset (7d / 30d / 90d / 1y), default 7d
      from / to — custom ISO date range (YYYY-MM-DD), alternative to range
      page      — page number (default 1)
      page_size — items per page (default 25)
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    page = request.args.get("page", 1, type=int)
    page_size = request.args.get("page_size", 25, type=int)

    db = get_db()
    result = get_timeline_page(db, from_epoch, to_epoch, page=page, page_size=page_size)
    return jsonify(result)


@dashboard_bp.route("/api/outage/<fingerprint>")
def api_outage_detail(fingerprint: str):
    """Return JSON for a single outage, or 404 if not found."""
    db = get_db()
    detail = get_outage_detail(db, fingerprint)
    if detail is None:
        return jsonify({"error": "Outage not found"}), 404
    return jsonify(detail)


@dashboard_bp.route("/api/analytics/frequency")
def api_analytics_frequency():
    """Return outage counts bucketed by day.

    Query params:
      range / from / to — epoch range (same as /api/timeline)
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(outage_frequency(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/cause-breakdown")
def api_analytics_cause_breakdown():
    """Return outage counts grouped by cause code.

    Query params:
      range / from / to — epoch range
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(cause_breakdown(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/area-rankings")
def api_analytics_area_rankings():
    """Return outage counts grouped by geographic grid area.

    Query params:
      range / from / to — epoch range
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(area_rankings(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/heatmap")
def api_analytics_heatmap():
    """Return raw coordinate points for the geographic heatmap.

    Query params:
      range / from / to — epoch range
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(heatmap_data(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/duration-histogram")
def api_analytics_duration_histogram():
    """Return resolved outage counts bucketed by duration.

    Query params:
      range / from / to — epoch range
      cause             — optional cause code filter
    Ongoing outages (resolved_at IS NULL) are excluded.
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(duration_histogram(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/daily-counts")
def api_analytics_daily_counts():
    """Return per-day outage counts for days with scraper activity.

    Days absent from the result had no scraper activity (downtime gaps).
    Days present with count=0 had scraper activity but zero new outages.

    Query params:
      range / from / to — epoch range
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(daily_outage_counts(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/etr-accuracy")
def api_analytics_etr_accuracy():
    """Return ETR accuracy scatter data: coverage rate and scatter points.

    Query params:
      range / from / to — epoch range
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(etr_accuracy(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/cause-options")
def api_analytics_cause_options():
    """Return all distinct cause codes for the filter dropdown."""
    return jsonify(cause_filter_options(get_db()))


@dashboard_bp.route("/api/freshness")
def api_freshness():
    """Return last successful scrape timestamp."""
    db = get_db()
    return jsonify(get_freshness(db))


# ---------------------------------------------------------------------------
# Export SQL
# ---------------------------------------------------------------------------

_EXPORT_SQL = """
    SELECT
        o.fingerprint,
        o.start_time,
        o.cause,
        o.is_planned,
        o.lat,
        o.lng,
        o.resolved_at,
        s_first.scraped_at AS first_seen_at,
        os_latest.cust_affected,
        os_latest.crew_status,
        os_latest.etr,
        os_latest.etr_type
    FROM outages o
    JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
    JOIN outage_snapshots os_latest
         ON  os_latest.fingerprint = o.fingerprint
         AND os_latest.snapshot_id = (
               SELECT MAX(snapshot_id)
               FROM outage_snapshots
               WHERE fingerprint = o.fingerprint
         )
    WHERE s_first.scraped_at BETWEEN ? AND ?
    {cause_clause}
    ORDER BY s_first.scraped_at DESC
"""

_EXPORT_COLUMNS = [
    "fingerprint",
    "start_time",
    "cause",
    "is_planned",
    "lat",
    "lng",
    "resolved_at",
    "first_seen_at",
    "cust_affected",
    "crew_status",
    "etr",
    "etr_type",
]


# ---------------------------------------------------------------------------
# Export endpoints
# ---------------------------------------------------------------------------

@dashboard_bp.route("/api/export/csv")
def api_export_csv():
    """Stream outage data as a downloadable CSV file.

    Query params:
      range / from / to — epoch range (same as /api/timeline)
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    cause_clause = "AND o.cause = ?" if cause else ""
    sql = _EXPORT_SQL.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause) if cause else (from_epoch, to_epoch)

    def generate():
        db = get_db()
        # Yield header row
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(_EXPORT_COLUMNS)
        yield buf.getvalue()

        # Yield data rows — iterate cursor directly, never fetchall()
        cursor = db.execute(sql, params)
        for row in cursor:
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(list(row))
            yield buf.getvalue()

    return Response(
        stream_with_context(generate()),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=outages.csv"},
    )


@dashboard_bp.route("/api/export/json")
def api_export_json():
    """Stream outage data as a downloadable JSON file.

    Query params:
      range / from / to — epoch range (same as /api/timeline)
      cause             — optional cause code filter
    """
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cause = request.args.get("cause") or None
    cause_clause = "AND o.cause = ?" if cause else ""
    sql = _EXPORT_SQL.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause) if cause else (from_epoch, to_epoch)

    def generate():
        db = get_db()
        yield "[\n"
        cursor = db.execute(sql, params)
        first = True
        for row in cursor:
            obj = dict(zip(_EXPORT_COLUMNS, list(row)))
            prefix = "" if first else ","
            yield prefix + json.dumps(obj)
            first = False
        yield "\n]"

    return Response(
        stream_with_context(generate()),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=outages.json"},
    )
