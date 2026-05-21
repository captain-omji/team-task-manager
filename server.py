import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import psycopg
from psycopg.rows import dict_row


BASE_DIR = Path(__file__).parent


def load_env_file():
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_env_file()

DATABASE_URL = os.environ.get("DATABASE_URL", "")
STATIC_DIR = BASE_DIR / "static"
SECRET_KEY = os.environ.get("SECRET_KEY", "local-dev-secret-change-before-deploy")
ADMIN_CREATE_SECRET = os.environ.get("ADMIN_CREATE_SECRET", "")
SESSION_DAYS = 7


def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set. Add PostgreSQL database URL in Railway Variables or local .env.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    with get_db() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                created_by INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (created_by) REFERENCES users(id)
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS project_members (
                project_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('Admin', 'Member')),
                joined_at TEXT NOT NULL,
                PRIMARY KEY (project_id, user_id),
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id SERIAL PRIMARY KEY,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                due_date TEXT NOT NULL,
                priority TEXT NOT NULL CHECK(priority IN ('Low', 'Medium', 'High')),
                status TEXT NOT NULL CHECK(status IN ('To Do', 'In Progress', 'Done')),
                submission_link TEXT,
                assigned_to INTEGER,
                created_by INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL,
                FOREIGN KEY (created_by) REFERENCES users(id)
            )
            """
        )
        db.execute("ALTER TABLE tasks ADD COLUMN IF NOT EXISTS submission_link TEXT")


def now_text():
    return datetime.utcnow().isoformat(timespec="seconds")


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
    return f"{salt}${digest.hex()}"


def check_password(password, stored):
    try:
        salt, old_digest = stored.split("$", 1)
    except ValueError:
        return False
    new_hash = hash_password(password, salt)
    return hmac.compare_digest(new_hash, stored)


def sign(value):
    return hmac.new(SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def make_session(user_id):
    expires = int((datetime.utcnow() + timedelta(days=SESSION_DAYS)).timestamp())
    value = f"{user_id}:{expires}"
    token = base64.urlsafe_b64encode(f"{value}:{sign(value)}".encode()).decode()
    return token


def read_session(cookie_header):
    if not cookie_header:
        return None
    cookies = {}
    for item in cookie_header.split(";"):
        if "=" in item:
            key, value = item.strip().split("=", 1)
            cookies[key] = value
    token = cookies.get("session")
    if not token:
        return None
    try:
        decoded = base64.urlsafe_b64decode(token.encode()).decode()
        user_id, expires, signature = decoded.split(":", 2)
        value = f"{user_id}:{expires}"
    except Exception:
        return None
    if not hmac.compare_digest(sign(value), signature):
        return None
    if int(expires) < int(datetime.utcnow().timestamp()):
        return None
    return int(user_id)


def row_to_dict(row):
    return dict(row) if row else None


class AppHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        parsed = urlparse(path)
        clean_path = parsed.path
        if clean_path == "/":
            return str(STATIC_DIR / "index.html")
        return str(STATIC_DIR / clean_path.lstrip("/"))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, data, status=HTTPStatus.OK, headers=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode())
        except json.JSONDecodeError:
            raise ValueError("Invalid JSON body")

    def current_user(self):
        user_id = read_session(self.headers.get("Cookie"))
        if not user_id:
            return None
        with get_db() as db:
            return row_to_dict(db.execute("SELECT id, name, email FROM users WHERE id = %s", (user_id,)).fetchone())

    def require_user(self):
        user = self.current_user()
        if not user:
            self.send_json({"error": "Please login first."}, HTTPStatus.UNAUTHORIZED)
            return None
        return user

    def project_role(self, db, project_id, user_id):
        row = db.execute(
            "SELECT role FROM project_members WHERE project_id = %s AND user_id = %s",
            (project_id, user_id),
        ).fetchone()
        return row["role"] if row else None

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/"):
            return self.handle_api_get(path, parse_qs(parsed.query))
        return super().do_GET()

    def do_POST(self):
        return self.handle_api_write("POST")

    def do_PUT(self):
        return self.handle_api_write("PUT")

    def do_DELETE(self):
        return self.handle_api_write("DELETE")

    def handle_api_get(self, path, query):
        if path == "/api/me":
            user = self.current_user()
            return self.send_json({"user": user})

        user = self.require_user()
        if not user:
            return

        with get_db() as db:
            if path == "/api/projects":
                rows = db.execute(
                    """
                    SELECT p.id, p.name, p.description, p.created_at, pm.role
                    FROM projects p
                    JOIN project_members pm ON pm.project_id = p.id
                    WHERE pm.user_id = %s
                    ORDER BY p.created_at DESC
                    """,
                    (user["id"],),
                ).fetchall()
                return self.send_json({"projects": [dict(row) for row in rows]})

            if path.startswith("/api/projects/"):
                parts = path.strip("/").split("/")
                if len(parts) < 3:
                    return self.send_json({"error": "Invalid project request."}, HTTPStatus.BAD_REQUEST)
                project_id = int(parts[2])
                role = self.project_role(db, project_id, user["id"])
                if not role:
                    return self.send_json({"error": "Project not found."}, HTTPStatus.NOT_FOUND)

                if len(parts) == 3:
                    project = db.execute(
                        """
                        SELECT p.id, p.name, p.description, p.created_at, pm.role
                        FROM projects p
                        JOIN project_members pm ON pm.project_id = p.id
                        WHERE p.id = %s AND pm.user_id = %s
                        """,
                        (project_id, user["id"]),
                    ).fetchone()
                    members = db.execute(
                        """
                        SELECT u.id, u.name, u.email, pm.role
                        FROM project_members pm
                        JOIN users u ON u.id = pm.user_id
                        WHERE pm.project_id = %s
                        ORDER BY pm.role, u.name
                        """,
                        (project_id,),
                    ).fetchall()
                    return self.send_json({"project": dict(project), "members": [dict(row) for row in members]})

                if len(parts) == 4 and parts[3] == "tasks":
                    if role == "Admin":
                        rows = db.execute(
                            """
                            SELECT t.*, u.name AS assigned_name
                            FROM tasks t
                            LEFT JOIN users u ON u.id = t.assigned_to
                            WHERE t.project_id = %s
                            ORDER BY t.due_date ASC, t.id DESC
                            """,
                            (project_id,),
                        ).fetchall()
                    else:
                        rows = db.execute(
                            """
                            SELECT t.*, u.name AS assigned_name
                            FROM tasks t
                            LEFT JOIN users u ON u.id = t.assigned_to
                            WHERE t.project_id = %s AND t.assigned_to = %s
                            ORDER BY t.due_date ASC, t.id DESC
                            """,
                            (project_id, user["id"]),
                        ).fetchall()
                    return self.send_json({"tasks": [dict(row) for row in rows]})

                if len(parts) == 4 and parts[3] == "dashboard":
                    return self.send_json(self.dashboard_data(db, project_id, role, user["id"]))

        return self.send_json({"error": "API route not found."}, HTTPStatus.NOT_FOUND)

    def handle_api_write(self, method):
        path = urlparse(self.path).path
        try:
            data = self.read_json() if method in ("POST", "PUT") else {}
        except ValueError as exc:
            return self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

        if path == "/api/login" and method == "POST":
            return self.login(data)
        if path == "/api/admin/create-user" and method == "POST":
            return self.admin_create_user(data)
        if path == "/api/logout" and method == "POST":
            return self.send_json(
                {"message": "Logged out."},
                headers={"Set-Cookie": "session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"},
            )

        user = self.require_user()
        if not user:
            return

        if path == "/api/projects" and method == "POST":
            return self.create_project(data, user)

        parts = path.strip("/").split("/")
        if len(parts) >= 3 and parts[0] == "api" and parts[1] == "projects":
            project_id = int(parts[2])
            with get_db() as db:
                role = self.project_role(db, project_id, user["id"])
                if not role:
                    return self.send_json({"error": "Project not found."}, HTTPStatus.NOT_FOUND)

                if len(parts) == 4 and parts[3] == "members" and method == "POST":
                    return self.add_member(db, project_id, role, data)

                if len(parts) == 5 and parts[3] == "members" and method == "DELETE":
                    return self.remove_member(db, project_id, role, int(parts[4]), user["id"])

                if len(parts) == 4 and parts[3] == "tasks" and method == "POST":
                    return self.create_task(db, project_id, role, data, user["id"])

                if len(parts) == 5 and parts[3] == "tasks" and method == "PUT":
                    return self.update_task(db, project_id, role, int(parts[4]), data, user["id"])

        return self.send_json({"error": "API route not found."}, HTTPStatus.NOT_FOUND)

    def admin_create_user(self, data):
        if not ADMIN_CREATE_SECRET:
            return self.send_json({"error": "Admin user creation is not configured."}, HTTPStatus.FORBIDDEN)

        admin_secret = data.get("admin_secret") or ""
        if not hmac.compare_digest(admin_secret, ADMIN_CREATE_SECRET):
            return self.send_json({"error": "Invalid admin secret."}, HTTPStatus.FORBIDDEN)

        name = (data.get("name") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        if not name or not email or len(password) < 6:
            return self.send_json({"error": "Name, email and 6 character password are required."}, HTTPStatus.BAD_REQUEST)

        existing = None
        with get_db() as db:
            existing = db.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()
            if existing:
                return self.send_json({"error": "Email already exists."}, HTTPStatus.BAD_REQUEST)
            db.execute(
                "INSERT INTO users (name, email, password_hash, created_at) VALUES (%s, %s, %s, %s)",
                (name, email, hash_password(password), now_text()),
            )
        return self.send_json({"message": f"User created: {email}"}, HTTPStatus.CREATED)

    def login(self, data):
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        with get_db() as db:
            row = db.execute("SELECT * FROM users WHERE email = %s", (email,)).fetchone()
        if not row or not check_password(password, row["password_hash"]):
            return self.send_json({"error": "Invalid email or password."}, HTTPStatus.UNAUTHORIZED)
        return self.send_json(
            {"message": "Logged in.", "user": {"id": row["id"], "name": row["name"], "email": row["email"]}},
            headers={"Set-Cookie": f"session={make_session(row['id'])}; HttpOnly; SameSite=Lax; Path=/"},
        )

    def create_project(self, data, user):
        name = (data.get("name") or "").strip()
        description = (data.get("description") or "").strip()
        if not name:
            return self.send_json({"error": "Project name is required."}, HTTPStatus.BAD_REQUEST)
        with get_db() as db:
            cursor = db.execute(
                "INSERT INTO projects (name, description, created_by, created_at) VALUES (%s, %s, %s, %s) RETURNING id",
                (name, description, user["id"], now_text()),
            )
            project_id = cursor.fetchone()["id"]
            db.execute(
                "INSERT INTO project_members (project_id, user_id, role, joined_at) VALUES (%s, %s, 'Admin', %s)",
                (project_id, user["id"], now_text()),
            )
        return self.send_json({"message": "Project created.", "project_id": project_id}, HTTPStatus.CREATED)

    def add_member(self, db, project_id, role, data):
        if role != "Admin":
            return self.send_json({"error": "Only Admin can add members."}, HTTPStatus.FORBIDDEN)
        email = (data.get("email") or "").strip().lower()
        user_row = db.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()
        if not user_row:
            return self.send_json({"error": "User email not found. Create that user account first."}, HTTPStatus.NOT_FOUND)
        existing_member = db.execute(
            "SELECT 1 FROM project_members WHERE project_id = %s AND user_id = %s",
            (project_id, user_row["id"]),
        ).fetchone()
        if existing_member:
            return self.send_json({"error": "User is already in this project."}, HTTPStatus.BAD_REQUEST)
        db.execute(
            "INSERT INTO project_members (project_id, user_id, role, joined_at) VALUES (%s, %s, 'Member', %s)",
            (project_id, user_row["id"], now_text()),
        )
        return self.send_json({"message": "Member added."}, HTTPStatus.CREATED)

    def remove_member(self, db, project_id, role, member_id, current_user_id):
        if role != "Admin":
            return self.send_json({"error": "Only Admin can remove members."}, HTTPStatus.FORBIDDEN)
        if member_id == current_user_id:
            return self.send_json({"error": "Admin cannot remove self."}, HTTPStatus.BAD_REQUEST)
        db.execute(
            "DELETE FROM project_members WHERE project_id = %s AND user_id = %s AND role = 'Member'",
            (project_id, member_id),
        )
        db.execute(
            "UPDATE tasks SET assigned_to = NULL WHERE project_id = %s AND assigned_to = %s",
            (project_id, member_id),
        )
        return self.send_json({"message": "Member removed."})

    def create_task(self, db, project_id, role, data, user_id):
        if role != "Admin":
            return self.send_json({"error": "Only Admin can create tasks."}, HTTPStatus.FORBIDDEN)
        title = (data.get("title") or "").strip()
        due_date = data.get("due_date") or ""
        priority = data.get("priority") or "Medium"
        assigned_to = data.get("assigned_to") or None
        if not title or not due_date:
            return self.send_json({"error": "Title and due date are required."}, HTTPStatus.BAD_REQUEST)
        if priority not in ("Low", "Medium", "High"):
            return self.send_json({"error": "Invalid priority."}, HTTPStatus.BAD_REQUEST)
        if assigned_to:
            member = db.execute(
                "SELECT 1 FROM project_members WHERE project_id = %s AND user_id = %s",
                (project_id, assigned_to),
            ).fetchone()
            if not member:
                return self.send_json({"error": "Task can be assigned only to project members."}, HTTPStatus.BAD_REQUEST)
        db.execute(
            """
            INSERT INTO tasks
            (project_id, title, description, due_date, priority, status, assigned_to, created_by, created_at)
            VALUES (%s, %s, %s, %s, %s, 'To Do', %s, %s, %s)
            """,
            (
                project_id,
                title,
                (data.get("description") or "").strip(),
                due_date,
                priority,
                assigned_to,
                user_id,
                now_text(),
            ),
        )
        return self.send_json({"message": "Task created."}, HTTPStatus.CREATED)

    def update_task(self, db, project_id, role, task_id, data, user_id):
        task = db.execute("SELECT * FROM tasks WHERE id = %s AND project_id = %s", (task_id, project_id)).fetchone()
        if not task:
            return self.send_json({"error": "Task not found."}, HTTPStatus.NOT_FOUND)
        if role != "Admin" and task["assigned_to"] != user_id:
            return self.send_json({"error": "Members can update assigned tasks only."}, HTTPStatus.FORBIDDEN)

        status = data.get("status", task["status"])
        if status not in ("To Do", "In Progress", "Done"):
            return self.send_json({"error": "Invalid status."}, HTTPStatus.BAD_REQUEST)

        if role == "Admin":
            title = (data.get("title") or task["title"]).strip()
            due_date = data.get("due_date") or task["due_date"]
            priority = data.get("priority") or task["priority"]
            assigned_to = data.get("assigned_to", task["assigned_to"])
            description = (data.get("description") or task["description"] or "").strip()
            submission_link = (data.get("submission_link", task["submission_link"] or "") or "").strip()
            db.execute(
                """
                UPDATE tasks
                SET title = %s, description = %s, due_date = %s, priority = %s, status = %s, assigned_to = %s, submission_link = %s
                WHERE id = %s AND project_id = %s
                """,
                (title, description, due_date, priority, status, assigned_to or None, submission_link, task_id, project_id),
            )
        else:
            submission_link = (data.get("submission_link", task["submission_link"] or "") or "").strip()
            db.execute(
                "UPDATE tasks SET status = %s, submission_link = %s WHERE id = %s AND project_id = %s",
                (status, submission_link, task_id, project_id),
            )
        return self.send_json({"message": "Task updated."})

    def dashboard_data(self, db, project_id, role, user_id):
        if role == "Admin":
            task_filter = "project_id = %s"
            params = [project_id]
        else:
            task_filter = "project_id = %s AND assigned_to = %s"
            params = [project_id, user_id]

        total = db.execute(f"SELECT COUNT(*) AS count FROM tasks WHERE {task_filter}", params).fetchone()["count"]
        by_status = {
            row["status"]: row["count"]
            for row in db.execute(
                f"SELECT status, COUNT(*) AS count FROM tasks WHERE {task_filter} GROUP BY status",
                params,
            ).fetchall()
        }
        per_user = [
            dict(row)
            for row in db.execute(
                """
                SELECT COALESCE(u.name, 'Unassigned') AS name, COUNT(t.id) AS count
                FROM tasks t
                LEFT JOIN users u ON u.id = t.assigned_to
                WHERE t.project_id = %s
                GROUP BY COALESCE(u.name, 'Unassigned')
                ORDER BY count DESC
                """,
                (project_id,),
            ).fetchall()
        ]
        overdue = db.execute(
            f"SELECT COUNT(*) AS count FROM tasks WHERE {task_filter} AND status != 'Done' AND due_date < %s",
            [*params, date.today().isoformat()],
        ).fetchone()["count"]
        return {"total": total, "by_status": by_status, "per_user": per_user, "overdue": overdue}


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0" if os.environ.get("PORT") else "localhost")
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"Team Task Manager running at http://{host}:{port}")
    server.serve_forever()
