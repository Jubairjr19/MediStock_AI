"""
check_setup.py - Week 1, Step 1 verification script.

Run it with:   python check_setup.py

It checks three things:
1. The Python version is 3.10 or newer.
2. Every package from requirements.txt can be imported.
3. SQLite (built into Python) can create a table and read it back.
"""

import sys

print("=" * 50)
print("MediStock AI - setup check")
print("=" * 50)

all_ok = True

# ---- 1. Python version -------------------------------------------------
major = sys.version_info.major
minor = sys.version_info.minor
print(f"Python version: {major}.{minor}")
if major == 3 and minor >= 10:
    print("  OK")
else:
    print("  PROBLEM: please use Python 3.10 or newer (3.12 recommended).")
    all_ok = False

# Shows which Python is running. It should be inside the .venv folder.
print(f"Python location: {sys.executable}")
if ".venv" not in sys.executable:
    print("  WARNING: this is not the .venv Python. Activate the virtual environment first.")
    all_ok = False

# ---- 2. Packages -------------------------------------------------------
# Each pair is (name used in "import", name used in "pip install")
packages = [
    ("streamlit", "streamlit"),
    ("pandas", "pandas"),
    ("numpy", "numpy"),
    ("sklearn", "scikit-learn"),
    ("matplotlib", "matplotlib"),
    ("pytest", "pytest"),
]

print("\nPackages:")
for import_name, pip_name in packages:
    try:
        module = __import__(import_name)
        version = getattr(module, "__version__", "unknown")
        print(f"  OK       {pip_name:<14} {version}")
    except ImportError:
        print(f"  MISSING  {pip_name:<14} -> run: pip install -r requirements.txt")
        all_ok = False

# ---- 3. SQLite ---------------------------------------------------------
print("\nSQLite:")
try:
    import sqlite3

    # ":memory:" makes a temporary database in RAM, so no file is created.
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE test_table (name TEXT)")
    connection.execute("INSERT INTO test_table (name) VALUES (?)", ("MediStock",))
    row = connection.execute("SELECT name FROM test_table").fetchone()
    connection.close()
    print(f"  OK       sqlite3 {sqlite3.sqlite_version} (read back: {row[0]})")
except Exception as error:
    print(f"  PROBLEM  sqlite3: {error}")
    all_ok = False

# ---- Result ------------------------------------------------------------
print("\n" + "=" * 50)
if all_ok:
    print("RESULT: setup is complete. Next: streamlit run app.py")
else:
    print("RESULT: fix the problems above, then run this script again.")
print("=" * 50)
