"""Optional demo data (fictional doctors) so you can try booking straight away.
Run once:  python seed_demo.py   (does nothing if doctors already exist)"""
import auth
import booking
from db import db

auth.init_db()
booking.init_booking()
with db() as c:
    if c.execute("SELECT COUNT(*) AS n FROM doctors").fetchone()["n"]:
        raise SystemExit("Doctors already exist. Nothing added.")

DEMO = [  # name, department, slot minutes, [(weekdays 0=Mon..6=Sun), start, end]
    ("Dr. Ramesh Kumar", "General Medicine", 30, [((0, 1, 2, 3, 4, 5), "09:00", "13:00")]),
    ("Dr. Priya Nair", "Cardiology", 30, [((0, 2, 4), "10:00", "14:00")]),
    ("Dr. Arjun Mehta", "Dermatology", 20, [((1, 3), "14:00", "17:00"), ((5,), "09:00", "12:00")]),
    ("Dr. Kavitha Rao", "Pediatrics", 20, [((0, 1, 2, 3, 4), "09:00", "12:00"), ((0, 1, 2, 3, 4), "16:00", "18:00")]),
    ("Dr. Suresh Babu", "Orthopedics", 30, [((1, 3, 5), "10:00", "13:00")]),
]
for name, dept, step, blocks in DEMO:
    doc_id = booking.add_doctor(name, dept, step)
    for days, start, end in blocks:
        for day in days:
            booking.add_schedule(doc_id, day, start, end)
print(f"Added {len(DEMO)} demo doctors with weekly schedules.")
