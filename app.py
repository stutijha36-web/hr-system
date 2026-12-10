from flask import Flask, redirect, url_for, session
from database import close_db, init_db, get_db
import auth, dashboard, admin, attendance, leaves, tasks
import workreports, performance, salary, reports, notifications

app = Flask(__name__)
app.secret_key = "change-this-to-any-long-random-text"   # signs the login session
app.teardown_appcontext(close_db)

for module in (auth, dashboard, admin, attendance, leaves, tasks,
               workreports, performance, salary, reports, notifications):
    app.register_blueprint(module.bp)


@app.context_processor
def inject_unread_count():
    """Makes {{ unread_count }} available in every template (bell icon in the menu)."""
    if "user_id" in session:
        n = get_db().execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
                             (session["user_id"],)).fetchone()[0]
        return {"unread_count": n}
    return {"unread_count": 0}


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard.home"))
    return redirect(url_for("auth.login"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)