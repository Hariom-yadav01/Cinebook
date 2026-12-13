
import json
import pandas as pd

from app import create_app
from app.extensions import db
from app.models import Movie


# --------------------------------------------------
# 1. FILE PATH
# --------------------------------------------------

CSV_PATH = (
    r"C:\Users\Acer\OneDrive\Desktop\Project"
    r"\data\tmdb_5000\tmdb_5000_movies.csv"
)

BATCH_SIZE = 500


# --------------------------------------------------
# 2. HELPER FUNCTIONS
# --------------------------------------------------

def clean_text(value):
    """Convert empty or missing values to None."""
    if pd.isna(value):
        return None

    value = str(value).strip()
    return value if value else None


def extract_genres(value):
    """Convert genre JSON into comma-separated names."""
    if pd.isna(value):
        return None

    try:
        genres = json.loads(value)
        names = [
            genre["name"]
            for genre in genres
            if genre.get("name")
        ]

        return ", ".join(names)[:100] or None

    except (json.JSONDecodeError, TypeError):
        return None


def clean_release_date(value):
    """Convert release date into Python date."""
    if pd.isna(value):
        return None

    try:
        return pd.to_datetime(
            value, errors="coerce"
        ).date() if pd.notna(
            pd.to_datetime(value, errors="coerce")
        ) else None

    except (ValueError, TypeError):
        return None


# --------------------------------------------------
# 3. IMPORT FUNCTION
# --------------------------------------------------

def import_movies():

    app = create_app()

    with app.app_context():

        print("\n========== TMDB MOVIE IMPORT ==========\n")

        # Read CSV
        df = pd.read_csv(CSV_PATH)

        print("CSV records found:", len(df))

        # Get existing movie IDs
        existing_ids = {
            movie_id
            for (movie_id,) in db.session.query(
                Movie.movie_id
            ).all()
        }

        print("Existing movies in database:", len(existing_ids))

        imported = 0
        skipped = 0
        invalid = 0

        batch = []

        for _, row in df.iterrows():

            try:
                movie_id = int(row["id"])

                # Skip existing movies
                if movie_id in existing_ids:
                    skipped += 1
                    continue

                title = clean_text(row["title"])
                runtime = pd.to_numeric(
                    row["runtime"], errors="coerce"
                )

                # Required fields
                if not title or pd.isna(runtime) or runtime <= 0:
                    invalid += 1
                    continue

                rating = pd.to_numeric(
                    row["vote_average"], errors="coerce"
                )

                if pd.isna(rating) or not 0 <= rating <= 10:
                    rating = None

                movie = Movie(
                    movie_id=movie_id,
                    title=title[:200],
                    genre=extract_genres(row["genres"]),
                    language=clean_text(
                        row["original_language"]
                    )[:50] if clean_text(
                        row["original_language"]
                    ) else None,
                    duration_minutes=int(runtime),
                    release_date=clean_release_date(
                        row["release_date"]
                    ),
                    description=clean_text(row["overview"]),
                    poster_url=None,
                    rating=round(float(rating), 1)
                    if rating is not None else None
                )

                batch.append(movie)
                existing_ids.add(movie_id)

                if len(batch) >= BATCH_SIZE:
                    db.session.add_all(batch)
                    db.session.commit()

                    imported += len(batch)
                    print("Imported so far:", imported)

                    batch.clear()

            except Exception as error:
                db.session.rollback()
                print(
                    f"Skipping movie ID {row.get('id')}: {error}"
                )
                invalid += 1

        # Insert remaining records
        if batch:
            db.session.add_all(batch)
            db.session.commit()
            imported += len(batch)

        print("\n========== IMPORT SUMMARY ==========")
        print("New movies imported:", imported)
        print("Existing movies skipped:", skipped)
        print("Invalid records skipped:", invalid)
        print("Total movies now:", Movie.query.count())
        print("\n========== IMPORT COMPLETE ==========")


# --------------------------------------------------
# 4. RUN SCRIPT
# --------------------------------------------------

if __name__ == "__main__":
    import_movies()
