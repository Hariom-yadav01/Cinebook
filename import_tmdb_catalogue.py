
import os
import json
from pathlib import Path

from sqlalchemy import text, bindparam
from app import create_app
from app.extensions import db


CATALOGUE_FILE = Path("data/tmdb_catalogue.json")
EXPECTED_DATABASE = "movie_reservation_db_khiy"


def main():
    if not CATALOGUE_FILE.exists():
        raise FileNotFoundError(f"Catalogue not found: {CATALOGUE_FILE}")

    with CATALOGUE_FILE.open(encoding="utf-8") as file:
        movies = json.load(file)

    if not movies:
        raise ValueError("Catalogue is empty.")

    ids = [movie["tmdb_id"] for movie in movies]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate TMDB IDs found.")

    if os.getenv("CINEBOOK_ALLOW_RENDER_IMPORT") != "YES":
        raise RuntimeError("Render import not explicitly authorized.")

    app = create_app()

    with app.app_context():
        try:
            database_url = db.engine.url

            if database_url.database != EXPECTED_DATABASE:
                raise RuntimeError(
                    f"Wrong database: {database_url.database}"
                )

            if not database_url.host or database_url.host in {
                "localhost", "127.0.0.1", "::1"
            }:
                raise RuntimeError("Not a remote database.")

            print("Render database safety checks passed.")
            print(f"Connected database: {database_url.database}")
            print(f"Catalogue movies: {len(movies)}")

            # Check existing IDs and verify the two known duplicates.
            existing_query = text(
                "SELECT movie_id, title FROM movies WHERE movie_id IN :ids"
            ).bindparams(bindparam("ids", expanding=True))

            existing_rows = db.session.execute(
                existing_query, {"ids": ids}
            ).all()

            expected_existing = {
                771: "Home Alone",
                26022: "My Name Is Khan",
            }

            for row in existing_rows:
                if expected_existing.get(row.movie_id) != row.title:
                    raise RuntimeError(
                        f"Unexpected existing movie: "
                        f"{row.movie_id}, {row.title}"
                    )

            if {row.movie_id for row in existing_rows} != set(expected_existing):
                raise RuntimeError(
                    "Expected existing movie records do not match."
                )

            print("Existing movie records verified.")

            # Create movie categories table.
            db.session.execute(text("""
                CREATE TABLE IF NOT EXISTS movie_categories (
                    movie_id BIGINT NOT NULL
                        REFERENCES movies(movie_id) ON DELETE CASCADE,
                    category VARCHAR(50) NOT NULL,
                    PRIMARY KEY (movie_id, category)
                )
            """))

            # Insert new movies and update the two verified existing movies.
            insert_movie = text("""
                INSERT INTO movies (
                    movie_id, title, genre, language,
                    duration_minutes, release_date,
                    description, poster_url, rating, is_active
                )
                VALUES (
                    :movie_id, :title, :genre, :language,
                    :duration_minutes, :release_date,
                    :description, :poster_url, :rating, TRUE
                )
                ON CONFLICT (movie_id) DO UPDATE SET
                    title = EXCLUDED.title,
                    genre = EXCLUDED.genre,
                    language = EXCLUDED.language,
                    duration_minutes = EXCLUDED.duration_minutes,
                    release_date = EXCLUDED.release_date,
                    description = EXCLUDED.description,
                    poster_url = EXCLUDED.poster_url,
                    rating = EXCLUDED.rating,
                    is_active = TRUE
            """)

            movie_rows = [
                {
                    "movie_id": movie["tmdb_id"],
                    "title": movie["title"],
                    "genre": movie.get("genre"),
                    "language": movie.get("language"),
                    "duration_minutes": movie["duration_minutes"],
                    "release_date": movie.get("release_date") or None,
                    "description": movie.get("description"),
                    "poster_url": movie.get("poster_url"),
                    "rating": movie.get("rating"),
                }
                for movie in movies
            ]

            db.session.execute(insert_movie, movie_rows)

            # Insert category links.
            category_rows = [
                {
                    "movie_id": movie["tmdb_id"],
                    "category": category,
                }
                for movie in movies
                for category in movie.get("categories", [])
            ]

            if category_rows:
                db.session.execute(
                    text("""
                        INSERT INTO movie_categories (movie_id, category)
                        VALUES (:movie_id, :category)
                        ON CONFLICT DO NOTHING
                    """),
                    category_rows,
                )

            # Verify all 89 catalogue IDs exist.
            id_query = text(
                "SELECT movie_id FROM movies WHERE movie_id IN :ids"
            ).bindparams(bindparam("ids", expanding=True))

            inserted_count = db.session.execute(
                id_query, {"ids": ids}
            ).scalars().all()

            if len(inserted_count) != len(movies):
                raise RuntimeError("Inserted movie count mismatch.")

            # Deactivate old movies but preserve their records.
            deactivate_old = text(
                "UPDATE movies SET is_active = FALSE "
                "WHERE movie_id NOT IN :ids"
            ).bindparams(bindparam("ids", expanding=True))

            db.session.execute(deactivate_old, {"ids": ids})

            # Ensure all catalogue movies are active.
            db.session.execute(
                text("""
                    UPDATE movies
                    SET is_active = TRUE
                    WHERE movie_id IN :ids
                """).bindparams(bindparam("ids", expanding=True)),
                {"ids": ids},
            )

            db.session.commit()

            print("\nCatalogue import completed successfully.")
            print(f"Movies in catalogue: {len(movies)}")
            print(f"Category links: {len(category_rows)}")
            print("Old movies: inactive; records preserved.")
            print("New catalogue: active.")

        except Exception as error:
            db.session.rollback()
            print("\nImport failed. Transaction rolled back.")
            print(f"Original error: {error}")
            raise


if __name__ == "__main__":
    main()
