import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent

HOSPITAL_NAME = os.getenv("HOSPITAL_NAME", "City Care Hospital")
EMERGENCY_NUMBER = os.getenv("EMERGENCY_NUMBER", "108")
BOOKING_DAYS = int(os.getenv("BOOKING_DAYS", "14"))                   # how far ahead patients can book
MAX_ACTIVE_APPOINTMENTS = int(os.getenv("MAX_ACTIVE_APPOINTMENTS", "5"))  # upcoming bookings per patient

# MySQL
MYSQL_HOST = os.getenv("MYSQL_HOST", "192.168.23.152")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "hospital_booking")

# Auth
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)
    print("WARNING: SECRET_KEY not set. Using a temporary key; all logins reset on restart.")
ADMIN_SIGNUP_CODE = os.getenv("ADMIN_SIGNUP_CODE", "")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "8"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"
