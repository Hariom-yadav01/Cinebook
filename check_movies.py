
from app import create_app
from app.models import Movie

app = create_app()

with app.app_context():
    print("========== EXISTING MOVIE DATABASE ==========")

    print("Total movies:", Movie.query.count())

    print("\nFirst 10 existing movies:")

    movies = Movie.query.order_by(Movie.movie_id).limit(10).all()

    for movie in movies:
        print(
            movie.movie_id,
            "|",
            movie.title,
            "|",
            movie.genre,
            "|",
            movie.language
        )

    print("\n========== CHECK COMPLETE ==========")
