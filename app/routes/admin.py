
import re
from datetime import date, datetime
from functools import wraps

from flask import (
    Blueprint, render_template, redirect,
    url_for, flash, request
)
from flask_login import login_required, current_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    User, Movie, Theatre, Screen,
    Seat, Show, Booking
)


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if current_user.role != "ADMIN":
            flash("You are not authorized to access the admin panel.", "danger")
            return redirect(url_for("dashboard"))
        return view_function(*args, **kwargs)
    return wrapped_view


def natural_seat_order(seat):
    match = re.fullmatch(r"([A-Z]+)(\d+)", seat.seat_number.upper())
    if match:
        return match.group(1), int(match.group(2))
    return seat.seat_number, 0


def parse_optional_date(value):
    if not value:
        return None
    return date.fromisoformat(value)


@admin_bp.route("/")
@login_required
@admin_required
def dashboard():
    stats = {
        "users": db.session.query(func.count(User.user_id)).scalar() or 0,
        "movies": Movie.query.filter(Movie.is_active.is_(True)).count(),
        "theatres": Theatre.query.count(),
        "screens": Screen.query.count(),
        "seats": Seat.query.count(),
        "shows": Show.query.count(),
        "bookings": Booking.query.count()
    }

    recent_bookings = (
        Booking.query
        .order_by(Booking.booking_date.desc())
        .limit(8)
        .all()
    )

    recent_users = (
        User.query
        .order_by(User.created_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_bookings=recent_bookings,
        recent_users=recent_users
    )


# --------------------------------------------------
# THEATRE MANAGEMENT
# --------------------------------------------------

@admin_bp.route("/theatres", methods=["GET", "POST"])
@login_required
@admin_required
def theatres():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        city = request.form.get("city", "").strip()
        location = request.form.get("location", "").strip()

        if not name or not city:
            flash("Theatre name and city are required.", "danger")
            return redirect(url_for("admin.theatres"))

        if len(name) > 150 or len(city) > 100 or len(location) > 255:
            flash("One or more fields exceed the allowed length.", "danger")
            return redirect(url_for("admin.theatres"))

        try:
            db.session.add(Theatre(
                name=name,
                city=city,
                location=location or None
            ))
            db.session.commit()
            flash("Theatre added successfully.", "success")
        except Exception:
            db.session.rollback()
            flash("Could not add theatre. Please try again.", "danger")

        return redirect(url_for("admin.theatres"))

    theatre_list = Theatre.query.order_by(Theatre.name.asc()).all()

    screen_seats = {}
    for theatre in theatre_list:
        for screen in theatre.screens:
            screen_seats[screen.screen_id] = sorted(
                screen.seats,
                key=natural_seat_order
            )

    return render_template(
        "admin/theatres.html",
        theatres=theatre_list,
        screen_seats=screen_seats
    )


@admin_bp.route("/theatres/<int:theatre_id>/screens", methods=["POST"])
@login_required
@admin_required
def add_screen(theatre_id):
    theatre = db.session.get(Theatre, theatre_id)

    if theatre is None:
        flash("Theatre not found.", "danger")
        return redirect(url_for("admin.theatres"))

    screen_name = request.form.get("screen_name", "").strip()

    if not screen_name or len(screen_name) > 100:
        flash("Enter a valid screen name.", "danger")
        return redirect(url_for("admin.theatres"))

    existing = Screen.query.filter_by(
        theatre_id=theatre_id,
        screen_name=screen_name
    ).first()

    if existing:
        flash("This screen already exists in the theatre.", "warning")
        return redirect(url_for("admin.theatres"))

    try:
        db.session.add(Screen(
            theatre_id=theatre_id,
            screen_name=screen_name
        ))
        db.session.commit()
        flash("Screen added successfully.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("A screen with this name already exists.", "danger")
    except Exception:
        db.session.rollback()
        flash("Could not add screen.", "danger")

    return redirect(url_for("admin.theatres"))


@admin_bp.route("/screens/<int:screen_id>/seats", methods=["POST"])
@login_required
@admin_required
def add_seats(screen_id):
    screen = db.session.get(Screen, screen_id)

    if screen is None:
        flash("Screen not found.", "danger")
        return redirect(url_for("admin.theatres"))

    row_label = request.form.get("row_label", "A").strip().upper()

    try:
        seat_count = int(request.form.get("seat_count", "0"))
        premium_from = int(
            request.form.get("premium_from", str(seat_count + 1))
        )
    except (ValueError, TypeError):
        flash("Enter valid seat numbers.", "danger")
        return redirect(url_for("admin.theatres"))

    if not re.fullmatch(r"[A-Z]{1,3}", row_label):
        flash("Row label must contain 1 to 3 letters.", "danger")
        return redirect(url_for("admin.theatres"))

    if seat_count < 1 or seat_count > 100:
        flash("Seat count must be between 1 and 100.", "danger")
        return redirect(url_for("admin.theatres"))

    if premium_from < 1 or premium_from > seat_count + 1:
        flash("Premium starting seat must be within the row or after its last seat.", "danger")
        return redirect(url_for("admin.theatres"))

    existing_numbers = {
        seat.seat_number
        for seat in Seat.query.filter_by(screen_id=screen_id).all()
    }

    new_seats = []
    for number in range(1, seat_count + 1):
        seat_number = f"{row_label}{number}"

        if seat_number in existing_numbers:
            continue

        seat_type = "PREMIUM" if number >= premium_from else "REGULAR"
        new_seats.append(Seat(
            screen_id=screen_id,
            seat_number=seat_number,
            seat_type=seat_type
        ))

    if not new_seats:
        flash("No new seats added. These seat numbers may already exist.", "warning")
        return redirect(url_for("admin.theatres"))

    try:
        db.session.add_all(new_seats)
        db.session.commit()
        flash(f"{len(new_seats)} seats added to {screen.screen_name}.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("Some seats already exist. No changes were saved.", "danger")
    except Exception:
        db.session.rollback()
        flash("Could not add seats.", "danger")

    return redirect(url_for("admin.theatres"))


# --------------------------------------------------
# MOVIE MANAGEMENT
# --------------------------------------------------

@admin_bp.route("/movies")
@login_required
@admin_required
def movies():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "active")

    query = Movie.query

    if status == "active":
        query = query.filter(Movie.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(Movie.is_active.is_(False))

    if search:
        query = query.filter(Movie.title.ilike(f"%{search}%"))

    movie_list = query.order_by(Movie.title.asc()).limit(200).all()

    return render_template(
        "admin/movies.html",
        movies=movie_list,
        search=search,
        status=status
    )


@admin_bp.route("/movies/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_movie():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        genre = request.form.get("genre", "").strip()
        language = request.form.get("language", "").strip()
        description = request.form.get("description", "").strip()
        poster_url = request.form.get("poster_url", "").strip()

        try:
            duration = int(request.form.get("duration_minutes", "0"))
            rating_text = request.form.get("rating", "").strip()
            rating = float(rating_text) if rating_text else None
            release_date = parse_optional_date(
                request.form.get("release_date", "").strip()
            )
        except (ValueError, TypeError):
            flash("Enter valid duration, rating, and release date.", "danger")
            return redirect(url_for("admin.add_movie"))

        if not title or len(title) > 200:
            flash("Movie title is required and must be under 200 characters.", "danger")
            return redirect(url_for("admin.add_movie"))

        if duration <= 0:
            flash("Duration must be greater than zero.", "danger")
            return redirect(url_for("admin.add_movie"))

        if rating is not None and not 0 <= rating <= 10:
            flash("Rating must be between 0 and 10.", "danger")
            return redirect(url_for("admin.add_movie"))

        if (
            len(genre) > 100 or len(language) > 50
            or len(poster_url) > 500
        ):
            flash("A movie field exceeds its allowed length.", "danger")
            return redirect(url_for("admin.add_movie"))

        try:
            movie = Movie(
                title=title,
                genre=genre or None,
                language=language or None,
                duration_minutes=duration,
                release_date=release_date,
                description=description or None,
                poster_url=poster_url or None,
                rating=rating,
                is_active=True
            )
            db.session.add(movie)
            db.session.commit()
            flash("Movie added successfully.", "success")
            return redirect(url_for("admin.movies"))

        except Exception:
            db.session.rollback()
            flash("Could not add movie. Please check the details.", "danger")

    return render_template("admin/movie_form.html", movie=None)


@admin_bp.route("/movies/<int:movie_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_movie(movie_id):
    movie = db.session.get(Movie, movie_id)

    if movie is None:
        flash("Movie not found.", "danger")
        return redirect(url_for("admin.movies"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        genre = request.form.get("genre", "").strip()
        language = request.form.get("language", "").strip()
        description = request.form.get("description", "").strip()
        poster_url = request.form.get("poster_url", "").strip()

        try:
            duration = int(request.form.get("duration_minutes", "0"))
            rating_text = request.form.get("rating", "").strip()
            rating = float(rating_text) if rating_text else None
            release_date = parse_optional_date(
                request.form.get("release_date", "").strip()
            )
        except (ValueError, TypeError):
            flash("Enter valid duration, rating, and release date.", "danger")
            return redirect(url_for("admin.edit_movie", movie_id=movie_id))

        if not title or len(title) > 200 or duration <= 0:
            flash("Enter a valid title and duration.", "danger")
            return redirect(url_for("admin.edit_movie", movie_id=movie_id))

        if rating is not None and not 0 <= rating <= 10:
            flash("Rating must be between 0 and 10.", "danger")
            return redirect(url_for("admin.edit_movie", movie_id=movie_id))

        if (
            len(genre) > 100 or len(language) > 50
            or len(poster_url) > 500
        ):
            flash("A movie field exceeds its allowed length.", "danger")
            return redirect(url_for("admin.edit_movie", movie_id=movie_id))

        try:
            movie.title = title
            movie.genre = genre or None
            movie.language = language or None
            movie.duration_minutes = duration
            movie.release_date = release_date
            movie.description = description or None
            movie.poster_url = poster_url or None
            movie.rating = rating

            db.session.commit()
            flash("Movie updated successfully.", "success")
            return redirect(url_for("admin.movies"))

        except Exception:
            db.session.rollback()
            flash("Could not update movie.", "danger")

    return render_template("admin/movie_form.html", movie=movie)


@admin_bp.route("/movies/<int:movie_id>/toggle", methods=["POST"])
@login_required
@admin_required
def toggle_movie(movie_id):
    movie = db.session.get(Movie, movie_id)

    if movie is None:
        flash("Movie not found.", "danger")
        return redirect(url_for("admin.movies"))

    movie.is_active = not movie.is_active

    try:
        db.session.commit()
        state = "activated" if movie.is_active else "deactivated"
        flash(f"Movie {state} successfully.", "success")
    except Exception:
        db.session.rollback()
        flash("Could not change movie status.", "danger")

    return redirect(url_for("admin.movies"))


# --------------------------------------------------
# SHOW SCHEDULING
# --------------------------------------------------

@admin_bp.route("/shows", methods=["GET", "POST"])
@login_required
@admin_required
def shows():
    if request.method == "POST":
        try:
            movie_id = int(request.form.get("movie_id", "0"))
            screen_id = int(request.form.get("screen_id", "0"))
            price = float(request.form.get("price", "0"))
            show_time = datetime.fromisoformat(
                request.form.get("show_time", "").strip()
            )
        except (ValueError, TypeError):
            flash("Enter valid movie, screen, date/time, and price.", "danger")
            return redirect(url_for("admin.shows"))

        movie = db.session.get(Movie, movie_id)
        screen = db.session.get(Screen, screen_id)

        if movie is None or not movie.is_active:
            flash("Select a valid active movie.", "danger")
            return redirect(url_for("admin.shows"))

        if screen is None:
            flash("Select a valid screen.", "danger")
            return redirect(url_for("admin.shows"))

        if show_time <= datetime.now():
            flash("Show date and time must be in the future.", "danger")
            return redirect(url_for("admin.shows"))

        if price <= 0:
            flash("Ticket price must be greater than zero.", "danger")
            return redirect(url_for("admin.shows"))

        seat_count = Seat.query.filter_by(screen_id=screen_id).count()
        if seat_count == 0:
            flash("Add seats to this screen before scheduling a show.", "warning")
            return redirect(url_for("admin.shows"))

        duplicate = Show.query.filter_by(
            screen_id=screen_id,
            show_time=show_time
        ).first()

        if duplicate:
            flash("This screen already has a show at that date and time.", "warning")
            return redirect(url_for("admin.shows"))

        try:
            db.session.add(Show(
                movie_id=movie_id,
                screen_id=screen_id,
                show_time=show_time,
                price=price
            ))
            db.session.commit()
            flash("Show scheduled successfully.", "success")

        except IntegrityError:
            db.session.rollback()
            flash("A show already exists for this screen and time.", "danger")
        except Exception:
            db.session.rollback()
            flash("Could not schedule the show.", "danger")

        return redirect(url_for("admin.shows"))

    active_movies = (
        Movie.query
        .filter(Movie.is_active.is_(True))
        .order_by(Movie.title.asc())
        .all()
    )

    screens = (
        Screen.query
        .join(Theatre)
        .order_by(Theatre.name.asc(), Screen.screen_name.asc())
        .all()
    )

    show_list = (
        Show.query
        .join(Movie)
        .join(Screen)
        .join(Theatre)
        .order_by(Show.show_time.desc())
        .limit(200)
        .all()
    )

    return render_template(
        "admin/shows.html",
        movies=active_movies,
        screens=screens,
        shows=show_list
    )
