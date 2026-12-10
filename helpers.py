import re
import calendar
from datetime import date, datetime
from functools import wraps
from flask import session, redirect, url_for, flash
from database import get_db

LATE_AFTER = "09:30:00"  



def role_required(role="any"):
    """Decorator: only logged-in users (of the given role) may open the page."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")
            user = None
            if user_id:
                user = get_db().execute("SELECT id, role FROM users WHERE id=?", (user_id,)).fetchone()
            if user is None:
                session.clear()
                flash("Please log in first.", "warning")
                return redirect(url_for("auth.login"))
            session["role"] = user["role"]          # always use the role stored in the database
            if role != "any" and user["role"] != role:
                flash("You do not have permission to open that page.", "danger")
                return redirect(url_for("dashboard.home"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


login_required = role_required("any")
admin_required = role_required("admin")
employee_required = role_required("employee")



def notify(db, user_id, message):
    db.execute("INSERT INTO notifications (user_id, message, created_on) VALUES (?, ?, ?)",
               (user_id, message, datetime.now().strftime("%Y-%m-%d %H:%M")))


def notify_admins(db, message):
    for admin in db.execute("SELECT id FROM users WHERE role='admin'").fetchall():
        notify(db, admin["id"], message)



def valid_email(text):
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text or "") is not None


def parse_date(text):
    """'2026-11-27' -> date object, or None if it is not a real date."""
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def parse_amount(text):
    """Text -> number >= 0, or None if invalid."""
    try:
        value = float(text)
    except (ValueError, TypeError):
        return None
    return value if value >= 0 else None


def get_month(value):
    """Accept 'YYYY-MM' from the URL, otherwise use the current month."""
    if value and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", value):
        return value
    return date.today().strftime("%Y-%m")

def weekdays_in_month(month, until=None):
    """Count Monday-Friday days in a month (optionally only up to the date 'until')."""
    year, mon = map(int, month.split("-"))
    count = 0
    for day_no in range(1, calendar.monthrange(year, mon)[1] + 1):
        day = date(year, mon, day_no)
        if until and day > until:
            break
        if day.weekday() < 5:
            count += 1
    return count


def attendance_summary(db, user_id, month, full_month=False):
    row = db.execute(
        "SELECT COUNT(*) AS present, COALESCE(SUM(status='Late'), 0) AS late "
        "FROM attendance WHERE user_id=? AND strftime('%Y-%m', date)=?", (user_id, month)).fetchone()
    working = weekdays_in_month(month, None if full_month else date.today())
    return {"working_days": working, "present": row["present"], "late": row["late"],
            "absent": max(working - row["present"], 0)}