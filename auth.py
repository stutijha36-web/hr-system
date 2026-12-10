from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from database import get_db

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:                       # validation
            flash("Email and password are both required.", "danger")
            return render_template("login.html")

        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        # check_password_hash compares the typed password with the stored hash
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]                     # remember who is logged in
        session["role"] = user["role"]
        session["name"] = user["name"]
        return redirect(url_for("dashboard.home"))

    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))