"""
modules/common.py - small helper functions used by many other files.

Keeping them in one place means every module checks dates and numbers
in exactly the same way (one consistent date format: YYYY-MM-DD).
"""

from datetime import date, datetime

DATE_FORMAT = "%Y-%m-%d"  # e.g. 2026-12-05


def get_today():
    """Return today's date. (One function, so the whole app agrees on 'today'.)"""
    return date.today()


def parse_date(value):
    """Turn text like '2026-12-05' into a date object.

    Returns None if the text is empty or not a real date in YYYY-MM-DD format.
    A date object passed in is returned unchanged.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if text == "" or text.lower() == "nan":
        return None
    try:
        return datetime.strptime(text, DATE_FORMAT).date()
    except ValueError:
        return None


def date_to_text(value):
    """Turn a date object into 'YYYY-MM-DD' text for saving in SQLite."""
    return value.strftime(DATE_FORMAT)


def parse_whole_number(value):
    """Turn a value into a whole number (int).

    Returns None if it is empty, not a number, or has a decimal part
    (for example 2.5 units is not a valid quantity).
    """
    if value is None:
        return None
    text = str(value).strip()
    if text == "" or text.lower() == "nan":
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if number != int(number):
        return None
    return int(number)


def is_blank(value):
    """True if a value is missing or only spaces."""
    if value is None:
        return True
    text = str(value).strip()
    return text == "" or text.lower() == "nan"
