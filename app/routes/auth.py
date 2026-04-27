import secrets

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import mysql, oauth
from app.services.profile_service import is_profile_complete


auth_bp = Blueprint("auth", __name__)


def get_post_login_redirect(user_id):
    if is_profile_complete(user_id):
        return url_for("dashboard.dashboard")

    return url_for("profile.setup")


def login_user_session(user):
    session["user_id"] = user["id"]
    session["username"] = user["full_name"]
    session["user_email"] = user["email"]
    session["is_admin"] = user["email"] == "admin@allersense.com"
    session["profile_completed"] = is_profile_complete(user["id"])


def find_user_by_email(email):
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT id, full_name, email, password
        FROM users
        WHERE email = %s
        LIMIT 1
        """,
        (email,),
    )
    user = cursor.fetchone()
    cursor.close()
    return user


def create_google_user(full_name, email):
    generated_password = generate_password_hash(secrets.token_urlsafe(24))
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        INSERT INTO users (full_name, email, password)
        VALUES (%s, %s, %s)
        """,
        (full_name, email, generated_password),
    )
    mysql.connection.commit()
    new_user_id = cursor.lastrowid
    cursor.close()
    return {
        "id": new_user_id,
        "full_name": full_name,
        "email": email,
        "password": generated_password,
    }


@auth_bp.route("/")
def home():
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(get_post_login_redirect(session["user_id"]))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both email and password.", "error")
            return render_template("auth/login.html")

        cursor = mysql.connection.cursor()
        cursor.execute(
            """
            SELECT id, full_name, email, password
            FROM users
            WHERE email = %s
            """,
            (email,),
        )
        user = cursor.fetchone()
        cursor.close()

        if user and check_password_hash(user["password"], password):
            login_user_session(user)
            flash("Login successful.", "success")
            return redirect(get_post_login_redirect(user["id"]))

        flash("Invalid email or password.", "error")

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not full_name or not email or not password:
            flash("Please fill in all fields.", "error")
            return render_template("auth/register.html")

        cursor = mysql.connection.cursor()
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            cursor.close()
            flash("That email is already registered. Please use another one.", "error")
            return render_template("auth/register.html")

        password_hash = generate_password_hash(password)
        cursor.execute(
            """
            INSERT INTO users (full_name, email, password)
            VALUES (%s, %s, %s)
            """,
            (full_name, email, password_hash),
        )
        mysql.connection.commit()
        new_user_id = cursor.lastrowid
        cursor.close()

        login_user_session(
            {
                "id": new_user_id,
                "full_name": full_name,
                "email": email,
                "password": password_hash,
            }
        )
        session["profile_completed"] = False

        flash("Account created successfully. Please complete your allergy profile.", "success")
        return redirect(url_for("profile.setup"))

    return render_template("auth/register.html")


@auth_bp.route("/auth/google")
def google_login():
    if session.get("user_id"):
        return redirect(get_post_login_redirect(session["user_id"]))

    if not current_app.config.get("GOOGLE_CLIENT_ID") or not current_app.config.get("GOOGLE_CLIENT_SECRET"):
        flash("Google sign-in is not configured yet. Add Google OAuth credentials in your .env file.", "error")
        return redirect(url_for("auth.login"))

    redirect_uri = url_for("auth.google_callback", _external=True)
    return oauth.google.authorize_redirect(redirect_uri)


@auth_bp.route("/auth/google/callback")
def google_callback():
    if not current_app.config.get("GOOGLE_CLIENT_ID") or not current_app.config.get("GOOGLE_CLIENT_SECRET"):
        flash("Google sign-in is not configured yet.", "error")
        return redirect(url_for("auth.login"))

    try:
        token = oauth.google.authorize_access_token()
    except Exception:
        flash("Google sign-in could not be completed. Please try again.", "error")
        return redirect(url_for("auth.login"))

    user_info = token.get("userinfo")
    if not user_info:
        user_info = oauth.google.userinfo(token=token)

    email = (user_info.get("email") or "").strip().lower()
    full_name = (user_info.get("name") or "").strip() or "Google User"

    if not email:
        flash("Google account did not provide an email address.", "error")
        return redirect(url_for("auth.login"))

    user = find_user_by_email(email)
    is_new_user = False

    if not user:
        user = create_google_user(full_name, email)
        is_new_user = True

    login_user_session(user)

    if is_new_user:
        session["profile_completed"] = False
        flash("Google sign-in successful. Please complete your allergy profile.", "success")
        return redirect(url_for("profile.setup"))

    flash("Google sign-in successful.", "success")
    return redirect(get_post_login_redirect(user["id"]))


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
