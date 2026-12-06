# Hospital Appointment Booking (Python + Flask + MySQL)

Patients register, log in and book a doctor through a button-driven chat. Hospital staff manage doctors,
weekly schedules and all appointments from a staff panel. Backend: Python + Flask. Database: MySQL.

## Setup (one time)
1. Install MySQL Server (Windows: MySQL Installer or XAMPP).
2. Run `setup_mysql.sql` in MySQL Workbench (creates database `hospital_booking` and user `hbuser`; change the password inside).
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env`, then set SECRET_KEY, ADMIN_SIGNUP_CODE and the MYSQL_* values.
   Generate a key: `python -c "import secrets; print(secrets.token_hex(32))"`
5. `python check_db.py` should print "Connected to MySQL ...".
6. `python seed_demo.py` (optional) adds 5 fictional demo doctors with weekly schedules.
7. `python app.py` and open http://127.0.0.1:5000

## How to use
- **Staff:** /register -> "Hospital staff" -> enter the ADMIN_SIGNUP_CODE -> log in -> /admin.
  Add doctors (name, department, slot length), then add weekly times for each doctor.
- **Patient:** /register -> "Patient" (full name and phone are required) -> log in -> chat buttons:
  Book appointment -> department -> doctor -> date -> time -> confirm. Also: My appointments, Cancel, Emergency help.
- Typed messages are understood too: "doctor paakkanum", "cancel my booking", "I have chest pain" (shows emergency help).

## Database (MySQL)
| Table | Purpose |
|---|---|
| `users` | Patients: username, hashed password, full name, phone |
| `admins` | Hospital staff (separate table) |
| `doctors` | Name, department, slot length, active flag |
| `doctor_schedules` | Weekly working times per doctor (weekday, start, end) |
| `appointments` | Patient, doctor, date, time, status (booked / cancelled) |

## Booking rules (enforced on the server)
- A slot can only be booked once: the database itself blocks a double booking, even when many people click at the same moment.
- A cancelled slot becomes free again.
- Past times and dates beyond BOOKING_DAYS (default 14) are refused.
- A patient cannot hold two appointments at the same time, and has at most MAX_ACTIVE_APPOINTMENTS (default 5) upcoming ones.
- Patients can cancel only their own future appointments. Staff can cancel any.
- A doctor with upcoming appointments cannot be removed; overlapping schedule times are refused.

## Security
Hashed passwords, JWT tokens (sent as a Bearer header on every API call), roles (patient pages and APIs are closed to staff and
the other way round), CSP headers, and all text is rendered with textContent (no HTML injection).

## Limits (read before real use)
- This is a learning project. Real patient data needs privacy compliance (consent, encryption, audit logs, DPDP Act / HIPAA).
- The bot does not give medical advice or diagnose. Emergency words only show the emergency number (EMERGENCY_NUMBER, default 108).
- Times use the server's local time zone. There are no SMS/email reminders, payments or "reschedule" button (cancel and book again).
- Doctors in `seed_demo.py` are fictional.
- Before going live: HTTPS (COOKIE_SECURE=1), login rate limiting, a production server (gunicorn), backups.



