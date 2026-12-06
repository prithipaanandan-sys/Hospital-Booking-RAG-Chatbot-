import hmac
import re
from datetime import date

from flask import Flask, g, jsonify, redirect, render_template, request
from werkzeug.security import check_password_hash

import auth
import booking
import config
import intent

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
auth.init_db()
booking.init_booking()

USERNAME_RE = re.compile(r"[A-Za-z0-9_.@+-]{3,60}")
PHONE_RE = re.compile(r"\+?[0-9][0-9 \-]{6,16}[0-9]")


@app.context_processor
def inject_globals():
    return {"hospital": config.HOSPITAL_NAME, "emergency_number": config.EMERGENCY_NUMBER}


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Content-Security-Policy"] = "default-src 'self'"
    return resp


@app.errorhandler(booking.BookingError)
def booking_error(e):
    return jsonify(error=e.message), e.status


# ---------------- pages ----------------
@app.get("/")
def index():
    user = auth.user_from_cookie()
    if not user:
        return redirect("/login")
    return redirect("/admin" if user["role"] == "admin" else "/chat")


@app.get("/login")
def login_page():
    return render_template("login.html")


@app.get("/register")
def register_page():
    return render_template("register.html", admin_enabled=bool(config.ADMIN_SIGNUP_CODE))


@app.get("/chat")
@auth.page_auth("user")          # patients book here
def chat_page():
    return render_template("chat.html", user=g.user)


@app.get("/admin")
@auth.page_auth("admin")         # hospital staff
def admin_page():
    return render_template("admin.html", user=g.user)


# ---------------- auth API ----------------
@app.post("/api/auth/register")
def register():
    d = request.get_json(silent=True) or {}
    username = str(d.get("username") or "").strip()
    password = str(d.get("password") or "")
    role = d.get("role", "user")
    full_name = " ".join(str(d.get("full_name") or "").split())
    phone = str(d.get("phone") or "").strip()

    if not USERNAME_RE.fullmatch(username):
        return jsonify(error="Username must be 3-60 characters: letters, numbers, and . _ @ + -"), 400
    if len(password) < 8:
        return jsonify(error="Password must be at least 8 characters"), 400
    if role not in ("user", "admin"):
        return jsonify(error="Invalid account type"), 400
    if role == "user":
        if not 2 <= len(full_name) <= 100:
            return jsonify(error="Please enter your full name"), 400
        if not PHONE_RE.fullmatch(phone):
            return jsonify(error="Please enter a valid phone number"), 400
    else:
        code = str(d.get("admin_code") or "")
        if not config.ADMIN_SIGNUP_CODE or not hmac.compare_digest(code.encode(), config.ADMIN_SIGNUP_CODE.encode()):
            return jsonify(error="Invalid admin code"), 403
    if auth.username_exists(username):
        return jsonify(error="That username is already taken"), 409
    try:
        auth.create_account(username, password, role, full_name, phone)
    except auth.IntegrityError:
        return jsonify(error="That username is already taken"), 409
    return jsonify(message="Account created. Please log in."), 201


@app.post("/api/auth/login")
def login():
    d = request.get_json(silent=True) or {}
    username = str(d.get("username") or "").strip()
    password = str(d.get("password") or "")
    user = auth.get_account_by_username(username)
    ok = check_password_hash(user["password_hash"] if user else auth.DUMMY_HASH, password)
    if not user or not ok:
        return jsonify(error="Invalid username or password"), 401
    token = auth.make_token(user)
    resp = jsonify(token=token, token_type="Bearer", expires_in=config.TOKEN_HOURS * 3600,
                   username=user["username"], role=user["role"], name=user.get("full_name") or user["username"])
    resp.set_cookie(auth.COOKIE_NAME, token, httponly=True, samesite="Lax",
                    secure=config.COOKIE_SECURE, max_age=config.TOKEN_HOURS * 3600)
    return resp


@app.post("/api/auth/logout")
def logout():
    resp = jsonify(message="Logged out")
    resp.delete_cookie(auth.COOKIE_NAME)
    return resp


@app.get("/api/auth/me")
@auth.api_auth()
def me():
    return jsonify(username=g.user["username"], role=g.user["role"], name=g.user.get("full_name") or g.user["username"])


# ---------------- patient API ----------------
@app.post("/api/intent")
@auth.api_auth()
def understand():
    text = str((request.get_json(silent=True) or {}).get("text") or "")[:500]
    return jsonify(intent=intent.detect(text))


@app.get("/api/departments")
@auth.api_auth("user")
def api_departments():
    return jsonify(departments=booking.departments())


@app.get("/api/doctors")
@auth.api_auth("user")
def api_doctors():
    return jsonify(doctors=booking.doctors_in(request.args.get("department", "")))


@app.get("/api/doctors/<int:doctor_id>/dates")
@auth.api_auth("user")
def api_dates(doctor_id):
    return jsonify(dates=booking.available_dates(doctor_id))


@app.get("/api/doctors/<int:doctor_id>/slots")
@auth.api_auth("user")
def api_slots(doctor_id):
    return jsonify(slots=booking.free_slots(doctor_id, request.args.get("date", "")))


@app.post("/api/appointments")
@auth.api_auth("user")
def api_book():
    d = request.get_json(silent=True) or {}
    appt = booking.book(g.user, d.get("doctor_id"), d.get("date"), d.get("time"), d.get("reason", ""))
    return jsonify(appointment=appt), 201


@app.get("/api/appointments/mine")
@auth.api_auth("user")
def api_mine():
    return jsonify(appointments=booking.my_appointments(g.user["id"]))


@app.delete("/api/appointments/<int:appointment_id>")
@auth.api_auth("user")
def api_cancel(appointment_id):
    booking.cancel(appointment_id, patient_id=g.user["id"])
    return jsonify(message="Appointment cancelled")


# ---------------- admin API ----------------
@app.get("/api/admin/appointments")
@auth.api_auth("admin")
def admin_appointments():
    raw = request.args.get("from")
    return jsonify(appointments=booking.list_appointments(booking.parse_date(raw) if raw else date.today(),
                                                          request.args.get("status")))


@app.delete("/api/admin/appointments/<int:appointment_id>")
@auth.api_auth("admin")
def admin_cancel(appointment_id):
    booking.cancel(appointment_id)
    return jsonify(message="Appointment cancelled")


@app.get("/api/admin/doctors")
@auth.api_auth("admin")
def admin_doctors():
    return jsonify(doctors=booking.list_doctors(), slot_choices=list(booking.SLOT_CHOICES))


@app.post("/api/admin/doctors")
@auth.api_auth("admin")
def admin_add_doctor():
    d = request.get_json(silent=True) or {}
    return jsonify(id=booking.add_doctor(d.get("name"), d.get("department"), d.get("slot_minutes", 30))), 201


@app.delete("/api/admin/doctors/<int:doctor_id>")
@auth.api_auth("admin")
def admin_remove_doctor(doctor_id):
    booking.remove_doctor(doctor_id)
    return jsonify(message="Doctor removed")


@app.post("/api/admin/doctors/<int:doctor_id>/schedules")
@auth.api_auth("admin")
def admin_add_schedule(doctor_id):
    d = request.get_json(silent=True) or {}
    return jsonify(id=booking.add_schedule(doctor_id, d.get("weekday"), d.get("start"), d.get("end"))), 201


@app.delete("/api/admin/schedules/<int:schedule_id>")
@auth.api_auth("admin")
def admin_remove_schedule(schedule_id):
    booking.remove_schedule(schedule_id)
    return jsonify(message="Removed")


@app.get("/api/admin/patients")
@auth.api_auth("admin")
def admin_patients():
    return jsonify(patients=booking.list_patients())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
