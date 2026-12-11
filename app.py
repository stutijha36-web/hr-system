
import os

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

# Use an environment variable for the production secret key.
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "hr-system-development-secret-change-this"
)

# Close database connection after every request.
app.teardown_appcontext(close_db)


# Register all application blueprints.
modules = (
    auth,
    dashboard,
    admin,
    attendance,
    leaves,
    tasks,
    workreports,
    performance,
    salary,
    reports,
    notifications
)

for module in modules:
    app.register_blueprint(module.bp)


# Make unread notification count available in templates.
@app.context_processor
def inject_unread_count():

    if "user_id" in session:
        try:
            result = get_db().execute(
                """
                SELECT COUNT(*)
                FROM notifications
                WHERE user_id = ? AND is_read = 0
                """,
                (session["user_id"],)
            ).fetchone()

            return {"unread_count": result[0]}

        except Exception as error:
            app.logger.exception(
                "Unable to fetch unread notifications: %s", error
            )

    return {"unread_count": 0}


# Homepage.
@app.route("/")
def index():

    if "user_id" in session:
        return redirect(url_for("dashboard.home"))

    return redirect(url_for("auth.login"))



with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(debug=True)
