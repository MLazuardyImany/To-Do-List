from flask import (
    Flask, render_template, request, redirect, url_for,
    session, g, flash, send_from_directory, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3, os, re
from datetime import datetime, date
import time

# ====== Paths / Config ======
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)
DB_PATH = os.path.join(INSTANCE_DIR, "app.db")

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {
    "png","jpg","jpeg","gif","webp","pdf","txt","doc","docx","xls","xlsx","ppt","pptx"
}

app = Flask(__name__, instance_path=INSTANCE_DIR)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB

# ====== Helpers ======
def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def unique_name(filename: str, user_id: int) -> str:
    name = secure_filename(filename)
    ts = int(time.time())
    return f"{user_id}_{ts}_{name}"

# ====== DB Helpers ======
def get_db():
    db = getattr(g, "_db", None)
    if db is None:
        db = g._db = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_db", None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS todos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        is_done INTEGER NOT NULL DEFAULT 0,
        priority TEXT NOT NULL DEFAULT 'Medium',
        created_at TEXT NOT NULL,
        attachment TEXT,
        deadline TEXT,
        start_date TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );
    """)
    # ---- Auto-migrate kolom lama ----
    cols = db.execute("PRAGMA table_info(todos)").fetchall()
    col_names = {c["name"] for c in cols}
    if "priority" not in col_names:
        try: db.execute("ALTER TABLE todos ADD COLUMN priority TEXT NOT NULL DEFAULT 'Medium'")
        except sqlite3.OperationalError: pass
    if "attachment" not in col_names:
        try: db.execute("ALTER TABLE todos ADD COLUMN attachment TEXT")
        except sqlite3.OperationalError: pass
    if "deadline" not in col_names:
        try: db.execute("ALTER TABLE todos ADD COLUMN deadline TEXT")
        except sqlite3.OperationalError: pass
    if "start_date" not in col_names:
        try: db.execute("ALTER TABLE todos ADD COLUMN start_date TEXT")
        except sqlite3.OperationalError: pass
    db.commit()

with app.app_context():
    init_db()

# ====== Auth Utils ======
def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()

def login_required(func):
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper

# ====== Routes: Auth ======
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        errors = []
        if len(name) < 2:
            errors.append("Nama minimal 2 karakter.")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errors.append("Email tidak valid.")
        if len(password) < 6:
            errors.append("Password minimal 6 karakter.")
        if password != confirm:
            errors.append("Konfirmasi password tidak sama.")

        if not errors:
            db = get_db()
            try:
                db.execute(
                    "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                    (name, email, generate_password_hash(password), datetime.utcnow().isoformat())
                )
                db.commit()
                flash("Registrasi berhasil. Silakan login.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                errors.append("Email sudah terdaftar.")

        return render_template("auth_register.html", errors=errors, values={"name": name, "email": email})

    return render_template("auth_register.html", errors=[], values={})

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            return redirect(url_for("todos"))
        else:
            return render_template("auth_login.html", error="Email atau password salah.", values={"email": email})
    return render_template("auth_login.html", error=None, values={})

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
def home():
    if current_user():
        return redirect(url_for("todos"))
    return redirect(url_for("login"))

# ====== Routes: Todos ======
@app.route("/todos", methods=["GET"])
@login_required
def todos():
    user = current_user()
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "all")      # all | active | done
    when = request.args.get("when", "started")      # started | upcoming | all

    db = get_db()
    base_sql = "SELECT * FROM todos WHERE user_id = ?"
    params = [user["id"]]

    if q:
        base_sql += " AND title LIKE ?"
        params.append(f"%{q}%")

    if status == "active":
        base_sql += " AND is_done = 0"
    elif status == "done":
        base_sql += " AND is_done = 1"

    # Filter WHEN berdasarkan start_date (pakai waktu UTC sqlite)
    if when == "started":
        base_sql += " AND (start_date IS NULL OR date(start_date) <= date('now'))"
    elif when == "upcoming":
        base_sql += " AND (start_date IS NOT NULL AND date(start_date) > date('now'))"

    base_sql += " ORDER BY created_at DESC"
    rows = db.execute(base_sql, params).fetchall()

    today = date.today()
    items = []
    for r in rows:
        d = dict(r)
        d["created_date"] = (r["created_at"] or "")[:10]
        d["start_date"] = r["start_date"]

        # Hitung status deadline untuk badge
        dl = r["deadline"]
        d["deadline"] = dl
        d["deadline_status"] = "none"
        if dl:
            try:
                dl_date = date.fromisoformat(dl)
                if dl_date < today:
                    d["deadline_status"] = "overdue"
                elif dl_date == today:
                    d["deadline_status"] = "today"
                elif (dl_date - today).days <= 2:
                    d["deadline_status"] = "soon"
                else:
                    d["deadline_status"] = "ok"
            except Exception:
                pass

        items.append(d)

    counts = db.execute(
        "SELECT SUM(CASE WHEN is_done = 0 THEN 1 ELSE 0 END) AS active_count, "
        "SUM(CASE WHEN is_done = 1 THEN 1 ELSE 0 END) AS done_count "
        "FROM todos WHERE user_id = ?",
        (user["id"],)
    ).fetchone()

    return render_template(
        "todos.html",
        items=items, q=q, status=status, when=when,
        active_count=counts["active_count"] or 0,
        done_count=counts["done_count"] or 0
    )

@app.route("/todos", methods=["POST"])
@login_required
def add_todo():
    user = current_user()
    title = request.form.get("title", "").strip()

    # Priority
    priority = request.form.get("priority", "Medium").strip().title()
    if priority not in ("Low", "Medium", "High"):
        priority = "Medium"

    # Start Date (default: hari ini)
    start_date = request.form.get("start_date", "").strip() or date.today().isoformat()
    try:
        _ = date.fromisoformat(start_date)
    except Exception:
        start_date = date.today().isoformat()

    # Deadline
    deadline = request.form.get("deadline", "").strip() or None
    if deadline:
        try: _ = date.fromisoformat(deadline)
        except Exception: deadline = None

    # Attachment
    file = request.files.get("attachment")
    saved_name = None
    if file and file.filename:
        if not allowed_file(file.filename):
            flash("Ekstensi file tidak diizinkan.", "error")
            return redirect(url_for("todos"))
        saved_name = unique_name(file.filename, user["id"])
        file.save(os.path.join(app.config["UPLOAD_FOLDER"], saved_name))

    if title:
        db = get_db()
        db.execute(
            "INSERT INTO todos (user_id, title, is_done, priority, created_at, attachment, deadline, start_date) "
            "VALUES (?, ?, 0, ?, ?, ?, ?, ?)",
            (user["id"], title, priority, datetime.utcnow().isoformat(), saved_name, deadline, start_date)
        )
        db.commit()
    return redirect(url_for("todos"))

@app.route("/todos/<int:todo_id>/toggle", methods=["POST"])
@login_required
def toggle_todo(todo_id):
    db = get_db()
    row = db.execute(
        "SELECT is_done FROM todos WHERE id = ? AND user_id = ?",
        (todo_id, current_user()["id"])
    ).fetchone()
    if row:
        new_val = 0 if row["is_done"] else 1
        db.execute(
            "UPDATE todos SET is_done = ? WHERE id = ? AND user_id = ?",
            (new_val, todo_id, current_user()["id"])
        )
        db.commit()
    return redirect(url_for("todos"))

@app.route("/todos/<int:todo_id>/delete", methods=["POST"])
@login_required
def delete_todo(todo_id):
    db = get_db()
    db.execute("DELETE FROM todos WHERE id = ? AND user_id = ?", (todo_id, current_user()["id"]))
    db.commit()
    return redirect(url_for("todos"))

# ====== Serve Uploads ======
@app.route("/uploads/<path:filename>")
@login_required
def uploaded_file(filename):
    full = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    if not os.path.isfile(full):
        abort(404)
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=False)

# ====== Forgot / Reset Password (demo flow tanpa email) ======
@app.route("/forgot", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        db = get_db()
        user = db.execute("SELECT id, email FROM users WHERE email = ?", (email,)).fetchone()
        if user:
            session["reset_email"] = email
            return redirect(url_for("reset_password"))
        else:
            flash("Email tidak ditemukan.", "error")
    return render_template("auth_forgot.html")

@app.route("/reset", methods=["GET", "POST"])
def reset_password():
    email = session.get("reset_email")
    if not email:
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        errors = []
        if len(password) < 6:
            errors.append("Password minimal 6 karakter.")
        if password != confirm:
            errors.append("Konfirmasi password tidak sama.")

        if not errors:
            db = get_db()
            db.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (generate_password_hash(password), email)
            )
            db.commit()
            session.pop("reset_email", None)
            flash("Password berhasil direset. Silakan login.", "success")
            return redirect(url_for("login"))

        return render_template("auth_reset.html", errors=errors, email=email)

    return render_template("auth_reset.html", errors=[], email=email)

# ====== Run ======
if __name__ == "__main__":
    app.run(debug=True)
