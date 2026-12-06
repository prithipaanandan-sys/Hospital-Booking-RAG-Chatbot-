"""Doctors, weekly schedules and appointments (MySQL). All booking rules live here."""
import datetime as dt
import re

import config
from db import IntegrityError, db

SLOT_CHOICES = (10, 15, 20, 30, 45, 60)
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class BookingError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


def init_booking():
    with db() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS doctors (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                department VARCHAR(80) NOT NULL,
                slot_minutes INT NOT NULL DEFAULT 30,
                active TINYINT(1) NOT NULL DEFAULT 1,
                created_at VARCHAR(40) NOT NULL,
                INDEX idx_doctor_dept (department)
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"""
        )
        c.execute(
            """CREATE TABLE IF NOT EXISTS doctor_schedules (
                id INT AUTO_INCREMENT PRIMARY KEY,
                doctor_id INT NOT NULL,
                weekday TINYINT NOT NULL,
                start_time TIME NOT NULL,
                end_time TIME NOT NULL,
                INDEX idx_sched_doctor (doctor_id),
                FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"""
        )
        # slot_key is UNIQUE while an appointment is 'booked' and NULL once cancelled, so the database
        # itself refuses a double booking, and a cancelled slot can be booked again.
        c.execute(
            """CREATE TABLE IF NOT EXISTS appointments (
                id INT AUTO_INCREMENT PRIMARY KEY,
                patient_id INT NOT NULL,
                doctor_id INT NOT NULL,
                appt_date DATE NOT NULL,
                appt_time TIME NOT NULL,
                reason VARCHAR(200) NOT NULL DEFAULT '',
                status ENUM('booked','cancelled') NOT NULL DEFAULT 'booked',
                slot_key VARCHAR(60) NULL UNIQUE,
                created_at VARCHAR(40) NOT NULL,
                cancelled_at VARCHAR(40) NULL,
                INDEX idx_appt_patient (patient_id),
                INDEX idx_appt_date (appt_date),
                FOREIGN KEY (patient_id) REFERENCES users(id),
                FOREIGN KEY (doctor_id) REFERENCES doctors(id)
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"""
        )


# ---------- small helpers ----------
def _now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _mins(v):
    """MySQL TIME -> minutes since midnight."""
    if isinstance(v, dt.timedelta):
        return int(v.total_seconds() // 60)
    return v.hour * 60 + v.minute


def _hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def _label(m):
    h = m // 60
    return f"{h % 12 or 12:02d}:{m % 60:02d} {'AM' if h < 12 else 'PM'}"


def _parse_hhmm(s):
    if not isinstance(s, str) or not re.fullmatch(r"\d{2}:\d{2}", s):
        raise BookingError("Time must look like 09:30")
    h, m = int(s[:2]), int(s[3:])
    if h > 23 or m > 59:
        raise BookingError("Invalid time")
    return h * 60 + m


def parse_date(s):
    try:
        return dt.date.fromisoformat(str(s))
    except ValueError:
        raise BookingError("Date must look like 2026-11-20")


def _check_window(date):
    today = dt.date.today()
    if date < today:
        raise BookingError("That date has already passed")
    if date > today + dt.timedelta(days=config.BOOKING_DAYS - 1):
        raise BookingError(f"You can book up to {config.BOOKING_DAYS} days ahead")


def _is_future(date, minutes):
    return dt.datetime.combine(date, dt.time(minutes // 60, minutes % 60)) > dt.datetime.now()


def _get_doctor(c, doctor_id):
    try:
        row = c.execute("SELECT * FROM doctors WHERE id = ? AND active = 1", (int(doctor_id),)).fetchone()
    except (TypeError, ValueError):
        row = None
    if not row:
        raise BookingError("Doctor not found", 404)
    return row


def _free_slots(c, doctor, date):
    """Start times (minutes) that are inside the doctor's schedule, not booked and not in the past."""
    sched = c.execute("SELECT start_time, end_time FROM doctor_schedules WHERE doctor_id = ? AND weekday = ? "
                      "ORDER BY start_time", (doctor["id"], date.weekday())).fetchall()
    booked = {_mins(r["appt_time"]) for r in c.execute(
        "SELECT appt_time FROM appointments WHERE doctor_id = ? AND appt_date = ? AND status = 'booked'",
        (doctor["id"], date.isoformat())).fetchall()}
    now = dt.datetime.now()
    now_min = now.hour * 60 + now.minute if date == now.date() else None
    step, out = doctor["slot_minutes"], []
    for s in sched:
        t, end = _mins(s["start_time"]), _mins(s["end_time"])
        while t + step <= end:
            if t not in booked and (now_min is None or t > now_min):
                out.append(t)
            t += step
    return out


def _appt(r):
    m = _mins(r["appt_time"])
    return {"id": r["id"], "date": r["appt_date"].isoformat(), "date_label": r["appt_date"].strftime("%a, %d %b %Y"),
            "time": _hhmm(m), "time_label": _label(m), "status": r["status"], "doctor": r["doctor"],
            "department": r["department"], "reason": r["reason"]}


# ---------- patient side ----------
def departments():
    with db() as c:
        rows = c.execute(
            "SELECT DISTINCT d.department FROM doctors d WHERE d.active = 1 AND EXISTS "
            "(SELECT 1 FROM doctor_schedules s WHERE s.doctor_id = d.id) ORDER BY d.department").fetchall()
    return [r["department"] for r in rows]


def doctors_in(department):
    with db() as c:
        rows = c.execute(
            "SELECT d.id, d.name, d.department, d.slot_minutes FROM doctors d WHERE d.active = 1 AND d.department = ? "
            "AND EXISTS (SELECT 1 FROM doctor_schedules s WHERE s.doctor_id = d.id) ORDER BY d.name",
            (department,)).fetchall()
    return [dict(r) for r in rows]


def available_dates(doctor_id):
    out, today = [], dt.date.today()
    with db() as c:
        doctor = _get_doctor(c, doctor_id)
        for i in range(config.BOOKING_DAYS):
            day = today + dt.timedelta(days=i)
            n = len(_free_slots(c, doctor, day))
            if n:
                out.append({"date": day.isoformat(), "label": day.strftime("%a, %d %b"), "free": n})
    return out


def free_slots(doctor_id, date_str):
    date = parse_date(date_str)
    _check_window(date)
    with db() as c:
        doctor = _get_doctor(c, doctor_id)
        return [{"time": _hhmm(m), "label": _label(m)} for m in _free_slots(c, doctor, date)]


def book(patient, doctor_id, date_str, time_str, reason=""):
    date, minutes = parse_date(date_str), _parse_hhmm(time_str)
    _check_window(date)
    reason = str(reason or "").strip()[:200]
    with db() as c:
        doctor = _get_doctor(c, doctor_id)
        if minutes not in _free_slots(c, doctor, date):
            raise BookingError("That time is not available. Please pick another slot.", 409)

        now = dt.datetime.now()
        upcoming = c.execute(
            "SELECT COUNT(*) AS n FROM appointments WHERE patient_id = ? AND status = 'booked' "
            "AND (appt_date > ? OR (appt_date = ? AND appt_time > ?))",
            (patient["id"], now.date().isoformat(), now.date().isoformat(), now.strftime("%H:%M:%S"))).fetchone()["n"]
        if upcoming >= config.MAX_ACTIVE_APPOINTMENTS:
            raise BookingError(f"You already have {upcoming} upcoming appointments. Please cancel one first.", 409)

        clash = c.execute("SELECT 1 AS x FROM appointments WHERE patient_id = ? AND appt_date = ? AND appt_time = ? "
                          "AND status = 'booked'", (patient["id"], date.isoformat(), _hhmm(minutes))).fetchone()
        if clash:
            raise BookingError("You already have an appointment at that time.", 409)

        try:
            cur = c.execute(
                "INSERT INTO appointments (patient_id, doctor_id, appt_date, appt_time, reason, status, slot_key, created_at) "
                "VALUES (?,?,?,?,?,'booked',?,?)",
                (patient["id"], doctor["id"], date.isoformat(), _hhmm(minutes), reason,
                 f"{doctor['id']}|{date.isoformat()}|{_hhmm(minutes)}", _now_iso()))
        except IntegrityError:
            raise BookingError("Sorry, someone just booked that slot. Please pick another time.", 409)
        appt_id = cur.lastrowid
    return {"id": appt_id, "doctor": doctor["name"], "department": doctor["department"],
            "date": date.isoformat(), "date_label": date.strftime("%a, %d %b %Y"),
            "time": _hhmm(minutes), "time_label": _label(minutes)}


def my_appointments(patient_id):
    with db() as c:
        rows = c.execute(
            "SELECT a.id, a.appt_date, a.appt_time, a.reason, a.status, d.name AS doctor, d.department "
            "FROM appointments a JOIN doctors d ON d.id = a.doctor_id WHERE a.patient_id = ? "
            "ORDER BY a.appt_date DESC, a.appt_time DESC LIMIT 100", (patient_id,)).fetchall()
    items = []
    for r in rows:
        a = _appt(r)
        a["can_cancel"] = r["status"] == "booked" and _is_future(r["appt_date"], _mins(r["appt_time"]))
        items.append(a)
    upcoming = sorted([a for a in items if a["status"] == "booked" and a["can_cancel"]],
                      key=lambda a: (a["date"], a["time"]))
    others = [a for a in items if a not in upcoming]
    return upcoming + others


def cancel(appointment_id, patient_id=None):
    """Patients cancel their own future appointments; staff (patient_id=None) can cancel any booked one."""
    with db() as c:
        sql, args = "SELECT * FROM appointments WHERE id = ?", [appointment_id]
        if patient_id is not None:
            sql, args = sql + " AND patient_id = ?", args + [patient_id]
        row = c.execute(sql, args).fetchone()
        if not row:
            raise BookingError("Appointment not found", 404)
        if row["status"] != "booked":
            raise BookingError("This appointment is already cancelled", 409)
        if patient_id is not None and not _is_future(row["appt_date"], _mins(row["appt_time"])):
            raise BookingError("Past appointments cannot be cancelled", 409)
        c.execute("UPDATE appointments SET status = 'cancelled', slot_key = NULL, cancelled_at = ? WHERE id = ?",
                  (_now_iso(), appointment_id))


# ---------- staff side ----------
def list_doctors():
    with db() as c:
        docs = c.execute("SELECT id, name, department, slot_minutes FROM doctors WHERE active = 1 "
                         "ORDER BY department, name").fetchall()
        scheds = c.execute("SELECT id, doctor_id, weekday, start_time, end_time FROM doctor_schedules "
                           "ORDER BY weekday, start_time").fetchall()
    out = []
    for d in docs:
        d = dict(d)
        d["schedules"] = [{"id": s["id"], "weekday": s["weekday"], "day": WEEKDAYS[s["weekday"]],
                           "start": _hhmm(_mins(s["start_time"])), "end": _hhmm(_mins(s["end_time"]))}
                          for s in scheds if s["doctor_id"] == d["id"]]
        out.append(d)
    return out


def add_doctor(name, department, slot_minutes):
    name, department = str(name or "").strip(), str(department or "").strip()
    if not 2 <= len(name) <= 100 or not 2 <= len(department) <= 80:
        raise BookingError("Enter the doctor name and the department")
    try:
        slot_minutes = int(slot_minutes)
    except (TypeError, ValueError):
        slot_minutes = 0
    if slot_minutes not in SLOT_CHOICES:
        raise BookingError("Slot length must be one of " + ", ".join(map(str, SLOT_CHOICES)) + " minutes")
    with db() as c:
        return c.execute("INSERT INTO doctors (name, department, slot_minutes, created_at) VALUES (?,?,?,?)",
                         (name, department, slot_minutes, _now_iso())).lastrowid


def remove_doctor(doctor_id):
    now = dt.datetime.now()
    with db() as c:
        if not c.execute("SELECT 1 AS x FROM doctors WHERE id = ? AND active = 1", (doctor_id,)).fetchone():
            raise BookingError("Doctor not found", 404)
        n = c.execute(
            "SELECT COUNT(*) AS n FROM appointments WHERE doctor_id = ? AND status = 'booked' "
            "AND (appt_date > ? OR (appt_date = ? AND appt_time > ?))",
            (doctor_id, now.date().isoformat(), now.date().isoformat(), now.strftime("%H:%M:%S"))).fetchone()["n"]
        if n:
            raise BookingError(f"This doctor has {n} upcoming appointment(s). Cancel them first.", 409)
        c.execute("UPDATE doctors SET active = 0 WHERE id = ?", (doctor_id,))


def add_schedule(doctor_id, weekday, start, end):
    try:
        weekday = int(weekday)
    except (TypeError, ValueError):
        weekday = -1
    if not 0 <= weekday <= 6:
        raise BookingError("Choose a weekday")
    s, e = _parse_hhmm(start), _parse_hhmm(end)
    with db() as c:
        doc = c.execute("SELECT slot_minutes FROM doctors WHERE id = ? AND active = 1", (doctor_id,)).fetchone()
        if not doc:
            raise BookingError("Doctor not found", 404)
        if e <= s or e - s < doc["slot_minutes"]:
            raise BookingError("End time must be after the start time, with room for at least one slot")
        for r in c.execute("SELECT start_time, end_time FROM doctor_schedules WHERE doctor_id = ? AND weekday = ?",
                           (doctor_id, weekday)).fetchall():
            if s < _mins(r["end_time"]) and e > _mins(r["start_time"]):
                raise BookingError("This overlaps an existing time on the same day")
        return c.execute("INSERT INTO doctor_schedules (doctor_id, weekday, start_time, end_time) VALUES (?,?,?,?)",
                         (doctor_id, weekday, _hhmm(s), _hhmm(e))).lastrowid


def remove_schedule(schedule_id):
    with db() as c:
        c.execute("DELETE FROM doctor_schedules WHERE id = ?", (schedule_id,))


def list_appointments(date_from=None, status=None):
    date_from = date_from or dt.date.today()
    sql = ("SELECT a.id, a.appt_date, a.appt_time, a.reason, a.status, d.name AS doctor, d.department, "
           "u.full_name, u.phone, u.username FROM appointments a "
           "JOIN doctors d ON d.id = a.doctor_id JOIN users u ON u.id = a.patient_id WHERE a.appt_date >= ?")
    args = [date_from.isoformat()]
    if status in ("booked", "cancelled"):
        sql += " AND a.status = ?"
        args.append(status)
    sql += " ORDER BY a.appt_date, a.appt_time LIMIT 300"
    with db() as c:
        rows = c.execute(sql, args).fetchall()
    out = []
    for r in rows:
        a = _appt(r)
        a.update(patient=r["full_name"], phone=r["phone"], username=r["username"])
        out.append(a)
    return out


def list_patients():
    with db() as c:
        rows = c.execute(
            "SELECT u.full_name, u.username, u.phone, u.created_at, "
            "(SELECT COUNT(*) FROM appointments a WHERE a.patient_id = u.id AND a.status = 'booked') AS booked "
            "FROM users u ORDER BY u.id DESC").fetchall()
    return [dict(r) for r in rows]
