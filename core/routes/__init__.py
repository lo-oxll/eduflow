"""Flask blueprints for commercial / modular route groups."""

from core.routes.commercial import commercial_bp


def register_blueprints(app):
    app.register_blueprint(commercial_bp)
