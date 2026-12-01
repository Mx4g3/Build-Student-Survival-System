"""404 Student Survival System web application."""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect
from supabase import Client, create_client

csrf = CSRFProtect()

DEFAULT_SOUND_PREFERENCES = {
    "enabled": False,
    "volume": 0.35,
    "ui_clicks": True,
    "auth_sounds": True,
    "meme_mode": False,
}


def supabase_for(token: str | None = None) -> Client:
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_PUBLISHABLE_KEY")
    if not supabase_url or not supabase_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_ANON_KEY or SUPABASE_PUBLISHABLE_KEY must be set")
    client = create_client(supabase_url, supabase_key)
    if token:
        auth_session = client.auth.set_session(token, session.get("refresh_token", ""))
        if auth_session and auth_session.session:
            session["access_token"] = auth_session.session.access_token
            session["refresh_token"] = auth_session.session.refresh_token
        if g.get("user") and app_context_request_user_id() == app.config.get("DEMO_ACCOUNT_USER_ID"):
            client.postgrest.session.headers.update({"x-demo-account-user-id": str(g.user.id)})
    return client


def app_context_request_user_id() -> str | None:
    """Return the UUID already verified by auth.get_user for this request."""
    user = g.get("user")
    return str(user.id) if user else None


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", str(os.getenv("APP_ENV") == "production")).lower() == "true",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        WTF_CSRF_TIME_LIMIT=3600,
        DEMO_ACCOUNT_USER_ID=os.getenv("DEMO_ACCOUNT_USER_ID", ""),
    )
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("FLASK_SECRET_KEY must be set")
    csrf.init_app(app)
    limiter = Limiter(get_remote_address, app=app, default_limits=[])

    @app.before_request
    def load_user():
        g.user = None
        token = session.get("access_token")
        if not token:
            return
        try:
            g.user = supabase_for(token).auth.get_user(token).user
        except Exception:
            session.clear()
            session["sound_event"] = "session-expired"
            flash("Your session expired. Please sign in again.", "info")

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not g.user:
                return redirect(url_for("login", next=request.full_path.rstrip("?")))
            return view(*args, **kwargs)
        return wrapped

    def safe_next(value: str | None) -> str | None:
        if not value:
            return None
        parsed = urlparse(value)
        if value.startswith("/") and not value.startswith("//") and not parsed.netloc:
            return value
        target = urljoin(request.host_url, value)
        return value if urlparse(target).netloc == request.host and urlparse(target).scheme in {"http", "https"} else None

    @app.get("/")
    def home():
        return render_template("home.html")

    @app.get("/about")
    def about():
        return render_template("about.html")

    @app.get("/features")
    def features():
        return render_template("features.html")

    @app.get("/privacy")
    def privacy():
        return render_template("privacy.html")

    @app.get("/contact")
    def contact():
        return render_template("contact.html")

    @app.route("/register", methods=["GET", "POST"])
    @limiter.limit("5 per hour", methods=["POST"])
    def register():
        if request.method == "POST":
            email, password = request.form.get("email", "").strip(), request.form.get("password", "")
            if len(password) < 10:
                session["sound_event"] = "register-warning"
                flash("Use a password with at least 10 characters.", "error")
            else:
                try:
                    result = supabase_for().auth.sign_up({"email": email, "password": password})
                    if result.session:
                        session.update(access_token=result.session.access_token, refresh_token=result.session.refresh_token)
                        session["sound_event"] = "register-success"
                        flash("Account created. Welcome to 404!", "success")
                        return redirect(url_for("dashboard"))
                    session["sound_event"] = "register-success"
                    flash("Check your email to confirm your account, then sign in.", "success")
                    return redirect(url_for("login"))
                except Exception as exc:
                    app.logger.warning("Supabase registration failed (%s)", type(exc).__name__)
                    session["sound_event"] = "register-error"
                    flash("Registration could not be completed. Check your details and try again.", "error")
        return render_template("auth.html", mode="register", next=safe_next(request.args.get("next")))

    @app.route("/login", methods=["GET", "POST"])
    @limiter.limit("10 per minute", methods=["POST"])
    def login():
        next_url = safe_next(request.values.get("next"))
        if request.method == "POST":
            try:
                result = supabase_for().auth.sign_in_with_password({"email": request.form.get("email", "").strip(), "password": request.form.get("password", "")})
                session.clear()
                session.permanent = True
                session.update(access_token=result.session.access_token, refresh_token=result.session.refresh_token)
                session["sound_event"] = "login-success"
                flash("Welcome back.", "success")
                return redirect(next_url or url_for("dashboard"))
            except Exception as exc:
                app.logger.warning("Supabase login failed (%s)", type(exc).__name__)
                session["sound_event"] = "login-error"
                flash("Email or password was not accepted.", "error")
        return render_template("auth.html", mode="login", next=next_url)

    @app.post("/logout")
    @login_required
    def logout():
        try:
            supabase_for(session["access_token"]).auth.sign_out()
        finally:
            session.clear()
        return redirect(url_for("home"))

    def evaluator() -> bool:
        return bool(g.user and app.config["DEMO_ACCOUNT_USER_ID"] and str(g.user.id) == app.config["DEMO_ACCOUNT_USER_ID"])

    @app.context_processor
    def inject_user():
        user = g.get("user")
        metadata = getattr(user, "user_metadata", None) or {}
        saved = metadata.get("sound_preferences", {}) if isinstance(metadata, dict) else {}
        stored = saved if isinstance(saved, dict) else {}
        preferences = {key: stored.get(key, default) for key, default in DEFAULT_SOUND_PREFERENCES.items()}
        try:
            preferences["volume"] = min(1.0, max(0.0, float(preferences["volume"])))
        except (TypeError, ValueError):
            preferences["volume"] = DEFAULT_SOUND_PREFERENCES["volume"]
        for key in ("enabled", "ui_clicks", "auth_sounds", "meme_mode"):
            preferences[key] = preferences[key] is True
        return {
            "current_user": user,
            "is_evaluator": evaluator(),
            "sound_preferences": preferences,
            "sound_preferences_saved": isinstance(saved, dict) and bool(saved),
            "sound_event": session.pop("sound_event", ""),
        }

    @app.get("/dashboard")
    @login_required
    def dashboard():
        client = supabase_for(session["access_token"])
        today = date.today()
        subjects = client.table("subjects").select("id,name,code").order("name").execute().data
        all_tasks = client.table("tasks").select("*").execute().data
        exams = client.table("examinations").select("*").execute().data
        assessments = client.table("assessments").select("*").execute().data
        activities = client.table("activity_history").select("*").order("created_at", desc=True).limit(5).execute().data

        pending = [task for task in all_tasks if task.get("status") == "pending"]
        completed = [task for task in all_tasks if task.get("status") == "completed"]
        overdue = [task for task in all_tasks if task.get("due_date") and task["due_date"] < today.isoformat() and task.get("status") != "completed"]
        upcoming_exams = [exam for exam in exams if exam.get("exam_date") and exam["exam_date"] >= today.isoformat()]
        weighted_total = sum(float(row["score"]) / float(row["max_score"]) * float(row["weight"]) for row in assessments if row.get("max_score"))
        total_weight = sum(float(row["weight"]) for row in assessments)

        weekly = []
        for offset in range(7):
            day = today + timedelta(days=offset)
            count = sum(1 for task in all_tasks if task.get("due_date") == day.isoformat() and task.get("status") != "completed")
            weekly.append({"label": day.strftime("%a"), "day": day.strftime("%d"), "count": count})
        max_daily = max([point["count"] for point in weekly] + [1])

        performance = []
        for subject in subjects:
            rows = [row for row in assessments if row.get("subject_id") == subject["id"] and row.get("max_score") and float(row["weight"]) > 0]
            subject_weight = sum(float(row["weight"]) for row in rows)
            average = sum(float(row["score"]) / float(row["max_score"]) * float(row["weight"]) for row in rows) / subject_weight * 100 if subject_weight else None
            if average is not None:
                performance.append({"name": subject["code"], "average": round(average, 1)})

        stats = {
            "subjects": len(subjects), "tasks": len(all_tasks), "pending": len(pending),
            "completed": len(completed), "overdue": len(overdue), "upcoming_exams": len(upcoming_exams),
            "average": round(weighted_total / total_weight * 100, 1) if total_weight else None,
            "completion_rate": round(len(completed) / len(all_tasks) * 100) if all_tasks else 0,
        }
        upcoming_tasks = sorted([task for task in all_tasks if task.get("status") != "completed" and task.get("due_date")], key=lambda task: task["due_date"])[:6]
        greeting_name = (getattr(g.user, "email", "") or "student").split("@", 1)[0].replace(".", " ").replace("_", " ").title()
        return render_template("dashboard.html", stats=stats, tasks=upcoming_tasks, weekly=weekly, max_daily=max_daily,
                               performance=performance, activities=activities, greeting_name=greeting_name, today=today)

    TABLES = {"tasks": "tasks", "subjects": "subjects", "examinations": "examinations", "assessments": "assessments"}
    FIELDS = {
        "tasks": ["title", "description", "due_date", "status", "priority", "category", "subject_id"],
        "subjects": ["name", "code", "instructor", "units"],
        "examinations": ["title", "exam_type", "exam_date", "subject_id", "location"],
        "assessments": ["title", "assessment_type", "score", "max_score", "weight", "subject_id", "assessed_on"],
    }
    
    @app.route("/<module>", methods=["GET", "POST"])
    @login_required
    def module_page(module: str):
        if module not in TABLES:
            abort(404)
        client = supabase_for(session["access_token"])
        if request.method == "POST":
            data = {field: request.form.get(field) or None for field in FIELDS[module]}
            if module == "subjects" and data["units"]:
                data["units"] = int(data["units"])
            if module == "assessments":
                for field in ("score", "max_score", "weight"):
                    data[field] = float(data[field])
            client.table(TABLES[module]).insert(data).execute()
            is_completed_task = module == "tasks" and data.get("status") == "completed"
            client.table("activity_history").insert({"user_id": str(g.user.id), "action": "Completed task" if is_completed_task else f"Created {module[:-1] if module.endswith('s') else module}", "details": data.get("title") or data.get("name") or "New record"}).execute()
            if is_completed_task:
                session["sound_event"] = "task-completed"
            flash("Task completed." if is_completed_task else "Record added.", "success")
            return redirect(url_for("module_page", module=module))
        records = client.table(TABLES[module]).select("*").order("created_at", desc=True).execute().data
        subjects = client.table("subjects").select("id,name,code").execute().data if module in {"tasks", "examinations", "assessments"} else []
        return render_template("module.html", module=module, records=records, fields=FIELDS[module], subjects=subjects)

    @app.post("/<module>/<record_id>/delete")
    @login_required
    def delete_record(module: str, record_id: str):
        if module not in TABLES:
            abort(404)
        supabase_for(session["access_token"]).table(TABLES[module]).delete().eq("id", record_id).execute()
        if module == "tasks":
            session["sound_event"] = "task-deleted"
        flash("Record deleted.", "success")
        return redirect(url_for("module_page", module=module))

    @app.route("/<module>/<record_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_record(module: str, record_id: str):
        if module not in TABLES:
            abort(404)
        client = supabase_for(session["access_token"])
        if request.method == "POST":
            data = {field: request.form.get(field) or None for field in FIELDS[module]}
            if module == "subjects" and data.get("units"):
                data["units"] = int(data["units"])
            if module == "assessments":
                for field in ("score", "max_score", "weight"):
                    data[field] = float(data[field])
            previous = client.table(TABLES[module]).select("status,title").eq("id", record_id).single().execute().data if module == "tasks" else None
            client.table(TABLES[module]).update(data).eq("id", record_id).execute()
            completed_now = module == "tasks" and previous.get("status") != "completed" and data.get("status") == "completed"
            if completed_now:
                client.table("activity_history").insert({"user_id": str(g.user.id), "action": "Completed task", "details": previous.get("title") or "Task"}).execute()
                session["sound_event"] = "task-completed"
            flash("Task completed." if completed_now else "Record updated.", "success")
            return redirect(url_for("module_page", module=module))
        record = client.table(TABLES[module]).select("*").eq("id", record_id).single().execute().data
        subjects = client.table("subjects").select("id,name,code").execute().data if module in {"tasks", "examinations", "assessments"} else []
        return render_template("edit.html", module=module, record=record, fields=FIELDS[module], subjects=subjects)

    @app.get("/calendar")
    @login_required
    def calendar():
        exams = supabase_for(session["access_token"]).table("examinations").select("*").order("exam_date").execute().data
        return render_template("calendar.html", exams=exams)

    @app.get("/reports")
    @login_required
    def reports():
        client = supabase_for(session["access_token"])
        assessments = client.table("assessments").select("*").execute().data
        total = sum(float(a["score"]) / float(a["max_score"]) * float(a["weight"]) for a in assessments if a.get("max_score"))
        weight = sum(float(a["weight"]) for a in assessments)
        return render_template("reports.html", average=round(total / weight * 100, 2) if weight else 0, assessments=assessments)

    @app.get("/analytics")
    @login_required
    def analytics():
        client = supabase_for(session["access_token"])
        tasks = client.table("tasks").select("status,due_date").execute().data
        assessments = client.table("assessments").select("subject_id,score,max_score,weight").execute().data
        subjects = client.table("subjects").select("id,name,code").order("name").execute().data
        now = date.today().isoformat()
        task_summary = {status: sum(1 for task in tasks if task.get("status") == status) for status in ("pending", "in progress", "completed")}
        task_summary["overdue"] = sum(1 for task in tasks if task.get("due_date") and task["due_date"] < now and task.get("status") != "completed")
        performance = []
        for subject in subjects:
            rows = [row for row in assessments if row.get("subject_id") == subject["id"] and row.get("max_score") and float(row["weight"]) > 0]
            weight = sum(float(row["weight"]) for row in rows)
            average = sum(float(row["score"]) / float(row["max_score"]) * float(row["weight"]) for row in rows) / weight * 100 if weight else None
            performance.append({"name": subject["name"], "code": subject["code"], "average": round(average, 1) if average is not None else None})
        return render_template("analytics.html", task_summary=task_summary, total_tasks=len(tasks), performance=performance)

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        if request.method == "POST":
            if request.form.get("settings_section") == "sounds":
                if request.form.get("reset_sounds") == "1":
                    preferences = dict(DEFAULT_SOUND_PREFERENCES)
                else:
                    try:
                        volume = float(request.form.get("sound_volume", DEFAULT_SOUND_PREFERENCES["volume"]))
                    except ValueError:
                        volume = DEFAULT_SOUND_PREFERENCES["volume"]
                    preferences = {
                        "enabled": request.form.get("sound_enabled") == "on",
                        "volume": round(min(1.0, max(0.0, volume)), 2),
                        "ui_clicks": request.form.get("sound_ui_clicks") == "on",
                        "auth_sounds": request.form.get("sound_auth") == "on",
                        "meme_mode": request.form.get("sound_meme_mode") == "on",
                    }
                supabase_for(session["access_token"]).auth.update_user({"data": {"sound_preferences": preferences}})
                session["sound_event"] = "settings-saved"
                flash("Sound preferences saved.", "success")
                return redirect(url_for("settings"))
            name = request.form.get("display_name", "").strip()
            if name:
                supabase_for(session["access_token"]).table("profiles").upsert({"display_name": name}).execute()
                flash("Profile saved.", "success")
        profile = supabase_for(session["access_token"]).table("profiles").select("*").maybe_single().execute().data
        reset_log = supabase_for(session["access_token"]).table("demo_reset_log").select("reset_at").order("reset_at", desc=True).limit(1).execute().data if evaluator() else []
        return render_template("settings.html", profile=profile, reset_log=reset_log)

    @app.post("/evaluator/reset")
    @login_required
    def evaluator_reset():
        if not evaluator():
            abort(403)
        if request.form.get("confirm") != "reset":
            abort(400)
        result = supabase_for(session["access_token"]).rpc("reset_demo_data").execute()
        flash("Demonstration data restored.", "success")
        return redirect(url_for("settings"))

    @app.get("/profile")
    @login_required
    def profile():
        return redirect(url_for("settings"))

    @app.get("/health")
    def health():
        return jsonify(status="ok", time=datetime.now(timezone.utc).isoformat())

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", code=403, message="You do not have access to this page."), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="The page you’re looking for has skipped class."), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("error.html", code=500, message="Even the server has deadlines."), 500

    return app

app = create_app()
