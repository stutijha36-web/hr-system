from io import BytesIO
from flask import Blueprint, render_template, request, send_file, abort
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from database import get_db
from helpers import admin_required, get_month, attendance_summary
from performance import performance_metrics

bp = Blueprint("reports", __name__, url_prefix="/admin/reports")


# Each report function returns (column headings, list of rows)
def report_employees(db, month):
    rows = db.execute("SELECT u.name, u.email, u.role, COALESCE(d.name,'-'), COALESCE(u.designation,'-'), "
                      "COALESCE(u.phone,'-'), COALESCE(u.join_date,'-') FROM users u "
                      "LEFT JOIN departments d ON d.id = u.department_id ORDER BY u.name").fetchall()
    return ["Name", "Email", "Role", "Department", "Designation", "Phone", "Joined"], [tuple(r) for r in rows]


def report_attendance(db, month):
    rows = []
    for e in db.execute("SELECT id, name FROM users WHERE role='employee' ORDER BY name").fetchall():
        a = attendance_summary(db, e["id"], month)
        rows.append((e["name"], a["working_days"], a["present"], a["late"], a["absent"]))
    return ["Employee", "Working Days", "Present", "Late", "Absent"], rows


def report_leaves(db, month):
    rows = db.execute("SELECT u.name, lt.name, lr.start_date, lr.end_date, lr.days, lr.status FROM leave_requests lr "
                      "JOIN users u ON u.id = lr.user_id JOIN leave_types lt ON lt.id = lr.leave_type_id "
                      "WHERE LEFT(lr.start_date, 7)=? ORDER BY lr.start_date", (month,)).fetchall()
    return ["Employee", "Type", "From", "To", "Days", "Status"], [tuple(r) for r in rows]


def report_tasks(db, month):
    rows = db.execute("SELECT t.title, u.name, t.start_date, t.deadline, t.status, COALESCE(t.completed_on,'-') "
                      "FROM tasks t JOIN users u ON u.id = t.assigned_to "
                      "WHERE LEFT(t.deadline, 7)=? ORDER BY t.deadline", (month,)).fetchall()
    return ["Task", "Employee", "Start", "Deadline", "Status", "Completed On"], [tuple(r) for r in rows]


def report_performance(db, month):
    rows = []
    for e in db.execute("SELECT id, name FROM users WHERE role='employee' ORDER BY name").fetchall():
        m = performance_metrics(db, e["id"], month)
        rows.append((e["name"], m["total"], m["completed"], m["pending"], f"{m['completion_pct']}%",
                     m["reports"], m["rating"] if m["rating"] else "-"))
    return ["Employee", "Tasks", "Completed", "Pending", "Completion", "Reports", "Rating"], rows


def report_salary(db, month):
    rows = db.execute("SELECT u.name, s.working_days, s.present_days, s.basic, s.allowances, s.deductions, "
                      "s.net_salary, s.status FROM salary_slips s JOIN users u ON u.id = s.user_id "
                      "WHERE s.month=? ORDER BY u.name", (month,)).fetchall()
    return ["Employee", "Working Days", "Present", "Basic", "Allowances", "Deductions", "Net Salary", "Status"], \
           [tuple(r) for r in rows]


REPORTS = {
    "employees": ("Employee Report", report_employees),
    "attendance": ("Attendance Report", report_attendance),
    "leaves": ("Leave Report", report_leaves),
    "tasks": ("Task Report", report_tasks),
    "performance": ("Performance Report", report_performance),
    "salary": ("Salary Report", report_salary),
}


def to_excel(title, headers, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = title[:30]
    ws.append(headers)
    for row in rows:
        ws.append(list(row))
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def to_pdf(title, headers, rows):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
    data = [headers] + [["" if c is None else str(c) for c in row] for row in rows]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d6efd")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    doc.build([Paragraph(title, getSampleStyleSheet()["Title"]), Spacer(1, 12), table])
    buffer.seek(0)
    return buffer


@bp.route("/")
@admin_required
def index():
    return render_template("reports_index.html", reports=REPORTS)


@bp.route("/<name>")
@admin_required
def view_report(name):
    if name not in REPORTS:
        abort(404)
    title, func = REPORTS[name]
    month = get_month(request.args.get("month"))
    headers, rows = func(get_db(), month)
    export = request.args.get("export")
    if export == "excel":
        return send_file(to_excel(title, headers, rows), as_attachment=True, download_name=f"{name}_{month}.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if export == "pdf":
        return send_file(to_pdf(f"{title} - {month}", headers, rows), as_attachment=True,
                         download_name=f"{name}_{month}.pdf", mimetype="application/pdf")
    return render_template("report_view.html", name=name, title=title, headers=headers, rows=rows, month=month)