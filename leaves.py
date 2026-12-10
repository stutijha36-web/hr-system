from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from database import get_db
from helpers import admin_required, employee_required, parse_date, notify, notify_admins

bp = Blueprint("leaves", __name__)


def balances(db, user_id):
    """For each leave type: allowed days, used (approved) days, days left this year."""
    year = str(date.today().year)
    rows = db.execute(
        "SELECT lt.id, lt.name, lt.days_allowed, "
        "COALESCE((SELECT SUM(days) FROM leave_requests lr WHERE lr.user_id=? AND lr.leave_type_id=lt.id "
        "AND lr.status='Approved' AND substr(lr.start_date, 1, 4)=?), 0) AS used "
        "FROM leave_types lt ORDER BY lt.name", (user_id, year)).fetchall()
    return [{"id": r["id"], "name": r["name"], "allowed": r["days_allowed"], "used": r["used"],
             "left": r["days_allowed"] - r["used"]} for r in rows]


# ---------------- Employee side ----------------
@bp.route("/leaves")
@employee_required
def my_leaves():
    db = get_db()
    uid = session["user_id"]
    history = db.execute("SELECT lr.*, lt.name AS type FROM leave_requests lr "
                         "JOIN leave_types lt ON lt.id = lr.leave_type_id "
                         "WHERE lr.user_id=? ORDER BY lr.id DESC", (uid,)).fetchall()
    return render_template("leaves_employee.html", history=history, balances=balances(db, uid))


@bp.route("/leaves/apply", methods=["GET", "POST"])
@employee_required
def apply_leave():
    db = get_db()
    uid = session["user_id"]
    types = db.execute("SELECT * FROM leave_types ORDER BY name").fetchall()
    form = {}

    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("leave_type_id", "start_date", "end_date", "reason")}
        errors = []
        start, end = parse_date(form["start_date"]), parse_date(form["end_date"])
        left = {b["id"]: b["left"] for b in balances(db, uid)}

        if not form["leave_type_id"].isdigit() or int(form["leave_type_id"]) not in left:
            errors.append("Select a valid leave type.")
        if start is None or end is None:
            errors.append("Enter valid start and end dates.")
        else:
            if start < date.today():
                errors.append("Start date cannot be in the past.")
            if end < start:
                errors.append("End date cannot be before the start date.")
        if len(form["reason"]) < 5:
            errors.append("Please write a reason (at least 5 characters).")

        if not errors:
            days = (end - start).days + 1
            if days > left[int(form["leave_type_id"])]:
                errors.append(f"Not enough balance. You have {left[int(form['leave_type_id'])]} day(s) left for this type.")
            overlap = db.execute("SELECT 1 FROM leave_requests WHERE user_id=? AND status IN ('Pending','Approved') "
                                 "AND start_date<=? AND end_date>=?", (uid, form["end_date"], form["start_date"])).fetchone()
            if overlap:
                errors.append("You already have a leave request in these dates.")

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            db.execute("INSERT INTO leave_requests (user_id, leave_type_id, start_date, end_date, days, reason, applied_on) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (uid, form["leave_type_id"], form["start_date"], form["end_date"], days,
                        form["reason"], date.today().isoformat()))
            notify_admins(db, f"{session['name']} applied for {days} day(s) of leave.")
            db.commit()
            flash("Leave request submitted.", "success")
            return redirect(url_for("leaves.my_leaves"))

    return render_template("leave_apply.html", types=types, form=form, balances=balances(db, uid))


# ---------------- Admin side ----------------
@bp.route("/admin/leaves")
@admin_required
def admin_leaves():
    status = request.args.get("status", "")
    sql = ("SELECT lr.*, u.name, lt.name AS type FROM leave_requests lr "
           "JOIN users u ON u.id = lr.user_id JOIN leave_types lt ON lt.id = lr.leave_type_id")
    params = []
    if status in ("Pending", "Approved", "Rejected"):
        sql += " WHERE lr.status=?"
        params.append(status)
    rows = get_db().execute(sql + " ORDER BY lr.id DESC", params).fetchall()
    return render_template("leaves_admin.html", leaves=rows, status=status)


@bp.route("/admin/leaves/<int:leave_id>/decide", methods=["POST"])
@admin_required
def decide_leave(leave_id):
    db = get_db()
    action = request.form.get("action")
    remark = request.form.get("remark", "").strip()
    leave = db.execute("SELECT * FROM leave_requests WHERE id=?", (leave_id,)).fetchone()

    if leave is None or leave["status"] != "Pending" or action not in ("approve", "reject"):
        flash("This request cannot be changed.", "danger")
    elif action == "approve":
        left = {b["id"]: b["left"] for b in balances(db, leave["user_id"])}[leave["leave_type_id"]]
        if leave["days"] > left:
            flash("Cannot approve: the employee does not have enough leave balance.", "danger")
        else:
            db.execute("UPDATE leave_requests SET status='Approved', admin_remark=? WHERE id=?", (remark, leave_id))
            notify(db, leave["user_id"], f"Your leave ({leave['start_date']} to {leave['end_date']}) was approved.")
            db.commit()
            flash("Leave approved.", "success")
    else:
        db.execute("UPDATE leave_requests SET status='Rejected', admin_remark=? WHERE id=?", (remark, leave_id))
        notify(db, leave["user_id"], f"Your leave ({leave['start_date']} to {leave['end_date']}) was rejected.")
        db.commit()
        flash("Leave rejected.", "success")
    return redirect(url_for("leaves.admin_leaves"))