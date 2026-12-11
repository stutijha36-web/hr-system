
import os
import sqlite3

from flask import g
from werkzeug.security import generate_password_hash



BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.environ.get(
    "DB_PATH",
    os.path.join(BASE_DIR, "hr.db")
)

SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")




def get_db():
    """Open one database connection per Flask request."""

    if "db" not in g:

        g.db = sqlite3.connect(DB_PATH)

        g.db.row_factory = sqlite3.Row

        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def close_db(error=None):
    """Close database connection after request."""

    db = g.pop("db", None)

    if db is not None:
        db.close()



def scalar(db, sql, params=()):
    """Return a single numeric result."""

    result = db.execute(sql, params).fetchone()

    return result[0] if result else 0


def table_exists(db, table_name):
    """Check whether a database table exists."""

    result = db.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (table_name,)
    ).fetchone()

    return result is not None





def migrate_legacy_schema(db):
    """Repair older versions of the database."""

    if not table_exists(db, "users"):
        raise RuntimeError("Users table does not exist.")

    if table_exists(db, "departments"):

        user_columns = {
            row[1]
            for row in db.execute("PRAGMA table_info(users)")
        }

        user_foreign_keys = db.execute(
            "PRAGMA foreign_key_list(users)"
        ).fetchall()

        has_department_fk = any(
            fk[2] == "departments"
            and fk[3] == "department_id"
            for fk in user_foreign_keys
        )

        if (
            "department_id" not in user_columns
            or not has_department_fk
        ):

            legacy_department_column = next(
                (
                    column
                    for column in (
                        "department_id",
                        "deapartment_id"
                    )
                    if column in user_columns
                ),
                None
            )

            department_value = (
                f"(SELECT d.id FROM departments d "
                f"WHERE d.id = u.{legacy_department_column})"
                if legacy_department_column
                else "NULL"
            )

            db.commit()
            db.execute("PRAGMA foreign_keys = OFF")

            try:

                db.execute("BEGIN")

                db.execute(
                    """
                    CREATE TABLE users_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        email TEXT NOT NULL UNIQUE,
                        password_hash TEXT NOT NULL,
                        role TEXT NOT NULL
                            CHECK(role IN ('admin', 'employee')),
                        department_id INTEGER
                            REFERENCES departments(id)
                            ON DELETE SET NULL,
                        designation TEXT,
                        phone TEXT,
                        join_date TEXT
                    )
                    """
                )

                db.execute(
                    """
                    INSERT INTO users_new (
                        id,
                        name,
                        email,
                        password_hash,
                        role,
                        department_id,
                        designation,
                        phone,
                        join_date
                    )
                    SELECT
                        u.id,
                        u.name,
                        u.email,
                        u.password_hash,
                        u.role,
                        {department_value},
                        u.designation,
                        u.phone,
                        u.join_date
                    FROM users u
                    """.format(
                        department_value=department_value
                    )
                )

                db.execute("DROP TABLE users")

                db.execute(
                    "ALTER TABLE users_new RENAME TO users"
                )

                db.commit()

            except Exception:
                db.rollback()
                raise

            finally:
                db.execute("PRAGMA foreign_keys = ON")

    if table_exists(db, "salaries"):

        salary_columns = {
            row[1]
            for row in db.execute("PRAGMA table_info(salaries)")
        }

        if (
            "allowances" not in salary_columns
            and "allowance" in salary_columns
        ):

            db.execute(
                "ALTER TABLE salaries "
                "RENAME COLUMN allowance TO allowances"
            )

    if table_exists(db, "salary_slips"):

        salary_slip_columns = {
            row[1].lower()
            for row in db.execute("PRAGMA table_info(salary_slips)")
        }

        if "genearated_on" in salary_slip_columns:

            if "generated_on" in salary_slip_columns:

                db.execute(
                    "UPDATE salary_slips "
                    "SET generated_on = genearated_on "
                    "WHERE genearated_on != ''"
                )

                db.execute(
                    "ALTER TABLE salary_slips "
                    "DROP COLUMN genearated_on"
                )

            else:

                db.execute(
                    "ALTER TABLE salary_slips "
                    "RENAME COLUMN genearated_on TO generated_on"
                )

        elif "generated_on" not in salary_slip_columns:

            db.execute(
                "ALTER TABLE salary_slips "
                "ADD COLUMN generated_on TEXT NOT NULL DEFAULT ''"
            )

            db.execute(
                "UPDATE salary_slips "
                "SET generated_on = date('now') "
                "WHERE generated_on = ''"
            )


def init_db():
    """Create tables and insert default application data."""

    db = None

    try:

        # Create database directory if necessary.
        database_directory = os.path.dirname(
            os.path.abspath(DB_PATH)
        )

        os.makedirs(
            database_directory,
            exist_ok=True
        )

        # Check schema file.
        if not os.path.exists(SCHEMA_PATH):
            raise FileNotFoundError(
                f"schema.sql not found: {SCHEMA_PATH}"
            )

        # Connect to the configured database.
        db = sqlite3.connect(DB_PATH)

        db.execute("PRAGMA foreign_keys = ON")

        print("[DATABASE] Database path:", os.path.abspath(DB_PATH))

        # Execute schema.
        with open(
            SCHEMA_PATH,
            "r",
            encoding="utf-8"
        ) as file:

            schema = file.read()

        db.executescript(schema)

        # Verify required tables.
        required_tables = (
            "departments",
            "users",
            "attendance",
            "leave_types",
            "leave_requests",
            "tasks",
            "work_reports",
            "performance_reviews",
            "salaries",
            "salary_slips",
            "notifications"
        )

        existing_tables = {
            row[0].lower()
            for row in db.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

        missing_tables = [
            table
            for table in required_tables
            if table not in existing_tables
        ]

        print(
            "[DATABASE] Existing tables:",
            sorted(existing_tables)
        )

        if missing_tables:
            raise RuntimeError(
                f"Missing database tables: {missing_tables}"
            )

        print("[DATABASE] All required tables exist.")

        # Add default departments.
        for name in ("HR", "IT", "Sales"):

            db.execute(
                "INSERT OR IGNORE INTO departments (name) VALUES (?)",
                (name,)
            )

        # Repair older database structures.
        migrate_legacy_schema(db)

        # Add default leave types.
        leave_types = (
            ("Casual Leave", 12),
            ("Sick Leave", 10),
            ("Earned Leave", 15)
        )

        for name, days in leave_types:

            db.execute(
                """
                INSERT OR IGNORE INTO leave_types
                (name, days_allowed)
                VALUES (?, ?)
                """,
                (name, days)
            )

        # Create default accounts if no users exist.
        user_count = db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        if user_count == 0:

            admin_password = generate_password_hash(
                "admin123"
            )

            db.execute(
                """
                INSERT INTO users (
                    name,
                    email,
                    password_hash,
                    role,
                    designation,
                    join_date
                )
                VALUES (?, ?, ?, 'admin', 'HR Manager', date('now'))
                """,
                (
                    "Admin",
                    "admin@company.com",
                    admin_password
                )
            )

            # Find IT department.
            it_department = db.execute(
                "SELECT id FROM departments WHERE name = 'IT'"
            ).fetchone()

            it_id = it_department[0]

            employee_password = generate_password_hash(
                "emp123"
            )

            cursor = db.execute(
                """
                INSERT INTO users (
                    name,
                    email,
                    password_hash,
                    role,
                    department_id,
                    designation,
                    phone,
                    join_date
                )
                VALUES (
                    ?, ?, ?, 'employee', ?,
                    'Software Developer',
                    '9876543210',
                    date('now')
                )
                """,
                (
                    "Demo Employee",
                    "employee@company.com",
                    employee_password,
                    it_id
                )
            )

            employee_id = cursor.lastrowid

            # Add demo employee salary.
            db.execute(
                """
                INSERT INTO salaries (
                    user_id,
                    basic,
                    allowances,
                    deductions
                )
                VALUES (?, 30000, 5000, 1500)
                """,
                (employee_id,)
            )

        db.commit()

        print("[DATABASE] Initialization successful.")

        print(
            "[DATABASE] Total users:",
            db.execute(
                "SELECT COUNT(*) FROM users"
            ).fetchone()[0]
        )

    except Exception:

        if db is not None:
            db.rollback()

        print("[DATABASE] INITIALIZATION FAILED.")

        raise

    finally:

        if db is not None:
            db.close()
