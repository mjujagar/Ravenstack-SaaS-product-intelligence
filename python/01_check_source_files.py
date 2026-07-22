"""Verify that all required Kaggle source files are available."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw" / "kaggle_saas"

EXPECTED_FILES = [
    "ravenstack_accounts.csv",
    "ravenstack_churn_events.csv",
    "ravenstack_feature_usage.csv",
    "ravenstack_subscriptions.csv",
    "ravenstack_support_tickets.csv",
    "README.md",
]


def main() -> None:
    """Check whether every required source file exists."""
    print(f"Source folder: {RAW_DATA_DIR}\n")

    missing_files: list[str] = []

    for filename in EXPECTED_FILES:
        file_path = RAW_DATA_DIR / filename

        if file_path.exists():
            size_kb = file_path.stat().st_size / 1024
            print(f"[FOUND]   {filename:<40} {size_kb:,.1f} KB")
        else:
            print(f"[MISSING] {filename}")
            missing_files.append(filename)

    if missing_files:
        raise FileNotFoundError(
            f"{len(missing_files)} required source file(s) are missing."
        )

    print("\nAll required source files are available.")


if __name__ == "__main__":
    main()
