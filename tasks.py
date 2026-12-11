from datetime import date
from flask import Blueprint,render_template,request,redirect,url_for,flash,session
from database import get_db
from helpers import admin_required,parse_date,notify_admins,notify,employee_required

bp= Blueprint("tasks",__name__)

@bp.route("/admin/tasks")
@admin_required
def admin_tasks():
    db=get_db()
    status=request.args.get("status","")
    emp_id=request.args.get("employee","")
    sql="SELECT t.*, u.name FROM tasks t JOIN users u ON u.id=t.assigned_to WHERE 1=1"
    params=[]
    status_filter = "In Progess" if status == "In Progress" else status
    if status_filter in ("Pending", "In Progess", "Completed"):
        sql+=" AND t.status=?"
        params.append(status_filter)
    if emp_id.isdigit():
        sql+=" AND t.assigned_to=?"
        params.append(emp_id)
    tasks=db.execute(sql+" ORDER BY t.deadline",params).fetchall()
    employees=db.execute("SELECT id,name FROM users WHERE role='employee' ORDER BY name").fetchall()

    progress=db.execute(
        "SELECT u.name, COUNT(t.id) AS total, "
        "COALESCE(SUM(CASE WHEN t.status='Completed' THEN 1 ELSE 0 END), 0) AS done "
        "FROM users u LEFT JOIN tasks t ON t.assigned_to=u.id "
        "WHERE u.role='employee' GROUP BY u.id ORDER BY u.name"
    ).fetchall()

    return render_template("tasks_admin.html",tasks=tasks,employees=employees,progress=progress,status=status,emp_id=emp_id,today=date.today().isoformat())

@bp.route("/admin/tasks/add",methods=["GET","POST"])
@admin_required
def add_task():
    db=get_db()
    employees=db.execute("SELECT id,name FROM users WHERE role='employee' ORDER BY name").fetchall()
    form={}
    if request.method=="POST":
        form={k:request.form.get(k,"").strip()for k in ("assigned_to","title","description","start_date","deadline")}
        errors=[]
        if not form["assigned_to"].isdigit()or not db.execute("SELECT 1 FROM users WHERE id=? AND role='employee'",(form["assigned_to"],)).fetchone():
            errors.append("Select an employee")
        if len(form["title"])<3:
            errors.append("Task title must have alteast 3 characters")
        start,deadline=parse_date(form["start_date"]),parse_date(form["deadline"])
        if start is None or deadline is None:
            errors.append("Enter a valid start and deadline date!!")
        if start is not None and deadline is not None and deadline<start:
            errors.append("Deadline can't be before the start date")

        if errors:
            for i in errors:
                flash(i,"danger")
        else:
            db.execute("INSERT INTO tasks(title,description,assigned_to,start_date,deadline,created_on)" "VALUES(?,?,?,?,?,?)",(form["title"],form["description"],form["assigned_to"],form["start_date"],form["deadline"],date.today().isoformat()))
            notify(db,int(form["assigned_to"]),f"New task assigned:{form['title']}(deadline{form["deadline"]}).")
            db.commit()
            flash("Task assigned","success")
            return redirect(url_for("tasks.admin_tasks"))
    return render_template("task_form.html",employees=employees,form=form)



@bp.route("/admin/tasks/<int:task_id>/delete",methods=["POST"])
@admin_required
def delete_task(task_id):
    db=get_db()
    db.execute("DELETE FROM tasks WHERE id=?",(task_id,))
    db.commit()
    flash("Task deleted","success")
    return redirect(url_for("tasks.admin_tasks"))


#employee
@bp.route("/tasks")
@employee_required
def my_tasks():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM tasks WHERE assigned_to=? "
        "ORDER BY CASE status WHEN 'Completed' THEN 1 ELSE 0 END, deadline",
        (session["user_id"],),
    ).fetchall()
    return render_template("tasks_employee.html",tasks=rows,today=date.today().isoformat())


@bp.route("/tasks/<int:task_id>/status", methods=["POST"])
@employee_required
def update_status(task_id):
    db=get_db()
    new_status=request.form.get("status")
    task=db.execute("SELECT * FROM tasks WHERE id=? AND assigned_to=?",(task_id,session["user_id"])).fetchone()
    if task is None or new_status not in("Pending","In Progess","Completed"):
        flash("Invalid request","danger")
    else:
        completed_on=date.today().isoformat() if new_status=="Completed" else None
        db.execute("UPDATE tasks SET status=?,completed_on=? WHERE id=?",(new_status,completed_on,task_id))
        if new_status=="Completed":
            notify_admins(db,f"{session['name']} completed the task:{task['title']}.")
        db.commit()
        flash("Task status updated","success")
    return redirect(url_for("tasks.my_tasks"))