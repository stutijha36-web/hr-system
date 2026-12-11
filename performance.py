from datetime import date
from flask import Blueprint,render_template,request,redirect,url_for,flash,session
from database import get_db
from helpers import admin_required,employee_required,get_month,attendance_summary,notify

bp=Blueprint("performance",__name__)

def performance_metrics(db,user_id,month):
    task_stats = db.execute(
        "SELECT COUNT(*) AS total, "
        "COALESCE(SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END), 0) AS done, "
        "COALESCE(SUM(CASE WHEN status='Completed' AND completed_on <= deadline "
        "THEN 1 ELSE 0 END), 0) AS ontime, "
        "AVG(CASE WHEN status='Completed' AND completed_on IS NOT NULL "
        "THEN julianday(completed_on) - julianday(start_date) END) AS avg_days "
        "FROM tasks WHERE assigned_to=? AND substr(deadline, 1, 7)=?",
        (user_id, month),
    ).fetchone()
    reports = db.execute(
        "SELECT COUNT(*) FROM work_reports WHERE user_id=? AND substr(report_date, 1, 7)=?",
        (user_id, month),
    ).fetchone()[0]
    review=db.execute("SELECT * FROM performance_reviews WHERE user_id=? AND month=?",(user_id,month)).fetchone()
    att=attendance_summary(db,user_id,month)
    total, done = task_stats["total"], task_stats["done"]
    return {
        "total": total,
        "completed": done,
        "pending": total - done,
        "on_time": task_stats["ontime"],
        "completion_pct": round(done * 100 / total, 1) if total else 0,
        "avg_days": round(float(task_stats["avg_days"]), 1) if task_stats["avg_days"] is not None else None,
        "reports": reports,
        "present": att["present"],
        "working_days": att["working_days"],
        "rating": review["rating"] if review else None,
        "remarks": review["remarks"] if review else None,
    }

#admin
@bp.route("/admin/performance")
@admin_required
def admin_performance():
    db=get_db()
    month=get_month(request.args.get("month"))
    employees=db.execute("SELECT id,name FROM users WHERE role='employee' ORDER BY name").fetchall()
    rows=[{"id":e["id"],"name":e["name"],**performance_metrics(db,e["id"],month)}for e in employees]
    return render_template("performance_admin.html",rows=rows,month=month)

@bp.route("/admin/performance/<int:user_id>",methods=["GET","POST"])
@admin_required
def performance_detail_admin(user_id):
    db=get_db()
    month=get_month(request.args.get("month")or request.form.get("month"))
    user=db.execute("SELECT * FROM users WHERE id=? AND role='employee'",(user_id,)).fetchone()
    if user is None:
        flash("Employee not found..","danger")
        return redirect(url_for("performance.admin_performance"))

    if request.method=="POST":
        remarks=request.form.get("remarks", "").strip()
        rating=request.form.get("rating", "")
        if not rating.isdigit()or not 1<= int(rating)<=5:
            flash("Rating must be a number between 1 to 5","danger")
        else:
            db.execute(
                "INSERT INTO performance_reviews "
                "(user_id, month, rating, remarks, reviewed_on) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(user_id, month) DO UPDATE SET "
                "rating=excluded.rating, remarks=excluded.remarks, "
                "reviewed_on=excluded.reviewed_on",
                (user_id, month, int(rating), remarks, date.today().isoformat()),
            )

            notify(db,user_id,f"Your performance rating for {month} is {rating}/5")
            db.commit()
            flash("Rating saved", "success")
            return redirect(url_for(
                "performance.performance_detail_admin",
                user_id=user_id,
                month=month,
            ))

    reports = db.execute(
        "SELECT * FROM work_reports "
        "WHERE user_id=? AND substr(report_date, 1, 7)=? "
        "ORDER BY report_date DESC",
        (user_id, month),
    ).fetchall()
    return render_template(
        "performance_detail.html",
        is_admin=True,
        person=user,
        month=month,
        m=performance_metrics(db, user_id, month),
        reports=reports,
    )


#employee
@bp.route("/performance")
@employee_required
def my_performance():
    db=get_db()
    uid=session["user_id"]
    month=get_month(request.args.get("month"))
    user=db.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    reports=db.execute(
        "SELECT * FROM work_reports WHERE user_id=? AND substr(report_date, 1, 7)=? "
        "ORDER BY report_date DESC",
        (uid, month),
    ).fetchall()

    return render_template("performance_detail.html",is_admin=False,person=user,month=month,m=performance_metrics(db,uid,month),reports=reports)