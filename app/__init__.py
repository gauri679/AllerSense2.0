from pathlib import Path

from flask import Flask

from config import Config
from app.extensions import mysql, oauth
from app.routes.admin import admin_bp
from app.routes.api import api_bp
from app.routes.auth import auth_bp
from app.routes.chatbot import chatbot_bp
from app.routes.dashboard import dashboard_bp
from app.routes.guide import guide_bp
from app.routes.profile import profile_bp
from app.services.api_data_service import ensure_environment_history_table
from app.services.profile_service import ensure_user_profiles_table
from app.services.scheduler_service import start_environment_scheduler
from app.services.sensor_service import ensure_sensor_readings_table

def create_app():
    app = Flask(__name__)

    from app.routes.api import api_bp
    app.register_blueprint(api_bp, url_prefix="/api")

    return app

def create_app():
    base_dir = Path(__file__).resolve().parent.parent
    template_dir = base_dir / "templates"
    static_dir = base_dir / "static"

    app = Flask(
        __name__,
        template_folder=str(template_dir),
        static_folder=str(static_dir),
    )
    app.config.from_object(Config)
    mysql.init_app(app)
    oauth.init_app(app)

    if app.config.get("GOOGLE_CLIENT_ID") and app.config.get("GOOGLE_CLIENT_SECRET"):
        oauth.register(
            name="google",
            server_metadata_url=app.config["GOOGLE_DISCOVERY_URL"],
            client_id=app.config["GOOGLE_CLIENT_ID"],
            client_secret=app.config["GOOGLE_CLIENT_SECRET"],
            client_kwargs={"scope": "openid email profile"},
        )

    with app.app_context():
        ensure_sensor_readings_table()
        ensure_user_profiles_table()
        ensure_environment_history_table()

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(guide_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    start_environment_scheduler(app)

    return app
