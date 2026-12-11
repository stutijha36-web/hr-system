import os
import sqlite3
from flask import g
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.environ.get(
    "DB_PATH",
    os.path.join(BASE_DIR, "hr.db")
)


def get_db():
    """Open one database connection per request and reuse it."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row           
        g.db.execute("PRAGMA foreign_keys = ON")  # enforce links between tables
    return g.db


def close_db(error=None):
    """Called automatically at the end of every request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def scalar(db, sql, params=()):
    """Run a query that returns one number (like COUNT) and give that number."""
    return db.execute(sql, params).fetchone()[0]


def migrate_legacy_schema(db):
    """Repair columns and foreign keys from older versions of the database."""
    user_columns = {row[1] for row in db.execute("PRAGMA table_info(users)")}
    user_foreign_keys = db.execute("PRAGMA foreign_key_list(users)").fetchall()
    if "department_id" not in user_columns or not any(
        fk[2] == "departments" and fk[3] == "department_id"
        for fk in user_foreign_keys
    ):
        legacy_department_column = next(
            (column for column in ("department_id", "deapartment_id") if column in user_columns),
            None,
        )
        department_value = (
            f"(SELECT d.id FROM departments d WHERE d.id = u.{legacy_department_column})"
            if legacy_department_column
            else "NULL"
        )
        db.commit()
        db.execute("PRAGMA foreign_keys = OFF")
        try:
            db.execute("BEGIN")
            db.execute(
                "CREATE TABLE users_new ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL, "
                "email TEXT NOT NULL UNIQUE, "
                "password_hash TEXT NOT NULL, "
                "role TEXT NOT NULL CHECK(role IN ('admin','employee')), "
                "department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL, "
                "designation TEXT, phone TEXT, join_date TEXT)"
            )
            db.execute(
                "INSERT INTO users_new "
                "(id, name, email, password_hash, role, department_id, designation, phone, join_date) "
                "SELECT u.id, u.name, u.email, u.password_hash, u.role, "
                f"{department_value}, u.designation, u.phone, u.join_date FROM users u"
            )
            db.execute("DROP TABLE users")
            db.execute("ALTER TABLE users_new RENAME TO users")
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.execute("PRAGMA foreign_keys = ON")

    salary_columns = {row[1] for row in db.execute("PRAGMA table_info(salaries)")}
    if "allowances" not in salary_columns and "allowance" in salary_columns:
        db.execute("ALTER TABLE salaries RENAME COLUMN allowance TO allowances")


def init_db():
    """Create the tables and add starter data (admin login, departments, leave types)."""
    db = sqlite3.connect(DB_PATH)
    db.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        db.executescript(f.read())

    for name in ("HR", "IT", "Sales"):
        db.execute("INSERT OR IGNORE INTO departments (name) VALUES (?)", (name,))
    migrate_legacy_schema(db)

    for name, days in (("Casual Leave", 12), ("Sick Leave", 10), ("Earned Leave", 15)):
        db.execute("INSERT OR IGNORE INTO leave_types (name, days_allowed) VALUES (?, ?)", (name, days))

    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.execute(
            "INSERT INTO users (name, email, password_hash, role, designation, join_date) "
            "VALUES (?, ?, ?, 'admin', 'HR Manager', date('now'))",
            ("Admin", "admin@company.com", generate_password_hash("admin123")),
        )
        it_id = db.execute("SELECT id FROM departments WHERE name='IT'").fetchone()[0]
        cur = db.execute(
            "INSERT INTO users (name, email, password_hash, role, department_id, designation, phone, join_date) "
            "VALUES (?, ?, ?, 'employee', ?, 'Software Developer', '9876543210', date('now'))",
            ("Demo Employee", "employee@company.com", generate_password_hash("emp123"), it_id),
        )
        db.execute("INSERT INTO salaries (user_id, basic, allowances, deductions) VALUES (?, 30000, 5000, 1500)",
                   (cur.lastrowid,))
    db.commit()
    db.close()