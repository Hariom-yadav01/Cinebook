
import os
import time
import requests

from app import create_app
from app.extensions import db
from app.models import Movie


API_KEY = os.getenv("TMDB_API_KEY")

if not API_KEY:
    raise RuntimeError("TMDB_API_KEY environment variable is missing.")

IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"
API_URL = "https://api.themoviedb.org/3/movie/{}"

app = create_app()

with app.app_context():
    movies = Movie.query.filter(
        (Movie.poster_url.is_(None)) | (Movie.poster_url == "")
    ).all()

    print(f"Movies needing posters: {len(movies)}")

    updated = 0
    not_found = 0
    failed = 0

    for index, movie in enumerate(movies, start=1):
        try:
            response = requests.get(
                API_URL.format(movie.movie_id),
                params={"api_key": API_KEY},
                timeout=15
            )

            if response.status_code == 404:
                not_found += 1
            else:
                response.raise_for_status()
                data = response.json()
                poster_path = data.get("poster_path")

                if poster_path:
                    movie.poster_url = IMAGE_BASE_URL + poster_path
                    updated += 1
                else:
                    not_found += 1

            if index % 50 == 0:
                db.session.commit()
                print(f"Checked {index}/{len(movies)} movies")

            time.sleep(0.05)

        except requests.RequestException as error:
            failed += 1
            print(f"Failed: {movie.title} - {error}")

    db.session.commit()

    print("\nPoster update complete")
    print(f"Updated: {updated}")
    print(f"No poster found: {not_found}")
    print(f"Failed requests: {failed}")
