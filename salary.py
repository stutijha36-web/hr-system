from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from database import get_db
from helpers import admin_required, employee_required, login_required, parse_amount, get_month
from helpers import attendance_summary, notify

bp = Blueprint("salary", __name__)


# ---------------- Admin side ----------------
@bp.route("/admin/salary")
@admin_required
def admin_salary():
    db = get_db()
    month = get_month(request.args.get("month"))
    details = db.execute("SELECT u.id, u.name, s.basic, s.allowances, s.deductions FROM users u "
                         "LEFT JOIN salaries s ON s.user_id = u.id WHERE u.role='employee' ORDER BY u.name").fetchall()
    slips = db.execute("SELECT s.*, u.name FROM salary_slips s JOIN users u ON u.id = s.user_id "
                       "WHERE s.month=? ORDER BY u.name", (month,)).fetchall()
    return render_template("salary_admin.html", details=details, slips=slips, month=month)


@bp.route("/admin/salary/<int:user_id>", methods=["GET", "POST"])
@admin_required
def edit_salary(user_id):
    db = get_db()
    user = db.execute("SELECT id, name FROM users WHERE id=? AND role='employee'", (user_id,)).fetchone()
    if user is None:
        flash("Employee not found.", "danger")
        return redirect(url_for("salary.admin_salary"))
    current = db.execute("SELECT * FROM salaries WHERE user_id=?", (user_id,)).fetchone()

    if request.method == "POST":
        basic = parse_amount(request.form.get("basic"))
        allowances = parse_amount(request.form.get("allowances") or "0")
        deductions = parse_amount(request.form.get("deductions") or "0")
        if basic is None or basic <= 0 or allowances is None or deductions is None:
            flash("Enter valid positive amounts (basic salary must be above 0).", "danger")
        else:
            db.execute("INSERT INTO salaries (user_id, basic, allowances, deductions) VALUES (?, ?, ?, ?) "
                       "ON CONFLICT(user_id) DO UPDATE SET basic=excluded.basic, "
                       "allowances=excluded.allowances, deductions=excluded.deductions",
                       (user_id, basic, allowances, deductions))
            db.commit()
            flash("Salary details saved.", "success")
            return redirect(url_for("salary.admin_salary"))
    return render_template("salary_form.html", person=user, current=current)


@bp.route("/admin/salary/generate", methods=["POST"])
@admin_required
def generate_slips():
    db = get_db()
    month = get_month(request.form.get("month"))
    created = updated = 0
    for s in db.execute("SELECT u.id, s.basic, s.allowances, s.deductions FROM users u "
                        "JOIN salaries s ON s.user_id = u.id WHERE u.role='employee'").fetchall():
        att = attendance_summary(db, s["id"], month, full_month=True)
        working = att["working_days"]
        present = min(att["present"], working)
        # --- the salary formula ---
        per_day = s["basic"] / working
        net = round(per_day * present + s["allowances"] - s["deductions"], 2)

        existing = db.execute("SELECT id, status FROM salary_slips WHERE user_id=? AND month=?",
                              (s["id"], month)).fetchone()
        if existing is None:
            db.execute("INSERT INTO salary_slips (user_id, month, working_days, present_days, basic, allowances, "
                       "deductions, net_salary, generated_on) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (s["id"], month, working, present, s["basic"], s["allowances"], s["deductions"],
                        net, date.today().isoformat()))
            notify(db, s["id"], f"Your salary slip for {month} is ready.")
            created += 1
        elif existing["status"] == "Unpaid":          # paid slips are never changed
            db.execute("UPDATE salary_slips SET working_days=?, present_days=?, basic=?, allowances=?, "
                       "deductions=?, net_salary=?, generated_on=? WHERE id=?",
                       (working, present, s["basic"], s["allowances"], s["deductions"], net,
                        date.today().isoformat(), existing["id"]))
            updated += 1
    db.commit()
    flash(f"Salary slips for {month}: {created} created, {updated} updated.", "success")
    return redirect(url_for("salary.admin_salary", month=month))


@bp.route("/admin/salary/slips/<int:slip_id>/status", methods=["POST"])
@admin_required
def set_slip_status(slip_id):
    db = get_db()
    status = request.form.get("status")
    slip = db.execute("SELECT * FROM salary_slips WHERE id=?", (slip_id,)).fetchone()
    if slip is None or status not in ("Paid", "Unpaid"):
        flash("Invalid request.", "danger")
        return redirect(url_for("salary.admin_salary"))
    db.execute("UPDATE salary_slips SET status=? WHERE id=?", (status, slip_id))
    db.commit()
    flash(f"Slip marked as {status}.", "success")
    return redirect(url_for("salary.admin_salary", month=slip["month"]))


# ---------------- Employee side (and slip view for both) ----------------
@bp.route("/salary")
@employee_required
def my_salary():
    slips = get_db().execute("SELECT * FROM salary_slips WHERE user_id=? ORDER BY month DESC",
                             (session["user_id"],)).fetchall()
    return render_template("salary_employee.html", slips=slips)


@bp.route("/salary/slip/<int:slip_id>")
@login_required
def view_slip(slip_id):
    db = get_db()
    slip = db.execute("SELECT s.*, u.name, u.designation, d.name AS department FROM salary_slips s "
                      "JOIN users u ON u.id = s.user_id LEFT JOIN departments d ON d.id = u.department_id "
                      "WHERE s.id=?", (slip_id,)).fetchone()
    # employees may only open their own slip; admin may open any
    if slip is None or (session["role"] != "admin" and slip["user_id"] != session["user_id"]):
        flash("Salary slip not found.", "danger")
        return redirect(url_for("dashboard.home"))
    return render_template("salary_slip.html", slip=slip)