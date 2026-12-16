import os
from datetime import date, datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user, logout_user,
                         login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "dev-change-me"),
    SQLALCHEMY_DATABASE_URI=os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg2://taskboard:taskboard@localhost:5432/taskboard"),
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_HTTPONLY=True,
)
db = SQLAlchemy(app)
login = LoginManager(app)
login.login_view = "login"

STATUSES = [("todo", "To Do"), ("doing", "In Progress"), ("done", "Done")]
PRIORITIES = [("low", "Low"), ("medium", "Medium"), ("high", "High")]


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    tasks = db.relationship("Task", backref="owner", cascade="all, delete-orphan")


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(10), default="todo", nullable=False)
    priority = db.Column(db.String(10), default="medium", nullable=False)
    deadline = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login.user_loader
def load_user(uid):
    return db.session.get(User, int(uid))


def get_task(task_id):
    return Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()


def apply_form(task):
    title = request.form.get("title", "").strip()
    if not title:
        flash("Title is required.")
        return False
    task.title = title[:120]
    task.description = request.form.get("description", "").strip()
    p = request.form.get("priority", "medium")
    task.priority = p if p in dict(PRIORITIES) else "medium"
    s = request.form.get("status", "todo")
    task.status = s if s in dict(STATUSES) else "todo"
    try:
        d = request.form.get("deadline", "")
        task.deadline = date.fromisoformat(d) if d else None
    except ValueError:
        flash("Invalid deadline.")
        return False
    return True


# ---------- auth ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        if "@" not in email or len(pw) < 8:
            flash("Enter a valid email and a password of at least 8 characters.")
        elif User.query.filter_by(email=email).first():
            flash("That email is already registered.")
        else:
            user = User(email=email, password_hash=generate_password_hash(pw))
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(url_for("board"))
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form.get("email", "").strip().lower()).first()
        if user and check_password_hash(user.password_hash, request.form.get("password", "")):
            login_user(user)
            return redirect(url_for("board"))
        flash("Invalid email or password.")
    return render_template("auth.html", mode="login")


@app.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ---------- tasks ----------
@app.route("/")
@login_required
def board():
    q = request.args.get("q", "").strip()
    priority = request.args.get("priority", "")
    overdue = request.args.get("overdue") == "1"
    query = Task.query.filter_by(user_id=current_user.id)
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(Task.title.ilike(like), Task.description.ilike(like)))
    if priority in dict(PRIORITIES):
        query = query.filter_by(priority=priority)
    today = date.today()
    if overdue:
        query = query.filter(Task.deadline < today, Task.status != "done")
    tasks = query.order_by(Task.deadline.asc().nulls_last(), Task.id).all()
    columns = {key: [t for t in tasks if t.status == key] for key, _ in STATUSES}
    return render_template("board.html", columns=columns, statuses=STATUSES,
                           priorities=PRIORITIES, today=today, q=q,
                           priority=priority, overdue=overdue)


@app.post("/tasks")
@login_required
def create_task():
    task = Task(owner=current_user)
    if apply_form(task):
        db.session.add(task)
        db.session.commit()
    return redirect(url_for("board"))


@app.post("/tasks/<int:task_id>")
@login_required
def edit_task(task_id):
    task = get_task(task_id)
    if apply_form(task):
        db.session.commit()
    return redirect(url_for("board"))


@app.post("/tasks/<int:task_id>/status")
@login_required
def move_task(task_id):
    task = get_task(task_id)
    s = request.form.get("status")
    if s in dict(STATUSES):
        task.status = s
        db.session.commit()
    return redirect(request.referrer or url_for("board"))


@app.post("/tasks/<int:task_id>/delete")
@login_required
def delete_task(task_id):
    db.session.delete(get_task(task_id))
    db.session.commit()
    return redirect(url_for("board"))


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
