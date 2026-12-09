"""
data/generate_sample_data.py - create the FICTIONAL sample CSV files.

Run from the project folder:
    python data/generate_sample_data.py             (history ends yesterday)
    python data/generate_sample_data.py 2026-12-04  (history ends on this date)

It writes three files into the data folder:
    sample_medicines.csv, sample_sales.csv, sample_batches.csv

The data is invented for demonstration only. It is NOT real pharmacy data.
The same end date always gives exactly the same files (fixed random seed).

You do not have to run this by hand: the "Load sample data" button in the app
(page 7 - Data and Export) runs the same code and fills the database.
"""

import sys
from datetime import timedelta
from pathlib import Path

# Let Python find the project's own folders (database, modules, ml)
# when this script is run directly from the command line.
PROJECT_FOLDER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_FOLDER))

from modules.common import parse_date  # noqa: E402
from modules.sample_data import generate_sample_files  # noqa: E402


def main():
    today = None
    if len(sys.argv) > 1:
        end_date = parse_date(sys.argv[1])
        if end_date is None:
            print("Please give the end date as YYYY-MM-DD, for example 2026-12-04")
            return
        today = end_date + timedelta(days=1)

    medicines, sales, batches = generate_sample_files(today)
    print("FICTIONAL sample data created (not real pharmacy data):")
    print(f"  sample_medicines.csv : {len(medicines)} medicines")
    print(f"  sample_sales.csv     : {len(sales)} daily sales rows "
          f"({sales['sale_date'].min()} to {sales['sale_date'].max()})")
    print(f"  sample_batches.csv   : {len(batches)} batches")


if __name__ == "__main__":
    main()
