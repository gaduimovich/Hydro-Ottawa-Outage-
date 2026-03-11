"""
dashboard/routes.py — Blueprint with API routes and dashboard page.

Exports:
  dashboard_bp — Flask Blueprint registered on the app factory.
"""
from flask import Blueprint, jsonify, render_template, request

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


@dashboard_bp.route("/api/freshness")
def api_freshness():
    """Return last successful scrape timestamp."""
    db = get_db()
    return jsonify(get_freshness(db))
