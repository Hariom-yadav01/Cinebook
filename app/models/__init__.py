from flask_login import UserMixin
from datetime import datetime

from app.extensions import db

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    Index,
    and_,
)

from sqlalchemy.orm import foreign

# 1. USERS
class User(UserMixin, db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.BigInteger, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20))
    role = db.Column(db.String(20), nullable=False, default="CUSTOMER")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", back_populates="user")
    def get_id(self):
        return str(self.user_id)

# 2. MOVIES
class Movie(db.Model):
    __tablename__ = "movies"

    movie_id = db.Column(db.BigInteger, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    genre = db.Column(db.String(100))
    language = db.Column(db.String(50))
    duration_minutes = db.Column(db.Integer, nullable=False)
    release_date = db.Column(db.Date)
    description = db.Column(db.Text)
    poster_url = db.Column(db.String(500))
    rating = db.Column(db.Numeric(3, 1))

    __table_args__ = (
        CheckConstraint("duration_minutes > 0"),
        CheckConstraint("rating >= 0 AND rating <= 10"),
        Index("idx_shows_movie_id", "movie_id"),
    )

    shows = db.relationship("Show", back_populates="movie")

    poster_url = db.Column(db.String(500))
    rating = db.Column(db.Numeric(3, 1))
    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=db.true()
    )
# 3. THEATRES
class Theatre(db.Model):
    __tablename__ = "theatres"

    theatre_id = db.Column(db.BigInteger, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    location = db.Column(db.String(255))
    city = db.Column(db.String(100), nullable=False)

    screens = db.relationship("Screen", back_populates="theatre")


# 4. SCREENS
class Screen(db.Model):
    __tablename__ = "screens"

    screen_id = db.Column(db.BigInteger, primary_key=True)
    theatre_id = db.Column(
        db.BigInteger,
        ForeignKey("theatres.theatre_id"),
        nullable=False
    )
    screen_name = db.Column(db.String(100), nullable=False)

    __table_args__ = (
        UniqueConstraint("theatre_id", "screen_name"),
    )

    theatre = db.relationship("Theatre", back_populates="screens")
    seats = db.relationship("Seat", back_populates="screen")
    shows = db.relationship("Show", back_populates="screen")


# 5. SEATS

class Seat(db.Model):
    __tablename__ = "seats"

    seat_id = db.Column(db.BigInteger, primary_key=True)
    screen_id = db.Column(
        db.BigInteger,
        ForeignKey("screens.screen_id"),
        nullable=False
    )
    seat_number = db.Column(db.String(20), nullable=False)
    seat_type = db.Column(db.String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint("screen_id", "seat_number"),
        UniqueConstraint("seat_id", "screen_id"),
    )

    screen = db.relationship("Screen", back_populates="seats")

    booking_seats = db.relationship(
        "BookingSeat",
        back_populates="seat",
        primaryjoin=lambda: and_(
            Seat.seat_id == foreign(BookingSeat.seat_id),
            Seat.screen_id == BookingSeat.screen_id
        )
    )


# 6. SHOWS
class Show(db.Model):
    __tablename__ = "shows"

    show_id = db.Column(db.BigInteger, primary_key=True)
    movie_id = db.Column(
        db.BigInteger,
        ForeignKey("movies.movie_id"),
        nullable=False
    )
    screen_id = db.Column(
        db.BigInteger,
        ForeignKey("screens.screen_id"),
        nullable=False
    )
    show_time = db.Column(db.DateTime, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)

    __table_args__ = (
        UniqueConstraint("screen_id", "show_time"),
        UniqueConstraint("show_id", "screen_id"),
        CheckConstraint("price > 0"),
        Index("idx_shows_screen_time", "screen_id", "show_time"),
    )

    movie = db.relationship("Movie", back_populates="shows")
    screen = db.relationship("Screen", back_populates="shows")

    bookings = db.relationship(
        "Booking",
        back_populates="show",
        foreign_keys="[Booking.show_id]"
    )

   
    booking_seats = db.relationship(
        "BookingSeat",
        back_populates="show",
        primaryjoin=lambda: and_(
            Show.show_id == foreign(BookingSeat.show_id),
            Show.screen_id == BookingSeat.screen_id
        )
    )



# 7. BOOKINGS
class Booking(db.Model):
    __tablename__ = "bookings"

    booking_id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(
        db.BigInteger,
        ForeignKey("users.user_id"),
        nullable=False
    )
    show_id = db.Column(
        db.BigInteger,
        ForeignKey("shows.show_id"),
        nullable=False
    )
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="PENDING")
    booking_date = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("booking_id", "show_id"),
        CheckConstraint("total_amount >= 0"),
        Index("idx_bookings_user_id", "user_id"),
    )

    user = db.relationship("User", back_populates="bookings")
    show = db.relationship(
        "Show",
        back_populates="bookings",
        foreign_keys=[show_id]
    )

    
    booking_seats = db.relationship(
        "BookingSeat",
        back_populates="booking",
        primaryjoin=lambda: and_(
            Booking.booking_id == foreign(BookingSeat.booking_id),
            Booking.show_id == BookingSeat.show_id
        )
    )

    payments = db.relationship("Payment", back_populates="booking")


# 8. BOOKING SEATS
class BookingSeat(db.Model):
    __tablename__ = "booking_seats"

    booking_seat_id = db.Column(db.BigInteger, primary_key=True)
    booking_id = db.Column(db.BigInteger, nullable=False)
    show_id = db.Column(db.BigInteger, nullable=False)
    seat_id = db.Column(db.BigInteger, nullable=False)
    screen_id = db.Column(db.BigInteger, nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["booking_id", "show_id"],
            ["bookings.booking_id", "bookings.show_id"]
        ),
        ForeignKeyConstraint(
            ["show_id", "screen_id"],
            ["shows.show_id", "shows.screen_id"]
        ),
        ForeignKeyConstraint(
            ["seat_id", "screen_id"],
            ["seats.seat_id", "seats.screen_id"]
        ),
        UniqueConstraint("show_id", "seat_id"),
        Index("idx_booking_seats_show_id", "show_id"),
    )

    
    booking = db.relationship(
        "Booking",
        back_populates="booking_seats",
        foreign_keys=lambda: [
            BookingSeat.booking_id
        ]
    )

    show = db.relationship(
        "Show",
        back_populates="booking_seats",
        foreign_keys=lambda: [
            BookingSeat.show_id
        ]
    )

    seat = db.relationship(
        "Seat",
        back_populates="booking_seats",
        foreign_keys=lambda: [
            BookingSeat.seat_id
        ]
    )



# 9. PAYMENTS
class Payment(db.Model):
    __tablename__ = "payments"

    payment_id = db.Column(db.BigInteger, primary_key=True)
    booking_id = db.Column(
        db.BigInteger,
        ForeignKey("bookings.booking_id"),
        nullable=False
    )
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    payment_method = db.Column(db.String(30))
    transaction_reference = db.Column(
        db.String(100),
        unique=True
    )
    payment_status = db.Column(
        db.String(20),
        nullable=False,
        default="PENDING"
    )
    payment_date = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("amount >= 0"),
        Index("idx_payments_booking_id", "booking_id"),
    )

    booking = db.relationship("Booking", back_populates="payments")

