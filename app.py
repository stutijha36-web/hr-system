
from flask import Flask, redirect, url_for, session
from database import close_db, init_db, get_db

import auth
import dashboard
import admin
import attendance
import leaves
import tasks
import workreports
import performance
import salary
import reports
import notifications

app = Flask(__name__)

app.secret_key = "change-this-to-any-long-random-text"

app.teardown_appcontext(close_db)

# Register all blueprints
for module in (
    auth, dashboard, admin, attendance, leaves, tasks,
    workreports, performance, salary, reports, notifications
):
    app.register_blueprint(module.bp)


@app.context_processor
def inject_unread_count():

    if "user_id" in session:
        n = get_db().execute(
            "SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
            (session["user_id"],)
        ).fetchone()[0]

        return {"unread_count": n}

    return {"unread_count": 0}


@app.route("/")
def index():

    if "user_id" in session:
        return redirect(url_for("dashboard.home"))

    return redirect(url_for("auth.login"))



with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(debug=True)
