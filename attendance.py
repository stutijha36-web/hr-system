from datetime import date, datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from database import get_db
from helpers import admin_required, employee_required, get_month, attendance_summary, LATE_AFTER

bp = Blueprint("attendance", __name__)


# ---------------- Employee side ----------------
@bp.route("/attendance")
@employee_required
def my_attendance():
    db = get_db()
    uid = session["user_id"]
    month = get_month(request.args.get("month"))
    today_row = db.execute("SELECT * FROM attendance WHERE user_id=? AND date=?",
                           (uid, date.today().isoformat())).fetchone()
    records = db.execute("SELECT * FROM attendance WHERE user_id=? AND strftime('%Y-%m', date)=? ORDER BY date DESC",
                         (uid, month)).fetchall()
    return render_template("attendance_employee.html", today_row=today_row, records=records,
                           summary=attendance_summary(db, uid, month), month=month)


@bp.route("/attendance/checkin", methods=["POST"])
@employee_required
def check_in():
    db = get_db()
    uid = session["user_id"]
    today = date.today().isoformat()
    now = datetime.now().strftime("%H:%M:%S")
    if db.execute("SELECT 1 FROM attendance WHERE user_id=? AND date=?", (uid, today)).fetchone():
        flash("You have already checked in today.", "warning")
    else:
        status = "Late" if now > LATE_AFTER else "Present"     # late-arrival logic
        db.execute("INSERT INTO attendance (user_id, date, check_in, status) VALUES (?, ?, ?, ?)",
                   (uid, today, now, status))
        db.commit()
        flash(f"Checked in at {now} ({status}).", "success")
    return redirect(url_for("attendance.my_attendance"))


@bp.route("/attendance/checkout", methods=["POST"])
@employee_required
def check_out():
    db = get_db()
    uid = session["user_id"]
    today = date.today().isoformat()
    row = db.execute("SELECT * FROM attendance WHERE user_id=? AND date=?", (uid, today)).fetchone()
    if row is None:
        flash("Please check in first.", "danger")
    elif row["check_out"]:
        flash("You have already checked out today.", "warning")
    else:
        now = datetime.now().strftime("%H:%M:%S")
        db.execute("UPDATE attendance SET check_out=? WHERE id=?", (now, row["id"]))
        db.commit()
        flash(f"Checked out at {now}.", "success")
    return redirect(url_for("attendance.my_attendance"))


# ---------------- Admin side ----------------
@bp.route("/admin/attendance")
@admin_required
def admin_attendance():
    db = get_db()
    month = get_month(request.args.get("month"))
    emp_id = request.args.get("employee", "")
    employees = db.execute("SELECT id, name FROM users WHERE role='employee' ORDER BY name").fetchall()

    summary = [{"name": e["name"], **attendance_summary(db, e["id"], month)} for e in employees]

    sql = ("SELECT a.*, u.name FROM attendance a JOIN users u ON u.id = a.user_id "
           "WHERE strftime('%Y-%m', a.date)=?")
    params = [month]
    if emp_id.isdigit():
        sql += " AND a.user_id=?"
        params.append(int(emp_id))
    records = db.execute(sql + " ORDER BY a.date DESC, u.name", params).fetchall()
    return render_template("attendance_admin.html", summary=summary, records=records,
                           employees=employees, month=month, emp_id=emp_id)