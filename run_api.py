"""
run_api.py — Flask entry point for the Hydro Ottawa dashboard.

Reads DB path from OUTAGES_DB env var (default: outages.db), creates the
Flask app via the app factory, and starts the development server.

Usage:
    uv run python run_api.py
    OUTAGES_DB=/path/to/outages.db uv run python run_api.py
"""
import os

from dashboard import create_app

db_path = os.environ.get("OUTAGES_DB", "outages.db")
app = create_app(db_path)

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
