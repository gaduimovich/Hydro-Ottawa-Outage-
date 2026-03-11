"""
dashboard/__init__.py — Flask app factory.

Usage:
    from dashboard import create_app
    app = create_app("/path/to/outages.db")
"""
from flask import Flask

from .queries import close_db
from .routes import dashboard_bp


def create_app(db_path: str) -> Flask:
    """Create and configure the Flask application.

    Args:
        db_path: Absolute path to the SQLite database file.

    Returns:
        Configured Flask application instance.
    """
    app = Flask(__name__, instance_relative_config=False)
    app.config["DATABASE"] = db_path

    # Register teardown to close DB connection after each request
    app.teardown_appcontext(close_db)

    # Register the dashboard blueprint
    app.register_blueprint(dashboard_bp)

    return app
