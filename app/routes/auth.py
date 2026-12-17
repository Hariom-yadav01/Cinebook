
from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import func

from app.extensions import db, bcrypt
from app.models import User
from app.forms.auth_forms import RegistrationForm, LoginForm, LogoutForm

auth = Blueprint("auth", __name__, url_prefix="/auth")


@auth.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        if current_user.role == "ADMIN":
            return redirect(url_for("admin.dashboard"))
    
        return redirect(url_for("dashboard"))

    form = RegistrationForm()

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        existing_user = User.query.filter(
            func.lower(User.email) == email
        ).first()

        if existing_user:
            flash("This email is already registered.", "danger")
            return render_template("register.html", form=form)

        hashed_password = bcrypt.generate_password_hash(
            form.password.data
        ).decode("utf-8")

        user = User(
            name=form.name.data.strip(),
            email=email,
            phone=form.phone.data.strip() if form.phone.data else None,
            password_hash=hashed_password,
            role="CUSTOMER"
        )

        try:
            db.session.add(user)
            db.session.commit()
            flash("Account created successfully. Please log in.", "success")
            return redirect(url_for("auth.login"))

        except Exception:
            db.session.rollback()
            flash("Could not create your account. Please try again.", "danger")

    return render_template("register.html", form=form)


@auth.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        if current_user.role == "ADMIN":
            return redirect(url_for("admin.dashboard"))

        return redirect(url_for("dashboard"))

    form = LoginForm()

    if form.validate_on_submit():

        email = form.email.data.strip().lower()

        user = User.query.filter(
            func.lower(User.email) == email
        ).first()

        if user and bcrypt.check_password_hash(
            user.password_hash,
            form.password.data
        ):
            login_user(user, remember=form.remember.data)
            flash("Welcome back!", "success")

            if user.role == "ADMIN":
                return redirect(url_for("admin.dashboard"))

            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")

    return render_template("login.html", form=form)


@auth.route("/logout", methods=["POST"])
@login_required
def logout():

    form = LogoutForm()

    if form.validate_on_submit():
        logout_user()
        flash("You have been logged out.", "success")

    return redirect(url_for("auth.login"))
