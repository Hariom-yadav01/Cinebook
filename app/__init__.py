from flask import Flask, app, redirect, url_for, render_template
from flask_login import login_required, current_user
from sqlalchemy import text
from app.forms.auth_forms import LogoutForm
from app.routes.movies import movies_bp
from app.routes.admin import admin_bp
from flask_wtf.csrf import CSRFProtect

from config import Config
from app.extensions import db, migrate, bcrypt, login_manager


def create_app():

    app = Flask(__name__)
    app.config.from_object(Config)
    csrf = CSRFProtect()
    csrf.init_app(app)

    db.init_app(app)
    migrate.init_app(app, db)
    bcrypt.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access this page."

    from app import models
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    from app.routes.auth import auth
    app.register_blueprint(auth)
    app.register_blueprint(movies_bp)
    app.register_blueprint(admin_bp)
    @app.route("/")
    def home():
        return redirect(url_for("auth.login"))

    @app.route("/health/db")
    def database_health():
        try:
            db.session.execute(text("SELECT 1"))
            return {"database": "connected"}, 200
        except Exception:
            db.session.rollback()
            return {"database": "connection failed"}, 500

    @app.route("/dashboard")
    @login_required
    def dashboard():
        return render_template(
            "dashboard.html",
            logout_form=LogoutForm()
        )
        

    return app
