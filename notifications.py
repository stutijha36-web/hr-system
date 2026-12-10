from datetime import date,timedelta
from flask import Blueprint,render_template,session
from database import get_db
from helpers import login_required

bp=Blueprint("notifications",__name__)

@bp.route("/notifications")
@login_required
def list_all():
    db=get_db()
    rows=db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100",(session["user_id"],)).fetchall()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(session["user_id"],))
    db.commit()
    return render_template("notifications.html",notifications=rows)

def get_reminders(db,user_id):
    """Live reminders(not stored): attendance + task deadlines."""
    reminders=[]
    today=date.today()
    if today.weekday()<5:
        checked=db.execute("SELECT 1 FROM attendance WHERE user_id=? AND date=?",(user_id,today.isoformat())).fetchone()
        if not checked:
            reminders.append("Attendance reminder:You have not checked in today")
    limit=(today+timedelta(days=2)).isoformat()
    tasks=db.execute(
        "SELECT title,deadline FROM tasks WHERE assigned_to=? AND status!='Completed' "
        "AND deadline<=? ORDER BY deadline",
        (user_id,limit),
    ).fetchall()

    for t in tasks:
        if t["deadline"]< today.isoformat():
            reminders.append(f"Task deadline: '{t['title']}' is overdue (deadline {t['deadline']}).")
        else:
            reminders.append(f"Task deadline:'{t['title']}' is due on {t['deadline']}.")
    return reminders

