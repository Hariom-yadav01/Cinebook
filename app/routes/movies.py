from flask import Blueprint, render_template, request
from app.models import Movie

movies_bp = Blueprint("movies", __name__, url_prefix="/movies")


@movies_bp.route("/")
def movie_list():
    movies = Movie.query.order_by(Movie.title.asc()).all()

    return render_template(
        "movies.html",
        movies=movies,
        genres=[],
        languages=[],
        search="",
        selected_genre="",
        selected_language=""
    )


@movies_bp.route("/<int:movie_id>")
def movie_detail(movie_id):
    movie = Movie.query.get_or_404(movie_id)

    return render_template(
        "movie_detail.html",
        movie=movie
    )