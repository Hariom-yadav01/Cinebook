from decimal import Decimal, InvalidOperation
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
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
# MANUAL SHOW MANAGEMENT
# --------------------------------------------------

@admin_bp.route("/shows", methods=["GET", "POST"])
@login_required
@admin_required
def shows():

    if request.method == "POST":

        movie_id = request.form.get("movie_id", "").strip()
        screen_id = request.form.get("screen_id", "").strip()
        show_time_text = request.form.get("show_time", "").strip()
        price_text = request.form.get("price", "").strip()

        # Validate selected movie and screen IDs.
        try:
            movie_id = int(movie_id)
            screen_id = int(screen_id)
        except (ValueError, TypeError):
            flash("Please select a valid movie and screen.", "danger")
            return redirect(url_for("admin.shows"))

        movie = Movie.query.filter_by(
            movie_id=movie_id,
            is_active=True
        ).first()

        screen = db.session.get(Screen, screen_id)

        if movie is None:
            flash("Selected movie is unavailable or inactive.", "danger")
            return redirect(url_for("admin.shows"))

        if screen is None:
            flash("Selected screen does not exist.", "danger")
            return redirect(url_for("admin.shows"))

        # A screen must contain seats before it can host a show.
        if not Seat.query.filter_by(screen_id=screen_id).first():
            flash("This screen has no seats. Add seats before scheduling a show.", "danger")
            return redirect(url_for("admin.shows"))

        # Parse show date and time.
        try:
            show_time = datetime.strptime(
                show_time_text,
                "%Y-%m-%dT%H:%M"
            )
        except (ValueError, TypeError):
            flash("Please enter a valid show date and time.", "danger")
            return redirect(url_for("admin.shows"))

        now = datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).replace(tzinfo=None)

        if show_time <= now:
            flash("A show cannot be scheduled in the past.", "danger")
            return redirect(url_for("admin.shows"))

        # Do not schedule a movie before its release date.
        if movie.release_date and show_time.date() < movie.release_date:
            flash("The show cannot be scheduled before the movie release date.", "danger")
            return redirect(url_for("admin.shows"))

        if not movie.duration_minutes or movie.duration_minutes <= 0:
            flash("The selected movie has an invalid duration.", "danger")
            return redirect(url_for("admin.shows"))

        # Validate ticket price.
        try:
            price = Decimal(price_text)

            if not price.is_finite() or price <= 0:
                raise InvalidOperation

        except (InvalidOperation, ValueError, TypeError):
            flash("Enter a valid ticket price greater than zero.", "danger")
            return redirect(url_for("admin.shows"))

        if price > Decimal("100000"):
            flash("Ticket price is too high.", "danger")
            return redirect(url_for("admin.shows"))

        # Check for overlapping shows on the same screen.
        new_start = show_time
        new_end = new_start + timedelta(
            minutes=movie.duration_minutes
        )
        required_gap = timedelta(minutes=30)

        existing_shows = Show.query.filter_by(
            screen_id=screen_id
        ).all()

        for existing in existing_shows:

            existing_duration = existing.movie.duration_minutes or 0

            existing_start = existing.show_time
            existing_end = existing_start + timedelta(
                minutes=existing_duration
            )

            overlaps = (
                new_start < existing_end + required_gap
                and new_end + required_gap > existing_start
            )

            if overlaps:
                flash(
                    "This screen is already occupied around that time. "
                    "Keep at least 30 minutes between shows.",
                    "danger"
                )
                return redirect(url_for("admin.shows"))

        # Save the new show.
        try:
            new_show = Show(
                movie_id=movie.movie_id,
                screen_id=screen.screen_id,
                show_time=show_time,
                price=price
            )

            db.session.add(new_show)
            db.session.commit()

            flash("Show scheduled successfully.", "success")

        except IntegrityError:
            db.session.rollback()
            flash(
                "A scheduling conflict occurred. Please try another time.",
                "danger"
            )

        except Exception:
            db.session.rollback()
            flash("Could not schedule the show. Please try again.", "danger")

        return redirect(url_for("admin.shows"))

    # Only active movies should be available for scheduling.
    movies = (
        Movie.query
        .filter(Movie.is_active.is_(True))
        .order_by(Movie.title.asc())
        .all()
    )

    # Show only screens that have seats.
    all_screens = Screen.query.order_by(Screen.screen_id.asc()).all()

    screens = [
        screen for screen in all_screens
        if Seat.query.filter_by(screen_id=screen.screen_id).first()
    ]

    # Display existing shows, newest first.
    show_list = (
        Show.query
        .order_by(Show.show_time.desc())
        .all()
    )

    return render_template(
        "admin/shows.html",
        movies=movies,
        screens=screens,
        shows=show_list
    )


# --------------------------------------------------
# AUTOMATIC SHOW SCHEDULING
# --------------------------------------------------


def build_auto_schedule():
    """
    Propose one future show for each eligible active movie.
    Preserves existing shows and avoids overlapping screen timings.
    """

    now = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).replace(tzinfo=None)

    first_day = now.date()
    last_day = first_day + timedelta(days=13)

    day_start = datetime.combine(
        first_day, datetime.min.time()
    )
    day_end = datetime.combine(
        last_day + timedelta(days=1),
        datetime.min.time()
    )

    # Only active movies with posters and valid durations.
    movies = (
        Movie.query
        .filter(
            Movie.is_active.is_(True),
            Movie.poster_url.isnot(None),
            func.trim(Movie.poster_url) != "",
            Movie.duration_minutes > 0
        )
        .order_by(Movie.title.asc())
        .all()
    )

    # Only screens containing seats can host bookable shows.
    screens = (
        Screen.query
        .join(Theatre)
        .order_by(
            Theatre.name.asc(),
            Screen.screen_name.asc()
        )
        .all()
    )

    screens = [
        screen for screen in screens
        if Seat.query.filter_by(
            screen_id=screen.screen_id
        ).first()
    ]

    proposed = []
    skipped = []

    if not screens:
        for movie in movies:
            skipped.append({
                "movie": movie.title,
                "reason": "No screen with seats is available."
            })
        return proposed, skipped

    # Include yesterday's shows because a late show may
    # continue into the first day of this schedule.
    existing_shows = (
        Show.query
        .filter(
            Show.show_time >= day_start - timedelta(days=1),
            Show.show_time < day_end
        )
        .order_by(Show.show_time.asc())
        .all()
    )

    scheduled_movie_ids = set()
    occupied = {}

    for show in existing_shows:
        duration = show.movie.duration_minutes or 0

        if duration <= 0:
            continue

        start = show.show_time
        end = start + timedelta(minutes=duration)

        if end > now:
            scheduled_movie_ids.add(show.movie_id)

        # Record the show on every calendar day it occupies.
        occupied_day = start.date()

        while occupied_day <= end.date():
            key = (show.screen_id, occupied_day)
            occupied.setdefault(key, []).append((start, end))
            occupied_day += timedelta(days=1)

    for key in occupied:
        occupied[key].sort(key=lambda item: item[0])

    gap = timedelta(minutes=30)
    opening_time = datetime.strptime(
        "10:00", "%H:%M"
    ).time()
    closing_time = datetime.strptime(
        "23:00", "%H:%M"
    ).time()

    for movie in movies:

        if movie.movie_id in scheduled_movie_ids:
            skipped.append({
                "movie": movie.title,
                "reason": "Already has a future show."
            })
            continue

        if not movie.duration_minutes or movie.duration_minutes <= 0:
            skipped.append({
                "movie": movie.title,
                "reason": "Invalid movie duration."
            })
            continue

        # Never schedule before the movie's release date.
        start_day = first_day

        if movie.release_date and movie.release_date > start_day:
            start_day = movie.release_date

        best_slot = None

        for day_offset in range(14):
            current_day = first_day + timedelta(days=day_offset)

            if current_day < start_day:
                continue

            closing = datetime.combine(
                current_day, closing_time
            )

            for screen in screens:

                candidate = datetime.combine(
                    current_day, opening_time
                )

                # Round the current time up to the next 15 minutes.
                if current_day == now.date() and candidate <= now:
                    candidate = now.replace(
                        second=0,
                        microsecond=0
                    )

                    remainder = candidate.minute % 15

                    if remainder:
                        candidate += timedelta(
                            minutes=15 - remainder
                        )

                key = (screen.screen_id, current_day)
                intervals = occupied.get(key, [])

                for existing_start, existing_end in intervals:
                    candidate_end = candidate + timedelta(
                        minutes=movie.duration_minutes
                    )

                    if candidate_end + gap <= existing_start:
                        break

                    if candidate < existing_end + gap:
                        candidate = existing_end + gap

                candidate_end = candidate + timedelta(
                    minutes=movie.duration_minutes
                )

                if candidate_end <= closing:
                    slot = (candidate, screen)

                    if (
                        best_slot is None
                        or slot[0] < best_slot[0]
                    ):
                        best_slot = slot

            if best_slot is not None:
                break

        if best_slot is None:
            skipped.append({
                "movie": movie.title,
                "reason": "No available slot within the next 14 days."
            })
            continue

        show_start, selected_screen = best_slot
        show_end = show_start + timedelta(
            minutes=movie.duration_minutes
        )

        proposed.append({
            "movie": movie,
            "screen": selected_screen,
            "show_time": show_start,
            "show_end": show_end
        })

        key = (selected_screen.screen_id, show_start.date())
        occupied.setdefault(key, []).append(
            (show_start, show_end)
        )
        occupied[key].sort(key=lambda item: item[0])

    return proposed, skipped
    """
    Generate one proposed show per active movie over the next 14 days.
    Existing shows are treated as occupied screen time.
    Times are stored as naive IST datetimes to match the current app's
    datetime-local show scheduling convention.
    """

    now = datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)

    first_day = now.date()
    last_day = first_day + timedelta(days=13)

    day_start = datetime.combine(first_day, datetime.min.time())
    day_end = datetime.combine(
        last_day + timedelta(days=1),
        datetime.min.time()
    )

    movies = (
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

    # Only screens with seats can host bookable shows.
    screens = [
        screen for screen in screens
        if Seat.query.filter_by(screen_id=screen.screen_id).first()
    ]

    existing_shows = (
        Show.query
        .filter(
            Show.show_time >= day_start,
            Show.show_time < day_end
        )
        .order_by(Show.show_time.asc())
        .all()
    )

    # Movies already scheduled in the period are not duplicated.
    scheduled_movie_ids = {
        show.movie_id
        for show in existing_shows
        if show.show_time + timedelta(
            minutes=show.movie.duration_minutes
        ) > now
    }

    # Store occupied intervals by screen and date.
    occupied = {}

    for show in existing_shows:
        duration = show.movie.duration_minutes
        show_start = show.show_time
        show_end = show_start + timedelta(minutes=duration)

        key = (show.screen_id, show_start.date())
        occupied.setdefault(key, []).append((show_start, show_end))

    for key in occupied:
        occupied[key].sort(key=lambda interval: interval[0])

    proposed = []
    skipped = []

    gap = timedelta(minutes=30)
    opening_time = datetime.strptime("10:00", "%H:%M").time()
    closing_time = datetime.strptime("23:00", "%H:%M").time()

    for movie in movies:
        if movie.movie_id in scheduled_movie_ids:
            skipped.append({
                "movie": movie.title,
                "reason": "Already has a show in this scheduling period."
            })
            continue

        if not movie.duration_minutes or movie.duration_minutes <= 0:
            skipped.append({
                "movie": movie.title,
                "reason": "Invalid movie duration."
            })
            continue

        best_slot = None

        for day_offset in range(14):
            current_day = first_day + timedelta(days=day_offset)

            for screen in screens:
                candidate = datetime.combine(current_day, opening_time)

                # Do not schedule a show in the past.
                if current_day == now.date() and candidate <= now:
                    candidate = now.replace(
                        second=0,
                        microsecond=0
                    )
                    remainder = candidate.minute % 15
                    if remainder:
                        candidate += timedelta(minutes=15 - remainder)

                key = (screen.screen_id, current_day)
                intervals = occupied.get(key, [])

                for existing_start, existing_end in intervals:
                    candidate_end = candidate + timedelta(
                        minutes=movie.duration_minutes
                    )

                    if candidate_end + gap <= existing_start:
                        break

                    if candidate < existing_end + gap:
                        candidate = existing_end + gap

                candidate_end = candidate + timedelta(
                    minutes=movie.duration_minutes
                )

                closing = datetime.combine(current_day, closing_time)

                if candidate_end <= closing:
                    slot = (candidate, screen)

                    if best_slot is None or slot[0] < best_slot[0]:
                        best_slot = slot

            # Once a slot is found on this day, later days cannot be earlier.
            if best_slot is not None:
                break

        if best_slot is None:
            skipped.append({
                "movie": movie.title,
                "reason": "No available screen slot in the next 14 days."
            })
            continue

        show_start, selected_screen = best_slot
        show_end = show_start + timedelta(
            minutes=movie.duration_minutes
        )

        proposed.append({
            "movie": movie,
            "screen": selected_screen,
            "show_time": show_start,
            "show_end": show_end
        })

        key = (selected_screen.screen_id, show_start.date())
        occupied.setdefault(key, []).append((show_start, show_end))
        occupied[key].sort(key=lambda interval: interval[0])

    return proposed, skipped


@admin_bp.route("/shows/auto", methods=["GET", "POST"])
@login_required
@admin_required
def auto_schedule():
    if request.method == "POST":
        action = request.form.get("action", "")

        try:
            price = float(request.form.get("price", "0"))
        except (ValueError, TypeError):
            flash("Enter a valid ticket price.", "danger")
            return redirect(url_for("admin.auto_schedule"))

        if price <= 0:
            flash("Ticket price must be greater than zero.", "danger")
            return redirect(url_for("admin.auto_schedule"))

        proposed, skipped = build_auto_schedule()

        if action == "preview":
            return render_template(
                "admin/auto_schedule.html",
                proposed=proposed,
                skipped=skipped,
                price=price,
                preview=True
            )

        if action != "generate":
            flash("Invalid scheduling action.", "danger")
            return redirect(url_for("admin.auto_schedule"))

        if not proposed:
            flash("No new shows could be generated.", "warning")
            return redirect(url_for("admin.auto_schedule"))

        try:
            new_shows = [
                Show(
                    movie_id=item["movie"].movie_id,
                    screen_id=item["screen"].screen_id,
                    show_time=item["show_time"],
                    price=price
                )
                for item in proposed
            ]

            db.session.add_all(new_shows)
            db.session.commit()

            flash(
                f"{len(new_shows)} shows generated successfully. "
                f"{len(skipped)} movies skipped.",
                "success"
            )

        except IntegrityError:
            db.session.rollback()
            flash(
                "A scheduling conflict occurred. No shows were saved. "
                "Preview the schedule again.",
                "danger"
            )

        except Exception:
            db.session.rollback()
            flash("Could not generate shows. No changes were saved.", "danger")

        return redirect(url_for("admin.auto_schedule"))

    return render_template(
        "admin/auto_schedule.html",
        proposed=None,
        skipped=None,
        price=200,
        preview=False
    )
