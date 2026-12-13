import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/tmdb_5000")

movies = pd.read_csv(
    DATA_DIR / "tmdb_5000_movies.csv",
    low_memory=False
)

credits = pd.read_csv(
    DATA_DIR / "tmdb_5000_credits.csv",
    low_memory=False
)

print("\n========== ACTUAL MOVIE COLUMNS ==========")
for column in movies.columns:
    print(repr(column))

print("\n========== ACTUAL CREDITS COLUMNS ==========")
for column in credits.columns:
    print(repr(column))