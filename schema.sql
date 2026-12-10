CREATE TABLE IF NOT EXISTS departments(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL , email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','employee')),department_id  INT REFERENCES departments(id)ON DELETE SET NULL,designation TEXT,phone TEXT,join_date TEXT 
);

CREATE TABLE IF NOT EXISTS attendance(
    id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,date TEXT NOT NULL,check_in TEXT,check_out TEXT,status TEXT NOT NULL CHECK(status IN ('Present','Late','Absent')),UNIQUE(user_id,date) 
);

CREATE TABLE IF NOT EXISTS leave_types(
    id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,days_allowed INT NOT NULL
);

CREATE TABLE IF NOT EXISTS leave_requests(
    id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,leave_type_id INT NOT NULL REFERENCES leave_types(id),start_date TEXT NOT NULL,end_date TEXT NOT NULL,days INT  NOT NULL,reason TEXT NOT NULL,status TEXT DEFAULT 'Pending' CHECK(status IN ('Pending','Approved','Rejected')),admin_remark TEXT, applied_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,description TEXT,assigned_to INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,start_date TEXT NOT NULL,deadline TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','In Progess','Completed')),completed_on TEXT, created_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS work_reports(
    id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,report_date TEXT NOT NULL,description TEXT NOT NULL,completed_tasks TEXT,pending_work TEXT,hours_worked REAL NOT NULL,admin_comment TEXT,UNIQUE (user_id,report_date)

);

CREATE TABLE IF NOT EXISTS performance_reviews(
    id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE, month TEXT NOT NULL,rating INT NOT NULL CHECK(rating BETWEEN 1 AND 5),remarks TEXT,reviewed_on TEXT NOT NULL,UNIQUE (user_id,month)
);

CREATE TABLE IF NOT EXISTS salaries(
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,basic REAL NOT NULL,allowances REAL NOT NULL DEFAULT 0, deductions REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS salary_slips(
    id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,month TEXT NOT NULL ,working_days INT NOT NULL,present_days TEXT NOT NULL,basic REAL NOT NULL,allowances REAL NOT NULL,deductions REAL NOT NULL,net_salary REAL NOT NULL,status TEXT NOT NULL DEFAULT 'Unpaid' CHECK (status IN('Unpaid','Paid')),generated_on TEXT NOT NULL,UNIQUE(user_id,month)
);


CREATE TABLE IF NOT EXISTS notifications(
    id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,message TEXT NOT NULL,is_read INT NOT NULL DEFAULT 0,created_on TEXT NOT NULL
);