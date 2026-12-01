"""404 Student Survival System web application."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect
from supabase import Client, create_client

csrf = CSRFProtect()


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
                flash("Use a password with at least 10 characters.", "error")
            else:
                try:
                    result = supabase_for().auth.sign_up({"email": email, "password": password})
                    if result.session:
                        session.update(access_token=result.session.access_token, refresh_token=result.session.refresh_token)
                        return redirect(url_for("dashboard"))
                    flash("Check your email to confirm your account, then sign in.", "success")
                    return redirect(url_for("login"))
                except Exception as exc:
                    app.logger.warning("Supabase registration failed (%s)", type(exc).__name__)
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
                return redirect(next_url or url_for("dashboard"))
            except Exception as exc:
                app.logger.warning("Supabase login failed (%s)", type(exc).__name__)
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
        return {"current_user": g.get("user"), "is_evaluator": evaluator()}

    @app.get("/dashboard")
    @login_required
    def dashboard():
        client = supabase_for(session["access_token"])
        stats = {}
        for table, key in [("subjects", "subjects"), ("tasks", "tasks"), ("examinations", "examinations"), ("assessments", "assessments")]:
            stats[key] = len(client.table(table).select("id").execute().data)
        tasks = client.table("tasks").select("*").order("due_date").limit(5).execute().data
        return render_template("dashboard.html", stats=stats, tasks=tasks)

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
            result = client.table(TABLES[module]).insert(data).execute()
            client.table("activity_history").insert({"action": f"Created {module[:-1] if module.endswith('s') else module}", "details": data.get("title") or data.get("name") or "New record"}).execute()
            flash("Record added.", "success")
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
            client.table(TABLES[module]).update(data).eq("id", record_id).execute()
            flash("Record updated.", "success")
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
        return render_template("reports.html", average=round(total / weight, 2) if weight else 0, assessments=assessments)

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        if request.method == "POST":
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
        return render_template("error.html", code=404, message="We couldn’t find that page."), 404

    return app

app = create_app()
