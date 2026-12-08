"""Find the application deadline in a pasted job circular.

Handles English and Bangla wording ("Deadline: 06 Jan 2027", "Apply before
January 6, 2027", "Last date of application: 06/01/2027", "আবেদনের শেষ তারিখ:
০৬ জানুয়ারি ২০২৭").
"""
import re
from datetime import date, datetime

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
BN_MONTHS = {"জানুয়ারি": "Jan", "জানুয়ারী": "Jan", "ফেব্রুয়ারি": "Feb", "ফেব্রুয়ারী": "Feb", "মার্চ": "Mar",
             "এপ্রিল": "Apr", "মে": "May", "জুন": "Jun", "জুলাই": "Jul", "আগস্ট": "Aug", "সেপ্টেম্বর": "Sep",
             "অক্টোবর": "Oct", "নভেম্বর": "Nov", "ডিসেম্বর": "Dec"}

CUE = re.compile(r"(deadline|last date|closing date|apply (?:before|by)|application (?:ends|closes)|"
                 r"valid (?:till|until)|শেষ তারিখ|আবেদনের সময়সীমা|সময়সীমা)", re.I)

MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
PATTERNS = [
    (re.compile(rf"(\d{{1,2}})(?:st|nd|rd|th)?[\s\-]+{MON}[\s,\-]+(\d{{4}})", re.I), "dmy_name"),
    (re.compile(rf"{MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})", re.I), "mdy_name"),
    (re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})"), "iso"),
    (re.compile(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})"), "dmy_num"),  # Bangladesh writes day first
]


def _parse(text):
    for rx, kind in PATTERNS:
        m = rx.search(text)
        if not m:
            continue
        try:
            if kind == "dmy_name":
                return datetime.strptime(f"{m[1]} {m[2][:3]} {m[3]}", "%d %b %Y").date()
            if kind == "mdy_name":
                return datetime.strptime(f"{m[2]} {m[1][:3]} {m[3]}", "%d %b %Y").date()
            if kind == "iso":
                return date(int(m[1]), int(m[2]), int(m[3]))
            return date(int(m[3]), int(m[2]), int(m[1]))
        except ValueError:
            continue
    return None


def find_deadline(text: str):
    """Return the deadline as a date, or None if the circular doesn't state one."""
    t = (text or "").translate(BN_DIGITS)
    for bn, en in BN_MONTHS.items():
        t = t.replace(bn, en)
    for m in CUE.finditer(t):
        d = _parse(t[m.end(): m.end() + 60])
        if d:
            return d
    return None


def days_left(d, today=None):
    return (d - (today or date.today())).days if d else None


def label(d, today=None):
    n = days_left(d, today)
    if n is None:
        return "No deadline found in the text"
    if n < 0:
        return f"⛔ Closed on {d:%d %b %Y}"
    if n == 0:
        return f"⚠️ Deadline is TODAY ({d:%d %b %Y})"
    return f"{'⚠️' if n <= 3 else '⏰'} Deadline {d:%d %b %Y} · {n} day{'s' if n != 1 else ''} left"
