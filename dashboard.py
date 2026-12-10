from datetime import date
from flask import Blueprint, render_template, session
from database import get_db, scalar
from helpers import login_required
from notifications import get_reminders

bp = Blueprint("dashboard", __name__)


@bp.route("/dashboard")
@login_required
def home():
    db = get_db()
    today = date.today().isoformat()

    if session["role"] == "admin":
        stats = {
            "Employees": scalar(db, "SELECT COUNT(*) FROM users WHERE role='employee'"),
            "Departments": scalar(db, "SELECT COUNT(*) FROM departments"),
            "Present Today": scalar(db, "SELECT COUNT(*) FROM attendance WHERE date=?", (today,)),
            "Pending Leaves": scalar(db, "SELECT COUNT(*) FROM leave_requests WHERE status='Pending'"),
            "Open Tasks": scalar(db, "SELECT COUNT(*) FROM tasks WHERE status!='Completed'"),
            "Completed Tasks": scalar(db, "SELECT COUNT(*) FROM tasks WHERE status='Completed'"),
            "Reports Today": scalar(db, "SELECT COUNT(*) FROM work_reports WHERE report_date=?", (today,)),
            "Unpaid Slips": scalar(db, "SELECT COUNT(*) FROM salary_slips WHERE status='Unpaid'"),
        }
        pending_leaves = db.execute(
            "SELECT lr.id, u.name, lr.start_date, lr.end_date, lr.days FROM leave_requests lr "
            "JOIN users u ON u.id = lr.user_id WHERE lr.status='Pending' ORDER BY lr.id DESC LIMIT 5").fetchall()
        return render_template("dashboard_admin.html", stats=stats, pending_leaves=pending_leaves)

    uid = session["user_id"]
    stats = {
        "Pending Tasks": scalar(db, "SELECT COUNT(*) FROM tasks WHERE assigned_to=? AND status='Pending'", (uid,)),
        "In Progress": scalar(db, "SELECT COUNT(*) FROM tasks WHERE assigned_to=? AND status='In Progress'", (uid,)),
        "Completed": scalar(db, "SELECT COUNT(*) FROM tasks WHERE assigned_to=? AND status='Completed'", (uid,)),
        "Pending Leaves": scalar(db, "SELECT COUNT(*) FROM leave_requests WHERE user_id=? AND status='Pending'", (uid,)),
    }
    today_row = db.execute("SELECT * FROM attendance WHERE user_id=? AND date=?", (uid, today)).fetchone()
    latest = db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 5", (uid,)).fetchall()
    return render_template("dashboard_employee.html", stats=stats, today_row=today_row,
                           reminders=get_reminders(db, uid), latest=latest)


@bp.route("/profile")
@login_required
def profile():
    db = get_db()
    user = db.execute("SELECT u.*, d.name AS department FROM users u "
                      "LEFT JOIN departments d ON d.id = u.department_id WHERE u.id=?",
                      (session["user_id"],)).fetchone()
    return render_template("profile.html", user=user)