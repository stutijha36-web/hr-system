from datetime import date
from flask import Blueprint,render_template,request,redirect,url_for,flash,session
from database import get_db
from helpers import admin_required,employee_required,parse_date,notify,get_month


bp=Blueprint("workreport",__name__)

@bp.route("/work-report",methods=["GET","POST"])
@employee_required
def my_reports():
    db=get_db()
    uid=session["user_id"]
    form={"report_date":date.today().isoformat()}

    if request.method=="POST":
        form={k:request.form.get(k,"").strip()for k in ("report_date","description","completed_tasks","pending_work","hours_worked")}
        errors=[]
        report_date=parse_date(form["report_date"])
        if report_date is None:
            errors.append("Enter a valid date!!")
        elif report_date>date.today():
            errors.append("You can't submit a report for future date")
        elif db.execute("SELECT 1 FROM work_reports WHERE user_id=? AND report_date=?",(uid,form["report_date"])).fetchone():
            errors.append("You already submitted report for that date.")
        if len(form["description"])<10:
            errors.append("Work description must have atleast 10 characters")
        try:
            hours=float(form["hours_worked"])
            if not 0< hours<=24:
                raise ValueError
        except ValueError:
            errors.append("Work time must be a number between 0 and 24 hours")

        if errors:
            for e in errors:
                flash(e,"danger")
        else:
            db.execute("INSERT INTO work_reports(user_id,report_date,description,completed_tasks,pending_work,hours_worked)" "VALUES(?,?,?,?,?,?)",(uid,form["report_date"],form["description"],form["completed_tasks"],form["pending_work"],hours))
            db.commit()
            flash("Work report submitted","success")
            return redirect(url_for("workreport.my_reports"))


    reports=db.execute("SELECT * FROM work_reports WHERE user_id=? ORDER BY report_date DESC",(uid,)).fetchall()
    return render_template("work_reports_employee.html",reports=reports,form=form,today=date.today().isoformat())



#admin
@bp.route("/admin/work-reports")
@admin_required
def admin_reports():
    db=get_db()
    month=get_month(request.args.get("month"))
    emp_id=request.args.get("employee","")
    sql = (
        "SELECT w.*, u.name FROM work_reports w JOIN users u ON u.id=w.user_id "
        "WHERE substr(w.report_date, 1, 7)=?"
    )
    params=[month]
    if emp_id.isdigit():
        sql+=" AND w.user_id=?"
        params.append(int(emp_id))
    rows=db.execute(sql+" ORDER BY w.report_date DESC",params).fetchall()
    employees=db.execute("SELECT id,name FROM users WHERE role='employee' ORDER BY name").fetchall()
    return render_template("work_reports_admin.html",reports=rows,employees=employees,month=month,emp_id=emp_id)


@bp.route("/admin/work-reports/<int:report_id>",methods=["GET","POST"])
@admin_required
def review_report(report_id):
    db=get_db
    report=db.execute("SELECT w.*,u.name FROM work_reports w JOIN users u ON u.id=w.user_id WHERE w.id=?",(report_id,)).fetchone()
    if report is None:
        flash("Report not found","danger")
        return redirect(url_for("workreports.admin_reports"))
    if request.method=="POST":
        comment=request.form.get("comment","").strip()
        if not comment:
            flash("Write a comment first","danger")
        else:
            db.execute("UPDATE work_reports SET admin_comment=? WHERE id=?",(comment,report_id))
            notify(db,report["user_id"],f"Your work report of{report['report-date']} was reviewed")
            db.commit()
            flash("Review saved","success")
            return redirect(url_for("workreports.review_reports",report_id=report_id))
        return render_template("work_report_view.html",report=report)