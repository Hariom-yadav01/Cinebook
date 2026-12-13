
import pandas as pd
from pathlib import Path

# Dataset folder
DATA_DIR = Path("data/tmdb_5000")

movies_file = DATA_DIR / "tmdb_5000_movies.csv"
credits_file = DATA_DIR / "tmdb_5000_credits.csv"


def inspect_dataset(file_path, dataset_name):

    print("\n" + "=" * 70)
    print(f"INSPECTING: {dataset_name}")
    print("=" * 70)

    if not file_path.exists():
        print(f"ERROR: File not found: {file_path}")
        return None

    # Load CSV
    df = pd.read_csv(file_path, low_memory=False)

    # 1. Dataset size
    print("\n1. DATASET SIZE")
    print("Rows:", df.shape[0])
    print("Columns:", df.shape[1])

    # 2. Column names
    print("\n2. COLUMN NAMES")
    print(df.columns.tolist())

    # 3. First five records
    print("\n3. FIRST FIVE RECORDS")
    print(df.head().to_string())

    # 4. Data types
    print("\n4. DATA TYPES")
    print(df.dtypes)

    # 5. Missing values
    print("\n5. MISSING VALUES")
    missing = df.isnull().sum()
    print(missing[missing > 0].sort_values(ascending=False))

    # 6. Duplicate records
    print("\n6. DUPLICATE RECORDS")
    print("Completely duplicated rows:", df.duplicated().sum())

    # 7. Unique movie IDs
    if "id" in df.columns:
        print("\n7. UNIQUE MOVIE IDs")
        print("Unique IDs:", df["id"].nunique())
        print("Duplicate IDs:", df["id"].duplicated().sum())

    # 8. Basic statistics
    print("\n8. BASIC STATISTICS")
    print(df.describe(include="all").to_string())

    return df


# Inspect both datasets
movies_df = inspect_dataset(
    movies_file,
    "TMDB MOVIES"
)

credits_df = inspect_dataset(
    credits_file,
    "TMDB CREDITS"
)

# Check whether both datasets can be matched
if movies_df is not None and credits_df is not None:

    print("\n" + "=" * 70)
    print("MOVIE ID MATCHING")
    print("=" * 70)

    print("Movies dataset IDs:", movies_df["id"].nunique())
    print("Credits dataset IDs:", credits_df["movie_id"].nunique())

    movies_ids = set(movies_df["id"].dropna())
    credits_ids = set(credits_df["movie_id"].dropna())

    print("Matching IDs:", len(movies_ids & credits_ids))
    print("Movies without credits:", len(movies_ids - credits_ids))
    print("Credits without movies:", len(credits_ids - movies_ids))

    print("\nInspection completed successfully.")
