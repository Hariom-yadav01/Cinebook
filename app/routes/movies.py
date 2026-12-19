from sqlalchemy import text, func
import re
from itertools import groupby
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)
from flask_login import login_required, current_user

from app.extensions import db
from app.models import (
    Movie,
    Show,
    Screen,
    Theatre,
    Seat,
    BookingSeat,
    Booking
)


movies_bp = Blueprint("movies", __name__, url_prefix="/movies")


# Database show times are treated as Indian Standard Time (IST).
def current_ist():
    return datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)


# Sort seats naturally: A1, A2, A3 ... A10.
def seat_sort_key(seat):
    match = re.match(
        r"^([A-Za-z]+)[- ]?(\d+)$",
        seat.seat_number.strip()
    )

    if match:
        return (match.group(1).upper(), int(match.group(2)))

    return (seat.seat_number.upper(), 0)


def build_seat_rows(seats):
    seats = sorted(seats, key=seat_sort_key)

    rows = []

    for row_name, row_seats in groupby(
        seats,
        key=lambda seat: (
            re.match(
                r"^([A-Za-z]+)[- ]?(\d+)$",
                seat.seat_number.strip()
            ).group(1).upper()
            if re.match(
                r"^([A-Za-z]+)[- ]?(\d+)$",
                seat.seat_number.strip()
            )
            else "OTHER"
        )
    ):
        rows.append({
            "name": row_name,
            "seats": list(row_seats)
        })

    return rows

@movies_bp.route("/")
def movie_list():

    search = request.args.get("search", "").strip()
    selected_genre = request.args.get("genre", "").strip()
    selected_language = request.args.get("language", "").strip()

    # Only active movies with a usable poster URL.
    base_query = Movie.query.filter(
        Movie.is_active.is_(True),
        Movie.poster_url.isnot(None),
        func.trim(Movie.poster_url) != ""
    )

    def get_category_movies(category_sql, order_by_rating=False):
        movie_ids = db.session.execute(
            text(category_sql)
        ).scalars().all()

        query = base_query.filter(
            Movie.movie_id.in_(movie_ids)
        )

        if order_by_rating:
            query = query.order_by(
                Movie.rating.desc().nullslast(),
                Movie.title.asc()
            )
        else:
            query = query.order_by(
                Movie.release_date.desc().nullslast(),
                Movie.title.asc()
            )

        return query.all()

    # Search and filters show one result list.
    is_filtered = bool(
        search or selected_genre or selected_language
    )

    if is_filtered:

        query = base_query

        if search:
            query = query.filter(
                Movie.title.ilike(f"%{search}%")
            )

        if selected_genre:
            query = query.filter(
                Movie.genre == selected_genre
            )

        if selected_language:
            query = query.filter(
                Movie.language == selected_language
            )

        movies = query.order_by(
            Movie.title.asc()
        ).all()

        now_playing_movies = []
        popular_movies = []

    else:

        movies = []

        now_playing_movies = get_category_movies("""
            SELECT DISTINCT movie_id
            FROM movie_categories
            WHERE category = 'NOW_PLAYING'
        """)

        popular_movies = get_category_movies("""
            SELECT DISTINCT movie_id
            FROM movie_categories
            WHERE category IN (
                'POPULAR_HINDI',
                'POPULAR_REGIONAL',
                'POPULAR_INTERNATIONAL'
            )
        """, order_by_rating=True)

    # Filter dropdown options to match the visible catalogue.
    genres = [
        row[0] for row in
        base_query.with_entities(Movie.genre)
        .filter(Movie.genre.isnot(None))
        .distinct()
        .order_by(Movie.genre)
        .all()
    ]

    languages = [
        row[0] for row in
        base_query.with_entities(Movie.language)
        .filter(Movie.language.isnot(None))
        .distinct()
        .order_by(Movie.language)
        .all()
    ]

    return render_template(
        "movies.html",
        movies=movies,
        now_playing_movies=now_playing_movies,
        popular_movies=popular_movies,
        genres=genres,
        languages=languages,
        search=search,
        selected_genre=selected_genre,
        selected_language=selected_language,
        is_filtered=is_filtered
    )

    search = request.args.get("search", "").strip()
    selected_genre = request.args.get("genre", "").strip()
    selected_language = request.args.get("language", "").strip()
    selected_category = request.args.get("category", "").strip()

    query = Movie.query.filter(Movie.is_active.is_(True))

    if search:
        query = query.filter(Movie.title.ilike(f"%{search}%"))

    if selected_genre:
        query = query.filter(Movie.genre == selected_genre)

    if selected_language:
        query = query.filter(Movie.language == selected_language)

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

        query = query.filter(
            Movie.movie_id.in_(category_movie_ids)
        )
    else:
        selected_category = ""

    movies = query.order_by(Movie.title.asc()).all()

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

    movie = Movie.query.filter_by(
        movie_id=movie_id,
        is_active=True
    ).first_or_404()

    shows = (
        Show.query
        .join(Screen, Show.screen_id == Screen.screen_id)
        .join(Theatre, Screen.theatre_id == Theatre.theatre_id)
        .filter(
            Show.movie_id == movie_id,
            Show.show_time >= current_ist()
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

    if show.show_time < current_ist():
        flash("This show has already started or finished.", "warning")
        return redirect(
            url_for("movies.movie_detail", movie_id=show.movie_id)
        )

    seats = (
        Seat.query
        .filter_by(screen_id=show.screen_id)
        .all()
    )

    seat_rows = build_seat_rows(seats)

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
        seat_rows=seat_rows,
        booked_seat_ids=booked_seat_ids
    )


@movies_bp.route("/shows/<int:show_id>/book", methods=["POST"])
@login_required
def create_booking(show_id):

    show = Show.query.get_or_404(show_id)

    if show.show_time < current_ist():
        flash("This show is no longer available for booking.", "warning")
        return redirect(
            url_for("movies.movie_detail", movie_id=show.movie_id)
        )

    raw_seat_ids = request.form.getlist("seat_ids")

    try:
        selected_seat_ids = [int(seat_id) for seat_id in raw_seat_ids]
    except (ValueError, TypeError):
        flash("Invalid seat selection.", "danger")
        return redirect(
            url_for("movies.seat_selection", show_id=show_id)
        )

    if (
        not selected_seat_ids
        or len(selected_seat_ids) != len(set(selected_seat_ids))
    ):
        flash("Please select valid seats.", "warning")
        return redirect(
            url_for("movies.seat_selection", show_id=show_id)
        )

    try:
        # Fetch ONLY the seats selected by the customer.
        # Lock these seat records while checking availability.
        selected_seats = (
            Seat.query
            .filter(
                Seat.screen_id == show.screen_id,
                Seat.seat_id.in_(selected_seat_ids)
            )
            .with_for_update()
            .all()
        )

        # Verify that every submitted seat belongs to this screen.
        if len(selected_seats) != len(selected_seat_ids):
            flash("One or more selected seats are invalid.", "danger")
            return redirect(
                url_for("movies.seat_selection", show_id=show_id)
            )

        # Check whether any selected seat is already booked.
        already_booked = {
            row[0] for row in
            BookingSeat.query
            .with_entities(BookingSeat.seat_id)
            .filter(
                BookingSeat.show_id == show_id,
                BookingSeat.seat_id.in_(selected_seat_ids)
            )
            .all()
        }

        if already_booked:
            db.session.rollback()
            flash(
                "Some selected seats are already booked. Please select again.",
                "warning"
            )
            return redirect(
                url_for("movies.seat_selection", show_id=show_id)
            )

        selected_seats.sort(key=seat_sort_key)

        # Calculate amount using selected seats only.
        total_amount = show.price * len(selected_seats)

        booking = Booking(
            user_id=current_user.user_id,
            show_id=show.show_id,
            total_amount=total_amount,
            status="PENDING"
        )

        db.session.add(booking)
        db.session.flush()

        # Save only the selected seats.
        for seat in selected_seats:
            db.session.add(
                BookingSeat(
                    booking_id=booking.booking_id,
                    show_id=show.show_id,
                    seat_id=seat.seat_id,
                    screen_id=show.screen_id
                )
            )

        db.session.commit()

        booking_id = booking.booking_id

    except IntegrityError:
        db.session.rollback()

        flash(
            "A selected seat was just booked by another customer. "
            "Please select your seats again.",
            "warning"
        )

        return redirect(
            url_for("movies.seat_selection", show_id=show_id)
        )

    except Exception:
        db.session.rollback()

        flash(
            "Unable to create your booking. Please try again.",
            "danger"
        )

        return redirect(
            url_for("movies.seat_selection", show_id=show_id)
        )

    flash("Your booking has been saved successfully!", "success")

    return redirect(
        url_for(
            "movies.booking_confirmation",
            booking_id=booking_id
        )
    )


@movies_bp.route("/booking/<int:booking_id>/confirmation")
@login_required
def booking_confirmation(booking_id):

    booking = Booking.query.filter_by(
        booking_id=booking_id,
        user_id=current_user.user_id
    ).first_or_404()

    booking_seats = sorted(
        booking.booking_seats,
        key=lambda item: seat_sort_key(item.seat)
    )

    return render_template(
        "booking_confirmation.html",
        booking=booking,
        booking_seats=booking_seats
    )
