import os

from flask import Flask

from app.config import Config
from app.utils import db_utils


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db_path = os.path.abspath(os.path.join(app.root_path, "..", app.config["DATABASE_PATH"]))
    app.config["DATABASE_PATH"] = db_path
    db_utils.init_db(db_path)
    db_utils.seed_sources(db_path)
    db_utils.seed_ai_models(db_path)

    from app.routes import main_routes, ai_routes

    app.register_blueprint(main_routes.bp)
    app.register_blueprint(ai_routes.bp, url_prefix="/api/ai")

    return app
