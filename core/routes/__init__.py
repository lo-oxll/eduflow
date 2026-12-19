"""Flask blueprints for commercial / modular route groups."""

from core.routes.commercial import commercial_bp
from core.routes.timetable import timetable_bp


def register_blueprints(app):
    app.register_blueprint(commercial_bp)
    app.register_blueprint(timetable_bp)
