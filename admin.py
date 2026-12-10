import re
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash
from database import get_db
from helpers import admin_required, parse_date, valid_email

bp = Blueprint("admin", __name__, url_prefix="/admin")


# ---------------- Departments ----------------
@bp.route("/departments", methods=["GET", "POST"])
@admin_required
def departments():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if len(name) < 2:
            flash("Department name must have at least 2 characters.", "danger")
        elif db.execute("SELECT 1 FROM departments WHERE LOWER(name)=LOWER(?)", (name,)).fetchone():
            flash("This department already exists.", "danger")
        else:
            db.execute("INSERT INTO departments (name) VALUES (?)", (name,))
            db.commit()
            flash("Department added.", "success")
        return redirect(url_for("admin.departments"))

    rows = db.execute("SELECT d.id, d.name, COUNT(u.id) AS total FROM departments d "
                      "LEFT JOIN users u ON u.department_id = d.id GROUP BY d.id ORDER BY d.name").fetchall()
    return render_template("departments.html", departments=rows)


@bp.route("/departments/<int:dept_id>/delete", methods=["POST"])
@admin_required
def delete_department(dept_id):
    db = get_db()
    used = db.execute("SELECT COUNT(*) FROM users WHERE department_id=?", (dept_id,)).fetchone()[0]
    if used:
        flash("Cannot delete: employees still belong to this department.", "danger")
    else:
        db.execute("DELETE FROM departments WHERE id=?", (dept_id,))
        db.commit()
        flash("Department deleted.", "success")
    return redirect(url_for("admin.departments"))


# ---------------- Employees ----------------
def read_employee_form(db, editing_id=None):
    """Read + validate the employee form. Returns (data, password, errors)."""
    f = request.form
    data = {k: f.get(k, "").strip() for k in
            ("name", "email", "role", "department_id", "designation", "phone", "join_date")}
    data["email"] = data["email"].lower()
    password = f.get("password", "")
    errors = []

    if len(data["name"]) < 2:
        errors.append("Name must have at least 2 characters.")
    if not valid_email(data["email"]):
        errors.append("Enter a valid email address.")
    elif db.execute("SELECT 1 FROM users WHERE email=? AND id != ?", (data["email"], editing_id or 0)).fetchone():
        errors.append("This email is already used by another user.")
    if data["role"] not in ("admin", "employee"):
        errors.append("Choose a valid role.")
    if not db.execute("SELECT 1 FROM departments WHERE id=?", (data["department_id"],)).fetchone():
        errors.append("Choose a department.")
    if not data["designation"]:
        errors.append("Designation is required.")
    if data["phone"] and not re.fullmatch(r"\d{10}", data["phone"]):
        errors.append("Phone number must be exactly 10 digits.")
    if parse_date(data["join_date"]) is None:
        errors.append("Enter a valid joining date.")
    if (editing_id is None or password) and len(password) < 6:
        errors.append("Password must have at least 6 characters.")
    if editing_id == session["user_id"] and data["role"] != "admin":
        errors.append("You cannot remove your own admin role.")
    return data, password, errors


@bp.route("/employees")
@admin_required
def employees():
    rows = get_db().execute(
        "SELECT u.*, d.name AS department FROM users u "
        "LEFT JOIN departments d ON d.id = u.department_id ORDER BY u.name").fetchall()
    return render_template("employees.html", employees=rows)


@bp.route("/employees/add", methods=["GET", "POST"])
@admin_required
def add_employee():
    db = get_db()
    depts = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    if request.method == "POST":
        data, password, errors = read_employee_form(db)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("employee_form.html", emp=data, departments=depts, editing=False)
        db.execute("INSERT INTO users (name, email, password_hash, role, department_id, designation, phone, join_date) "
                   "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (data["name"], data["email"], generate_password_hash(password), data["role"],
                    data["department_id"], data["designation"], data["phone"], data["join_date"]))
        db.commit()
        flash("Employee added.", "success")
        return redirect(url_for("admin.employees"))
    return render_template("employee_form.html", emp={}, departments=depts, editing=False)


@bp.route("/employees/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_employee(user_id):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if user is None:
        flash("Employee not found.", "danger")
        return redirect(url_for("admin.employees"))
    depts = db.execute("SELECT * FROM departments ORDER BY name").fetchall()

    if request.method == "POST":
        data, password, errors = read_employee_form(db, editing_id=user_id)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("employee_form.html", emp=data, departments=depts, editing=True, user_id=user_id)
        db.execute("UPDATE users SET name=?, email=?, role=?, department_id=?, designation=?, phone=?, join_date=? "
                   "WHERE id=?", (data["name"], data["email"], data["role"], data["department_id"],
                                  data["designation"], data["phone"], data["join_date"], user_id))
        if password:
            db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(password), user_id))
        db.commit()
        flash("Employee updated.", "success")
        return redirect(url_for("admin.employees"))
    return render_template("employee_form.html", emp=user, departments=depts, editing=True, user_id=user_id)


@bp.route("/employees/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_employee(user_id):
    if user_id == session["user_id"]:
        flash("You cannot delete your own account.", "danger")
    else:
        db = get_db()
        db.execute("DELETE FROM users WHERE id=?", (user_id,))   # related records are removed automatically
        db.commit()
        flash("Employee deleted.", "success")
    return redirect(url_for("admin.employees"))