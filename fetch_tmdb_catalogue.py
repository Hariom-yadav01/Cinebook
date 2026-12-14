
import os
import json
import time
import requests
from pathlib import Path

API_KEY = os.getenv("TMDB_API_KEY")
BASE_URL = "https://api.themoviedb.org/3"
IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

OUTPUT_FILE = Path("data/tmdb_catalogue.json")

INDIAN_LANGUAGES = {
    "hi", "ta", "te", "ml", "kn", "bn", "mr", "pa"
}

session = requests.Session()



def tmdb_get(endpoint, params=None):
    if not API_KEY:
        raise RuntimeError(
            "TMDB_API_KEY environment variable is missing."
        )

    request_params = {"api_key": API_KEY}

    if params:
        request_params.update(params)

    url = f"{BASE_URL}/{endpoint}"

    for attempt in range(1, 6):
        try:
            response = session.get(
                url,
                params=request_params,
                timeout=(15, 60),
                headers={
                    "User-Agent": "CineBook Movie Catalogue/1.0"
                }
            )

            if response.status_code == 429:
                wait = int(response.headers.get("Retry-After", 5))
                print(f"TMDB rate limit. Waiting {wait} seconds...")
                time.sleep(max(wait, 5))
                continue

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as error:
            print(
                f"TMDB connection attempt {attempt}/5 failed: {error}"
            )

            if attempt == 5:
                raise

            time.sleep(attempt * 5)

    raise RuntimeError(f"TMDB request failed: {endpoint}")


# Store each movie once, but retain all its catalogue categories.
catalogue = {}


def add_movies(results, category, limit=None):
    added = 0

    for item in results:
        movie_id = item.get("id")
        title = item.get("title")

        if not movie_id or not title:
            continue

        if movie_id not in catalogue:
            catalogue[movie_id] = {
                "tmdb_id": movie_id,
                "title": title,
                "categories": []
            }

        if category not in catalogue[movie_id]["categories"]:
            catalogue[movie_id]["categories"].append(category)

        added += 1

        if limit and added >= limit:
            break


def get_pages(endpoint, category, pages=1, params=None, limit=None):
    results = []

    for page in range(1, pages + 1):
        query = dict(params or {})
        query["page"] = page

        data = tmdb_get(endpoint, query)
        results.extend(data.get("results", []))

        time.sleep(0.25)

    add_movies(results, category, limit)


def fetch_hindi_movies():
    print("Fetching popular Hindi movies...")

    get_pages(
        "discover/movie",
        "POPULAR_HINDI",
        pages=2,
        params={
            "with_original_language": "hi",
            "sort_by": "popularity.desc",
            "vote_count.gte": 20,
            "region": "IN"
        },
        limit=20
    )


def fetch_regional_movies():
    print("Fetching selected regional Indian movies...")

    languages = ["ta", "te", "ml", "kn", "bn", "mr", "pa"]

    for language in languages:
        get_pages(
            "discover/movie",
            "POPULAR_REGIONAL",
            pages=1,
            params={
                "with_original_language": language,
                "sort_by": "popularity.desc",
                "vote_count.gte": 20,
                "region": "IN"
            },
            limit=4
        )


def fetch_international_movies():
    print("Fetching popular international movies...")

    data = tmdb_get(
        "movie/popular",
        {"region": "IN", "page": 1}
    )

    international = [
        movie for movie in data.get("results", [])
        if movie.get("original_language") not in INDIAN_LANGUAGES
    ]

    add_movies(
        international,
        "POPULAR_INTERNATIONAL",
        limit=20
    )


def fetch_now_playing():
    print("Fetching movies currently playing in India...")

    get_pages(
        "movie/now_playing",
        "NOW_PLAYING",
        pages=2,
        params={"region": "IN"},
        limit=20
    )


def fetch_upcoming():
    print("Fetching upcoming Indian releases...")

    get_pages(
        "movie/upcoming",
        "UPCOMING",
        pages=2,
        params={"region": "IN"},
        limit=20
    )


def enrich_movie(movie_id, movie):
    details = tmdb_get(f"movie/{movie_id}")

    runtime = details.get("runtime")
    poster_path = details.get("poster_path")

    if not runtime or runtime <= 0:
        return None

    movie["title"] = details.get("title") or movie["title"]
    movie["genre"] = ", ".join(
        genre["name"] for genre in details.get("genres", [])
    )[:100]

    movie["language"] = details.get("original_language")
    movie["duration_minutes"] = runtime
    movie["release_date"] = details.get("release_date") or None
    movie["description"] = details.get("overview") or ""

    movie["poster_url"] = (
        IMAGE_BASE + poster_path if poster_path else None
    )

    movie["rating"] = details.get("vote_average")
    movie["poster_available"] = bool(poster_path)

    return movie


def main():
    print("Starting TMDB catalogue fetch...")

    fetch_hindi_movies()
    fetch_regional_movies()
    fetch_international_movies()
    fetch_now_playing()
    fetch_upcoming()

    print(f"\nUnique movies collected: {len(catalogue)}")
    print("Fetching complete movie details and poster paths...")

    final_movies = []
    failed = 0

    for index, (movie_id, movie) in enumerate(catalogue.items(), 1):
        try:
            enriched = enrich_movie(movie_id, movie)

            if enriched:
                final_movies.append(enriched)
            else:
                failed += 1

        except requests.RequestException as error:
            print(f"Failed: {movie['title']} - {error}")
            failed += 1

        except Exception as error:
            print(f"Error: {movie['title']} - {error}")
            failed += 1

        if index % 10 == 0:
            print(f"Processed {index}/{len(catalogue)}")

        time.sleep(0.25)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(
            final_movies,
            file,
            indent=2,
            ensure_ascii=False
        )

    poster_count = sum(
        1 for movie in final_movies
        if movie["poster_available"]
    )

    print("\nCatalogue fetch completed.")
    print(f"Movies saved: {len(final_movies)}")
    print(f"Movies with posters: {poster_count}")
    print(f"Movies without posters: {len(final_movies) - poster_count}")
    print(f"Failed or skipped: {failed}")
    print(f"Output file: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
