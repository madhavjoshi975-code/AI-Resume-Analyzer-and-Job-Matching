"""
AI-Based Resume Analyzer and Job Matching System
Main Flask Application Entry Point.
"""

import os
from flask import Flask, render_template

from config import Config
from models.db import init_database
from routes.admin_routes import admin_bp
from routes.auth_routes import auth_bp
from routes.main_routes import main_bp


def create_app(initialize_db: bool = True) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

    if initialize_db:
        try:
            init_database()
        except Exception as exc:
            print(f"[WARNING] Database initialization skipped or failed: {exc}")

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(413)
    def file_too_large(_err):
        return render_template(
            "error.html",
            code=413,
            message="Uploaded PDF exceeds the 5 MB size limit.",
        ), 413

    return app


if __name__ == "__main__":
    application = create_app(initialize_db=True)
    application.run(host="127.0.0.1", port=5000, debug=Config.DEBUG)
