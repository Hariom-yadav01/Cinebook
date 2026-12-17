import re
from itertools import groupby
from datetime import datetime
from sqlalchemy import text
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash
)
from flask_login import login_required, current_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    Movie, Show, Screen, Theatre,
    Seat, BookingSeat, Booking
)

movies_bp = Blueprint("movies", __name__, url_prefix="/movies")



@movies_bp.route("/")
def movie_list():

    search = request.args.get("search", "").strip()
    selected_genre = request.args.get("genre", "").strip()
    selected_language = request.args.get("language", "").strip()
    selected_category = request.args.get("category", "").strip()

    query = Movie.query.filter(Movie.is_active.is_(True))

    # Search by movie title
    if search:
        query = query.filter(Movie.title.ilike(f"%{search}%"))

    # Filter by genre
    if selected_genre:
        query = query.filter(Movie.genre == selected_genre)

    # Filter by language
    if selected_language:
        query = query.filter(Movie.language == selected_language)

    # Filter by catalogue category
    categories = {
        "POPULAR_HINDI": "Popular Hindi",
        "POPULAR_REGIONAL": "Popular Regional",
        "POPULAR_INTERNATIONAL": "Popular International",
        "NOW_PLAYING": "Now Playing",
        "UPCOMING": "Upcoming",
    }

    if selected_category in categories:
        category_movie_ids = db.session.execute(
            text("""
                SELECT movie_id
                FROM movie_categories
                WHERE category = :category
            """),
            {"category": selected_category}
        ).scalars().all()

        query = query.filter(Movie.movie_id.in_(category_movie_ids))

    else:
        selected_category = ""

    movies = query.order_by(Movie.title.asc()).all()

    # Available genres
    genres = [
        row[0] for row in
        Movie.query.with_entities(Movie.genre)
        .filter(
            Movie.genre.isnot(None),
            Movie.is_active.is_(True)
        )
        .distinct()
        .order_by(Movie.genre)
        .all()
    ]

    # Available languages
    languages = [
        row[0] for row in
        Movie.query.with_entities(Movie.language)
        .filter(
            Movie.language.isnot(None),
            Movie.is_active.is_(True)
        )
        .distinct()
        .order_by(Movie.language)
        .all()
    ]

    return render_template(
        "movies.html",
        movies=movies,
        genres=genres,
        languages=languages,
        search=search,
        selected_genre=selected_genre,
        selected_language=selected_language,
        selected_category=selected_category,
        categories=categories
    )



@movies_bp.route("/<int:movie_id>")
def movie_detail(movie_id):

    movie = Movie.query.get_or_404(movie_id)

    shows = (
        Show.query
        .join(Screen, Show.screen_id == Screen.screen_id)
        .join(Theatre, Screen.theatre_id == Theatre.theatre_id)
        .filter(
            Show.movie_id == movie_id,
            Show.show_time >= datetime.now()
        )
        .order_by(Show.show_time.asc())
        .all()
    )

    return render_template(
        "movie_detail.html",
        movie=movie,
        shows=shows
    )


@movies_bp.route("/shows/<int:show_id>/seats")
def seat_selection(show_id):

    show = Show.query.get_or_404(show_id)

    seats = (
        Seat.query
        .filter_by(screen_id=show.screen_id)
        .order_by(Seat.seat_number.asc())
        .all()
    )

    booked_seat_ids = {
        row[0] for row in
        BookingSeat.query
        .with_entities(BookingSeat.seat_id)
        .filter_by(show_id=show_id)
        .all()
    }

    return render_template(
        "seat_selection.html",
        show=show,
        seats=seats,
        booked_seat_ids=booked_seat_ids
    )


@movies_bp.route("/shows/<int:show_id>/book", methods=["POST"])
@login_required
def create_booking(show_id):

    show = Show.query.get_or_404(show_id)

    # Read selected seat IDs from the submitted form
    raw_seat_ids = request.form.getlist("seat_ids")

    try:
        selected_seat_ids = [int(seat_id) for seat_id in raw_seat_ids]
    except (ValueError, TypeError):
        flash("Invalid seat selection.", "danger")
        return redirect(url_for("movies.seat_selection", show_id=show_id))

    # Require at least one seat and reject duplicate IDs
    if not selected_seat_ids or len(selected_seat_ids) != len(set(selected_seat_ids)):
        flash("Please select valid seats.", "warning")
        return redirect(url_for("movies.seat_selection", show_id=show_id))

    # Verify that every selected seat belongs to this show's screen
    seats = (
    Seat.query
    .filter_by(screen_id=show.screen_id)
    .all()
    )

    def seat_sort_key(seat):
        match = re.match(r"^([A-Za-z]+)[- ]?(\d+)$", seat.seat_number.strip())

        if match:
            return (match.group(1).upper(), int(match.group(2)))

        return (seat.seat_number.upper(), 0)

    seats.sort(key=seat_sort_key)

    seat_rows = []

    for row_name, row_seats in groupby(
        seats,
        key=lambda seat: (
            re.match(r"^([A-Za-z]+)[- ]?(\d+)$", seat.seat_number.strip()).group(1).upper()
            if re.match(r"^([A-Za-z]+)[- ]?(\d+)$", seat.seat_number.strip())
            else "OTHER"
        )
    ):
        seat_rows.append({
            "name": row_name,
            "seats": list(row_seats)
        })

    if len(seats) != len(selected_seat_ids):
        flash("One or more selected seats are invalid.", "danger")
        return redirect(url_for("movies.seat_selection", show_id=show_id))

    # Create booking and seat records in one transaction
    total_amount = show.price * len(seats)

    booking = Booking(
        user_id=current_user.user_id,
        show_id=show.show_id,
        total_amount=total_amount,
        status="PENDING"
    )

    db.session.add(booking)

    try:
        db.session.flush()

        for seat in seats:
            db.session.add(
                BookingSeat(
                    booking_id=booking.booking_id,
                    show_id=show.show_id,
                    seat_id=seat.seat_id,
                    screen_id=show.screen_id
                )
            )

        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        flash(
            "One or more seats have just been booked by someone else. Please select again.",
            "warning"
        )
        return redirect(url_for("movies.seat_selection", show_id=show_id))

    except Exception:
        db.session.rollback()
        flash("Unable to create your booking. Please try again.", "danger")
        return redirect(url_for("movies.seat_selection", show_id=show_id))

    flash("Your seats have been reserved successfully!", "success")

    return redirect(
        url_for("movies.booking_confirmation", booking_id=booking.booking_id)
    )


@movies_bp.route("/booking/<int:booking_id>/confirmation")
@login_required
def booking_confirmation(booking_id):

    booking = Booking.query.filter_by(
        booking_id=booking_id,
        user_id=current_user.user_id
    ).first_or_404()

    return render_template(
        "booking_confirmation.html",
        booking=booking
    )