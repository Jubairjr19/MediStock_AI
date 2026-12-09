"""
modules/package_check.py - friendly message when a required Python package is missing.

It only uses importlib (built into Python), so it works even when pandas or
scikit-learn are not installed yet.
"""

import importlib.util

REQUIRED_PACKAGES = {
    "pandas": "pandas",
    "numpy": "numpy",
    "sklearn": "scikit-learn",
    "matplotlib": "matplotlib",
}


def find_missing_packages():
    missing = []
    for import_name, pip_name in REQUIRED_PACKAGES.items():
        if importlib.util.find_spec(import_name) is None:
            missing.append(pip_name)
    return missing


def stop_if_packages_missing():
    """Show an error in the Streamlit page and stop if something is missing."""
    missing = find_missing_packages()
    if missing:
        import streamlit as st

        st.error(
            "Missing Python package(s): " + ", ".join(missing) + ". "
            "Activate the virtual environment and run:  pip install -r requirements.txt"
        )
        st.stop()
