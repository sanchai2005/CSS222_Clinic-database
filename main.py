"""
Clinic Patient Appointment Management System
Subject: CSS222 Database Systems Project
FastAPI Web Application with MySQL Database & Full CRUD Operations
"""

import os
import re
from datetime import date, datetime, time, timedelta
from typing import Optional, List
from fastapi import FastAPI, Request, HTTPException, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, field_validator

from database.db import engine, query_all, query_one, execute, execute_delete_or_update

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(
    title="Primary Healthcare Clinic Management",
    description="Web system for Clinic Patient Appointments & Medical Records (CSS222)",
    version="1.0.0"
)

# Mount Static Files & Templates
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))


def format_clock(value):
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds()) % 86400
        return f"{seconds // 3600:02}:{seconds // 60 % 60:02}"
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, str):
        return value[:5]
    raise TypeError(f"Unsupported appointment time type: {type(value).__name__}")


templates.env.filters["clock"] = format_clock


def patient_phone_search_condition(alias: str, term: str):
    conditions = [f"{alias}.Patient_phone LIKE %s"]
    params = [f"%{term}%"]
    digits = re.sub(r"\D", "", term)
    if digits and not re.match(r"^HN[-#\s]*", term, flags=re.IGNORECASE):
        normalized_phone = (
            f"REPLACE(REPLACE(REPLACE(REPLACE(REPLACE({alias}.Patient_phone, '-', ''), "
            "' ', ''), '+', ''), '(', ''), ')', '')"
        )
        conditions.append(f"{normalized_phone} LIKE %s")
        params.append(f"%{digits}%")
    return "(" + " OR ".join(conditions) + ")", params


# --- Helper Pydantic Models for JSON Requests ---
def _empty_to_none(v):
    if v == "" or v is None:
        return None
    return v


class AppointmentCreate(BaseModel):
    patient_id: int
    doctor_id: int
    nurse_id: Optional[int] = None
    appointment_date: str
    appointment_time: str
    duration: int = 15
    status: str = "Scheduled"

    @field_validator("nurse_id", mode="before")
    @classmethod
    def clean_nurse_id(cls, v):
        return _empty_to_none(v)


class AppointmentUpdate(BaseModel):
    patient_id: int
    doctor_id: int
    nurse_id: Optional[int] = None
    appointment_date: str
    appointment_time: str
    duration: int = 15
    status: str

    @field_validator("nurse_id", mode="before")
    @classmethod
    def clean_nurse_id(cls, v):
        return _empty_to_none(v)


class OnlineBookingCreate(BaseModel):
    mode: str = "existing"  # "existing" or "new"
    patient_id: Optional[int] = None
    patient_name: Optional[str] = None
    patient_birthdate: Optional[str] = None
    patient_address: Optional[str] = None
    phone1: Optional[str] = None
    phone2: Optional[str] = None
    doctor_id: int
    appointment_date: str
    appointment_time: str
    duration: int = 30

    @field_validator("patient_id", mode="before")
    @classmethod
    def clean_patient_id(cls, v):
        return _empty_to_none(v)


class StatusUpdate(BaseModel):
    status: str

class PatientCreate(BaseModel):
    patient_name: str
    patient_birthdate: str
    patient_address: str
    phone1: str
    phone2: Optional[str] = None

class PatientUpdate(BaseModel):
    patient_name: str
    patient_birthdate: str
    patient_address: str
    phones: Optional[str] = None
    primary_phone: Optional[str] = None
    secondary_phones: Optional[str] = None

class TreatmentCreate(BaseModel):
    patient_id: int
    doctor_id: int
    symptom: str
    diagnosis: str
    appointment_id: Optional[int] = None

    @field_validator("appointment_id", mode="before")
    @classmethod
    def clean_app_id(cls, v):
        return _empty_to_none(v)

class TreatmentUpdate(BaseModel):
    symptom: str
    diagnosis: str

class StaffCreate(BaseModel):
    doctor_name: Optional[str] = None
    nurse_name: Optional[str] = None
    doctor_time: Optional[str] = None
    nurse_time: Optional[str] = None
    phones: Optional[str] = None
    primary_phone: Optional[str] = None
    secondary_phones: Optional[str] = None


def normalize_phone_entries(
    primary_phone: Optional[str],
    secondary_phones: Optional[str],
    legacy_phones: Optional[str] = None,
) -> list[tuple[str, bool]]:
    if primary_phone is None and secondary_phones is None:
        values = [phone.strip() for phone in (legacy_phones or "").split(",") if phone.strip()]
        entries = [(phone, index == 0) for index, phone in enumerate(values)]
    else:
        entries = []
        if primary_phone and primary_phone.strip():
            entries.append((primary_phone.strip(), True))
        if secondary_phones:
            entries.extend(
                (phone.strip(), False)
                for phone in secondary_phones.split(",")
                if phone.strip()
            )

    unique_entries = []
    seen = set()
    for phone, is_primary in entries:
        if phone not in seen:
            unique_entries.append((phone, is_primary))
            seen.add(phone)
    return unique_entries


def insert_phone_entries(conn, table: str, phone_column: str, owner_column: str, owner_id: int, entries):
    for phone, is_primary in entries:
        conn.exec_driver_sql(
            f"INSERT INTO {table} ({phone_column}, {owner_column}, Is_primary) VALUES (%s, %s, %s)",
            (phone, owner_id, is_primary)
        )


# ====================================================================
# Schedule Parsing & Conflict Checking Helpers (Walk-in & Online)
# ====================================================================

THAI_DAY_MAP = {
    "จันทร์": 0, "จ.": 0, "mon": 0, "monday": 0,
    "อังคาร": 1, "อ.": 1, "tue": 1, "tuesday": 1,
    "พุธ": 2, "พ.": 2, "wed": 2, "wednesday": 2,
    "พฤหัสบดี": 3, "พฤหัส": 3, "พฤ.": 3, "thu": 3, "thursday": 3,
    "ศุกร์": 4, "ศ.": 4, "fri": 4, "friday": 4,
    "เสาร์": 5, "ส.": 5, "sat": 5, "saturday": 5,
    "อาทิตย์": 6, "อา.": 6, "sun": 6, "sunday": 6,
}

THAI_DAY_NAMES = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]


def to_minutes(value) -> int:
    """Convert timedelta, time, or 'HH:MM[:SS]' string to integer minutes since 00:00."""
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds()) % 86400
        return seconds // 60
    if isinstance(value, time):
        return value.hour * 60 + value.minute
    if isinstance(value, str):
        parts = value.strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])
    raise ValueError(f"Unsupported time value: {value}")


def minutes_to_hhmm(minutes: int) -> str:
    h = (minutes // 60) % 24
    m = minutes % 60
    return f"{h:02d}:{m:02d}"


def normalize_time_str(time_str: str) -> str:
    """Normalize 'HH:MM' or 'HH:MM:SS' into 'HH:MM:SS'."""
    mins = to_minutes(time_str)
    return f"{mins // 60:02d}:{mins % 60:02d}:00"


def parse_doctor_schedule(doctor_time: str) -> dict:
    """
    Parse Doctor_time string such as:
    - 'จันทร์ - ศุกร์ 09:00 - 16:00'
    - 'จันทร์, พุธ, ศุกร์ 13:00 - 20:00'
    - 'พฤหัสบดี - อาทิตย์ 08:30 - 15:30'
    - 'ทุกวัน 16:00 - 20:30'
    """
    text = (doctor_time or "").strip()
    time_match = re.search(r"(\d{1,2})[:.](\d{2})\s*[-–ถึง]\s*(\d{1,2})[:.](\d{2})", text)
    if time_match:
        start_min = int(time_match.group(1)) * 60 + int(time_match.group(2))
        end_min = int(time_match.group(3)) * 60 + int(time_match.group(4))
        day_part = text[:time_match.start()]
    else:
        start_min, end_min = 9 * 60, 17 * 60
        day_part = text

    days = set()
    if "ทุกวัน" in day_part or "daily" in day_part.lower():
        days = {0, 1, 2, 3, 4, 5, 6}
    else:
        tokens = re.findall(
            r"(พฤหัสบดี|พฤหัส|จันทร์|อังคาร|อาทิตย์|พุธ|ศุกร์|เสาร์|พฤ\.|อา\.|จ\.|อ\.|พ\.|ศ\.|ส\.|"
            r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun|-|–|ถึง|,)",
            day_part,
            flags=re.IGNORECASE,
        )
        i = 0
        while i < len(tokens):
            tok = tokens[i].lower()
            if tok in THAI_DAY_MAP:
                d_start = THAI_DAY_MAP[tok]
                if i + 2 < len(tokens) and tokens[i + 1] in ("-", "–", "ถึง") and tokens[i + 2].lower() in THAI_DAY_MAP:
                    d_end = THAI_DAY_MAP[tokens[i + 2].lower()]
                    if d_start <= d_end:
                        for d in range(d_start, d_end + 1):
                            days.add(d)
                    else:
                        for d in range(d_start, d_end + 8):
                            days.add(d % 7)
                    i += 3
                    continue
                days.add(d_start)
            i += 1

    if not days:
        days = {0, 1, 2, 3, 4, 5, 6}

    return {
        "days": days,
        "start_min": start_min,
        "end_min": end_min,
        "start_str": minutes_to_hhmm(start_min),
        "end_str": minutes_to_hhmm(end_min),
    }


def check_conflict_in_conn(
    conn,
    doctor_id: int,
    patient_id: int,
    app_date: str,
    start_min: int,
    duration: int,
    exclude_app_id: Optional[int] = None,
) -> Optional[str]:
    """
    Check inside an active DB transaction whether the requested slot overlaps
    with an existing non-cancelled appointment for the same doctor or same patient.
    """
    end_min = start_min + duration

    # 1. Check Doctor overlap (with row lock FOR UPDATE to prevent race conditions)
    doc_sql = """
        SELECT Appointment_id, Appointment_time, Duration, Nurse_id
        FROM Appointment
        WHERE Doctor_id = %s AND Appointment_Date = %s AND Status != 'Cancelled'
    """
    doc_params: list = [doctor_id, app_date]
    if exclude_app_id is not None:
        doc_sql += " AND Appointment_id != %s"
        doc_params.append(exclude_app_id)
    doc_sql += " FOR UPDATE"

    doc_rows = conn.exec_driver_sql(doc_sql, tuple(doc_params)).mappings().all()
    for row in doc_rows:
        ex_start = to_minutes(row["Appointment_time"])
        ex_end = ex_start + int(row["Duration"])
        if start_min < ex_end and end_min > ex_start:
            channel_label = "Walk-in" if row["Nurse_id"] is not None else "ออนไลน์"
            return (
                f"คิวแพทย์ชนกัน! แพทย์มีนัดหมาย #{row['Appointment_id']} ({channel_label}) "
                f"เวลา {minutes_to_hhmm(ex_start)} - {minutes_to_hhmm(ex_end)} น. อยู่แล้ว"
            )

    # 2. Check Patient overlap (same patient cannot be in two rooms at once)
    pat_sql = """
        SELECT Appointment_id, Appointment_time, Duration
        FROM Appointment
        WHERE Patient_id = %s AND Appointment_Date = %s AND Status != 'Cancelled'
    """
    pat_params: list = [patient_id, app_date]
    if exclude_app_id is not None:
        pat_sql += " AND Appointment_id != %s"
        pat_params.append(exclude_app_id)

    pat_rows = conn.exec_driver_sql(pat_sql, tuple(pat_params)).mappings().all()
    for row in pat_rows:
        ex_start = to_minutes(row["Appointment_time"])
        ex_end = ex_start + int(row["Duration"])
        if start_min < ex_end and end_min > ex_start:
            return (
                f"เวลาซ้ำซ้อน! คนไข้รายนี้มีคิวนัด #{row['Appointment_id']} "
                f"เวลา {minutes_to_hhmm(ex_start)} - {minutes_to_hhmm(ex_end)} น. ในวันเดียวกันแล้ว"
            )

    return None


def build_doctor_availability(doctor_row: dict, target_date_str: str, duration: int = 30) -> dict:
    """Build available and booked time slots for a doctor on a given date."""
    target_dt = datetime.strptime(target_date_str, "%Y-%m-%d").date()
    weekday = target_dt.weekday()
    schedule = parse_doctor_schedule(doctor_row["Doctor_time"])
    works_today = weekday in schedule["days"]

    existing_rows = query_all(
        """
        SELECT a.Appointment_id, a.Appointment_time, a.Duration, a.Status, a.Nurse_id,
               p.Patient_name
        FROM Appointment a
        JOIN Patient p ON a.Patient_id = p.Patient_id
        WHERE a.Doctor_id = %s AND a.Appointment_Date = %s AND a.Status != 'Cancelled'
        ORDER BY a.Appointment_time ASC
        """,
        (doctor_row["Doctor_id"], target_date_str),
    )

    booked_intervals = []
    for r in existing_rows:
        s_min = to_minutes(r["Appointment_time"])
        e_min = s_min + int(r["Duration"])
        booked_intervals.append({
            "appointment_id": r["Appointment_id"],
            "start_min": s_min,
            "end_min": e_min,
            "start": minutes_to_hhmm(s_min),
            "end": minutes_to_hhmm(e_min),
            "status": r["Status"],
            "channel": "walkin" if r["Nurse_id"] is not None else "online",
        })

    now_dt = datetime.now()
    is_today = target_dt == now_dt.date()
    is_past_date = target_dt < now_dt.date()
    now_min = now_dt.hour * 60 + now_dt.minute

    slots = []
    if works_today and not is_past_date:
        step = 15 if duration == 15 else 30
        cur = schedule["start_min"]
        while cur + duration <= schedule["end_min"]:
            slot_end = cur + duration
            is_past_time = is_today and cur <= now_min
            overlapping = next(
                (b for b in booked_intervals if cur < b["end_min"] and slot_end > b["start_min"]),
                None,
            )
            if overlapping:
                reason = "booked"
                available = False
            elif is_past_time:
                reason = "past"
                available = False
            else:
                reason = "available"
                available = True

            slots.append({
                "time": minutes_to_hhmm(cur),
                "end_time": minutes_to_hhmm(slot_end),
                "available": available,
                "reason": reason,
            })
            cur += step

    return {
        "doctor_id": doctor_row["Doctor_id"],
        "doctor_name": doctor_row["Doctor_name"],
        "doctor_time": doctor_row["Doctor_time"],
        "date": target_date_str,
        "weekday_thai": THAI_DAY_NAMES[weekday],
        "works_on_date": works_today,
        "is_past_date": is_past_date,
        "shift_start": schedule["start_str"],
        "shift_end": schedule["end_str"],
        "duration": duration,
        "slots": slots,
        "booked_ranges": [
            {
                "start": b["start"],
                "end": b["end"],
                "status": b["status"],
                "channel": b["channel"],
            }
            for b in booked_intervals
        ],
    }

def is_nurse_on_duty(nurse_time: str, now_dt: Optional[datetime] = None) -> bool:
    """Check whether current time falls within the nurse's Nurse_time shift range."""
    if now_dt is None:
        now_dt = datetime.now()
    text = (nurse_time or "").strip()
    m = re.search(r"(\d{1,2})[:.](\d{2})\s*[-–ถึง]\s*(\d{1,2})[:.](\d{2})", text)
    if not m:
        return True
    start_min = int(m.group(1)) * 60 + int(m.group(2))
    end_min = int(m.group(3)) * 60 + int(m.group(4))
    cur_min = now_dt.hour * 60 + now_dt.minute
    if start_min <= end_min:
        return start_min <= cur_min <= end_min
    # Overnight shift (e.g. 22:00 - 06:00)
    return cur_min >= start_min or cur_min <= end_min


def get_common_context():
    """Fetches common lookup lists for modals and headers"""
    docs = query_all("SELECT Doctor_id, Doctor_name, Doctor_time FROM Doctor ORDER BY Doctor_id ASC")
    raw_nurses = query_all("SELECT Nurse_id, Nurse_name, Nurse_time FROM Nurse ORDER BY Nurse_id ASC")
    now_dt = datetime.now()
    nurses = []
    for n in raw_nurses:
        n_dict = dict(n)
        n_dict["on_duty"] = is_nurse_on_duty(n.get("Nurse_time", ""), now_dt)
        nurses.append(n_dict)
    nurses.sort(key=lambda item: (not item["on_duty"], item["Nurse_id"]))

    patients = query_all("""
        SELECT p.Patient_id, p.Patient_name, 
               (SELECT Patient_phone FROM PatientPhone
                WHERE Patient_id = p.Patient_id
                ORDER BY Is_primary DESC, Patient_phone ASC
                LIMIT 1) AS Patient_phone,
               (SELECT GROUP_CONCAT(Patient_phone ORDER BY Is_primary DESC, Patient_phone ASC)
                FROM PatientPhone
                WHERE Patient_id = p.Patient_id) AS Patient_phones
        FROM Patient p 
        ORDER BY p.Patient_name ASC
    """)
    today_str = date.today().strftime("%Y-%m-%d")
    return {
        "global_doctors": docs,
        "global_nurses": nurses,
        "global_patients": patients,
        "today_date": today_str,
    }

# ====================================================================
# HTML Web Pages
# ====================================================================

@app.get("/", response_class=HTMLResponse)
def dashboard_page(request: Request):
    ctx = get_common_context()
    today_str = ctx["today_date"]

    # Summary Stats
    p_count = query_one("SELECT COUNT(*) as count FROM Patient")["count"]
    pp_count = query_one("SELECT COUNT(*) as count FROM PatientPhone")["count"]
    tr_count = query_one("SELECT COUNT(*) as count FROM Treatment")["count"]
    d_count = query_one("SELECT COUNT(*) as count FROM Doctor")["count"]
    n_count = query_one("SELECT COUNT(*) as count FROM Nurse")["count"]

    today_apps = query_one("SELECT COUNT(*) as count FROM Appointment WHERE Appointment_Date = %s", (today_str,))["count"]
    today_active = query_one("SELECT COUNT(*) as count FROM Appointment WHERE Appointment_Date = %s AND Status IN ('Scheduled', 'In-Progress')", (today_str,))["count"]

    # Today's Appointments List
    today_list = query_all("""
        SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration,
               p.Patient_id, p.Patient_name,
               (SELECT Patient_phone FROM PatientPhone
                WHERE Patient_id = p.Patient_id
                ORDER BY Is_primary DESC, Patient_phone ASC
                LIMIT 1) as Patient_phone,
               d.Doctor_name,
               n.Nurse_name,
               t.Treatment_id
        FROM Appointment a
        JOIN Patient p ON a.Patient_id = p.Patient_id
        JOIN Doctor d ON a.Doctor_id = d.Doctor_id
        LEFT JOIN Nurse n ON a.Nurse_id = n.Nurse_id
        LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
        WHERE a.Appointment_Date = %s
        ORDER BY a.Appointment_time ASC
    """, (today_str,))

    # If today's list is empty in mock data, pick the latest active date to show
    if not today_list:
        latest_date_row = query_one("SELECT Appointment_Date FROM Appointment ORDER BY Appointment_Date DESC LIMIT 1")
        if latest_date_row:
            active_date = latest_date_row["Appointment_Date"]
            today_list = query_all("""
                SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration,
                       p.Patient_id, p.Patient_name,
                       (SELECT Patient_phone FROM PatientPhone
                        WHERE Patient_id = p.Patient_id
                        ORDER BY Is_primary DESC, Patient_phone ASC
                        LIMIT 1) as Patient_phone,
                       d.Doctor_name,
                       n.Nurse_name,
                       t.Treatment_id
                FROM Appointment a
                JOIN Patient p ON a.Patient_id = p.Patient_id
                JOIN Doctor d ON a.Doctor_id = d.Doctor_id
                LEFT JOIN Nurse n ON a.Nurse_id = n.Nurse_id
                LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
                WHERE a.Appointment_Date = %s
                ORDER BY a.Appointment_time ASC
                LIMIT 15
            """, (active_date,))
            today_apps = len(today_list)
            today_active = sum(1 for item in today_list if item["Status"] in ('Scheduled', 'In-Progress'))
            display_date = f"{active_date} (คิวล่าสุดในระบบ)"
        else:
            display_date = today_str
    else:
        display_date = today_str

    # Recent Treatments
    recent_treatments = query_all("""
        SELECT t.Treatment_id, t.Diagnosis, t.Symptom, t.Appointment_id,
               p.Patient_name, d.Doctor_name
        FROM Treatment t
        JOIN Patient p ON t.Patient_id = p.Patient_id
        JOIN Doctor d ON t.Doctor_id = d.Doctor_id
        ORDER BY t.Treatment_id DESC
        LIMIT 6
    """)

    context = {
        "request": request,
        "active_page": "dashboard",
        **ctx,
        "today_formatted": display_date,
        "stats": {
            "total_patients": p_count,
            "total_phones": pp_count,
            "total_treatments": tr_count,
            "total_doctors": d_count,
            "total_nurses": n_count,
            "today_apps": today_apps,
            "today_active": today_active,
        },
        "today_appointments": today_list,
        "recent_treatments": recent_treatments,
    }
    return templates.TemplateResponse(request=request, name="index.html", context=context)

@app.get("/appointments", response_class=HTMLResponse)
def appointments_page(
    request: Request,
    date: Optional[str] = None,
    status: Optional[str] = None,
    doctor_id: Optional[str] = None,
    channel: Optional[str] = None,
    patient_q: Optional[str] = None,
    patient_id: Optional[int] = None,
):
    ctx = get_common_context()
    sql = """
        SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration,
               a.Patient_id, a.Doctor_id, a.Nurse_id,
               p.Patient_name,
               (SELECT Patient_phone FROM PatientPhone
                WHERE Patient_id = p.Patient_id
                ORDER BY Is_primary DESC, Patient_phone ASC
                LIMIT 1) as Patient_phone,
               d.Doctor_name,
               n.Nurse_name,
               t.Treatment_id
        FROM Appointment a
        JOIN Patient p ON a.Patient_id = p.Patient_id
        JOIN Doctor d ON a.Doctor_id = d.Doctor_id
        LEFT JOIN Nurse n ON a.Nurse_id = n.Nurse_id
        LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
        WHERE 1=1
    """
    params = []
    if date:
        sql += " AND a.Appointment_Date = %s"
        params.append(date)
    if status:
        sql += " AND a.Status = %s"
        params.append(status)
    if doctor_id:
        sql += " AND a.Doctor_id = %s"
        params.append(int(doctor_id))
    if patient_q and patient_q.strip():
        term = patient_q.strip()
        hn_clean = re.sub(r"^HN[-#\s]*", "", term, flags=re.IGNORECASE)
        phone_condition, phone_params = patient_phone_search_condition("pp", term)
        sql += f""" AND (
            p.Patient_name LIKE %s
            OR EXISTS (
                SELECT 1 FROM PatientPhone pp
                WHERE pp.Patient_id = p.Patient_id AND {phone_condition}
            )"""
        params.append(f"%{term}%")
        params.extend(phone_params)
        if hn_clean.isdigit():
            sql += " OR p.Patient_id = %s"
            params.append(int(hn_clean))
        sql += ")"
    if patient_id:
        sql += " AND p.Patient_id = %s"
        params.append(patient_id)
    if channel == "walkin":
        sql += " AND a.Nurse_id IS NOT NULL"
    elif channel == "online":
        sql += " AND a.Nurse_id IS NULL"

    sql += " ORDER BY a.Appointment_Date DESC, a.Appointment_time ASC LIMIT 200"
    appointments = query_all(sql, tuple(params))

    context = {
        "request": request,
        "active_page": "appointments",
        **ctx,
        "appointments": appointments,
        "selected_date": date or "",
        "selected_status": status or "",
        "selected_doctor": doctor_id or "",
        "selected_channel": channel or "",
        "patient_query": patient_q or "",
        "selected_patient_id": patient_id or "",
    }
    return templates.TemplateResponse(request=request, name="appointments.html", context=context)


@app.get("/online-booking", response_class=HTMLResponse)
def online_booking_page(request: Request):
    """Dedicated patient self-service online booking portal."""
    docs = query_all("SELECT Doctor_id, Doctor_name, Doctor_time FROM Doctor ORDER BY Doctor_id ASC")
    today_str = date.today().strftime("%Y-%m-%d")
    context = {
        "request": request,
        "active_page": "online_booking",
        "doctors": docs,
        "today_date": today_str,
    }
    return templates.TemplateResponse(request=request, name="online_booking.html", context=context)

@app.get("/patients", response_class=HTMLResponse)
def patients_page(request: Request, q: Optional[str] = None):
    ctx = get_common_context()
    today = date.today()

    sql = """
        SELECT p.Patient_id, p.Patient_name, p.Patient_BirthDate, p.Patient_address,
               MAX(CASE WHEN pp.Is_primary = 1 THEN pp.Patient_phone END) AS primary_phone,
               GROUP_CONCAT(
                   CASE WHEN pp.Is_primary = 0 THEN pp.Patient_phone END
                   ORDER BY pp.Patient_phone ASC
               ) AS other_phones,
               (SELECT COUNT(*) FROM Appointment WHERE Patient_id = p.Patient_id) as app_count,
               (SELECT COUNT(*) FROM Treatment WHERE Patient_id = p.Patient_id) as treat_count
        FROM Patient p
        LEFT JOIN PatientPhone pp ON p.Patient_id = pp.Patient_id
        WHERE 1=1
    """
    params = []
    if q and q.strip():
        term = q.strip()
        hn_match = re.fullmatch(r"HN[-#\s]*(\d+)", term, flags=re.IGNORECASE)
        if hn_match:
            sql += " AND p.Patient_id = %s"
            params.append(int(hn_match.group(1)))
        else:
            phone_condition, phone_params = patient_phone_search_condition("pp", term)
            sql += f""" AND (
                p.Patient_name LIKE %s
                OR p.Patient_address LIKE %s
                OR EXISTS (
                    SELECT 1 FROM PatientPhone pp
                    WHERE pp.Patient_id = p.Patient_id AND {phone_condition}
                )"""
            like_term = f"%{term}%"
            params.extend([like_term, like_term])
            params.extend(phone_params)
            if term.isdigit():
                sql += " OR p.Patient_id = %s"
                params.append(int(term))
            sql += ")"

    sql += " GROUP BY p.Patient_id ORDER BY p.Patient_id DESC LIMIT 150"
    raw_patients = query_all(sql, tuple(params))

    # Calculate approximate age for display (supports both MySQL date object and string)
    patients = []
    for p in raw_patients:
        p_dict = dict(p)
        try:
            bd = p["Patient_BirthDate"]
            if isinstance(bd, (date, datetime)):
                b_year = bd.year
            else:
                b_year = int(str(bd).split("-")[0])
            p_dict["age"] = today.year - b_year
        except Exception:
            p_dict["age"] = "-"
        patients.append(p_dict)

    context = {
        "request": request,
        "active_page": "patients",
        **ctx,
        "patients": patients,
        "search_query": q or "",
    }
    return templates.TemplateResponse(request=request, name="patients.html", context=context)

@app.get("/treatments", response_class=HTMLResponse)
def treatments_page(request: Request, q: Optional[str] = None, highlight: Optional[str] = None):
    ctx = get_common_context()

    sql = """
        SELECT t.Treatment_id, t.Diagnosis, t.Symptom, t.Doctor_id, t.Patient_id, t.Appointment_id,
               p.Patient_name, d.Doctor_name, a.Appointment_Date, a.Appointment_time
        FROM Treatment t
        JOIN Patient p ON t.Patient_id = p.Patient_id
        JOIN Doctor d ON t.Doctor_id = d.Doctor_id
        LEFT JOIN Appointment a ON t.Appointment_id = a.Appointment_id
        WHERE 1=1
    """
    params = []
    if q and q.strip():
        term = q.strip()
        hn_match = re.fullmatch(r"HN[-#\s]*(\d+)", term, flags=re.IGNORECASE)
        if hn_match:
            sql += " AND t.Patient_id = %s"
            params.append(int(hn_match.group(1)))
        else:
            phone_condition, phone_params = patient_phone_search_condition("pp", term)
            sql += f""" AND (
                t.Diagnosis LIKE %s
                OR t.Symptom LIKE %s
                OR p.Patient_name LIKE %s
                OR EXISTS (
                    SELECT 1 FROM PatientPhone pp
                    WHERE pp.Patient_id = p.Patient_id AND {phone_condition}
                )"""
            like_term = f"%{term}%"
            params.extend([like_term, like_term, like_term])
            params.extend(phone_params)
            if term.isdigit():
                sql += " OR t.Patient_id = %s"
                params.append(int(term))
            sql += ")"

    sql += " ORDER BY t.Treatment_id DESC LIMIT 150"
    treatments = query_all(sql, tuple(params))

    # Pending appointments that do not have a treatment record yet
    pending_appointments = query_all("""
        SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Patient_id, a.Doctor_id,
               p.Patient_name, d.Doctor_name
        FROM Appointment a
        JOIN Patient p ON a.Patient_id = p.Patient_id
        JOIN Doctor d ON a.Doctor_id = d.Doctor_id
        LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
        WHERE t.Treatment_id IS NULL AND a.Status != 'Cancelled'
        ORDER BY a.Appointment_Date DESC, a.Appointment_time ASC
        LIMIT 50
    """)

    context = {
        "request": request,
        "active_page": "treatments",
        **ctx,
        "treatments": treatments,
        "pending_appointments": pending_appointments,
        "search_query": q or "",
        "highlight_id": highlight or "",
    }
    return templates.TemplateResponse(request=request, name="treatments.html", context=context)

@app.get("/staff", response_class=HTMLResponse)
def staff_page(request: Request):
    ctx = get_common_context()

    doctors = query_all("""
        SELECT d.Doctor_id, d.Doctor_name, d.Doctor_time,
               MAX(CASE WHEN dp.Is_primary = 1 THEN dp.Doctor_phone END) AS primary_phone,
               GROUP_CONCAT(
                   CASE WHEN dp.Is_primary = 0 THEN dp.Doctor_phone END
                   ORDER BY dp.Doctor_phone ASC
               ) AS other_phones
        FROM Doctor d
        LEFT JOIN DoctorPhone dp ON d.Doctor_id = dp.Doctor_id
        GROUP BY d.Doctor_id
        ORDER BY d.Doctor_id ASC
    """)

    nurses = query_all("""
        SELECT n.Nurse_id, n.Nurse_name, n.Nurse_time,
               MAX(CASE WHEN np.Is_primary = 1 THEN np.Nurse_phone END) AS primary_phone,
               GROUP_CONCAT(
                   CASE WHEN np.Is_primary = 0 THEN np.Nurse_phone END
                   ORDER BY np.Nurse_phone ASC
               ) AS other_phones
        FROM Nurse n
        LEFT JOIN NursePhone np ON n.Nurse_id = np.Nurse_id
        GROUP BY n.Nurse_id
        ORDER BY n.Nurse_id ASC
    """)

    context = {
        "request": request,
        "active_page": "staff",
        **ctx,
        "doctors": doctors,
        "nurses": nurses,
    }
    return templates.TemplateResponse(request=request, name="staff.html", context=context)

# ====================================================================
# REST API Endpoints (Full CRUD Operations)
# ====================================================================

# --- 1. APPOINTMENTS API (Walk-in by Nurse & Counter Management) ---
VALID_APPOINTMENT_STATUSES = {"Scheduled", "In-Progress", "Completed", "Cancelled"}


@app.post("/api/appointments")
def create_appointment(data: AppointmentCreate):
    """Create a Walk-in / counter appointment managed by a nurse (Nurse_id required)."""
    if data.nurse_id is None:
        raise HTTPException(
            status_code=400,
            detail="การจองคิวหน้าเคาน์เตอร์ (Walk-in) ต้องระบุพยาบาลผู้ทำนัดหมาย (Nurse_id)"
        )
    if data.duration <= 0 or data.duration > 240:
        raise HTTPException(status_code=400, detail="ระยะเวลานัดตรวจต้องอยู่ระหว่าง 1 - 240 นาที")
    if data.status not in VALID_APPOINTMENT_STATUSES:
        raise HTTPException(status_code=400, detail="สถานะการนัดหมายไม่ถูกต้อง")

    try:
        start_min = to_minutes(data.appointment_time)
        norm_time = normalize_time_str(data.appointment_time)
    except Exception:
        raise HTTPException(status_code=400, detail="รูปแบบเวลานัดหมายไม่ถูกต้อง")

    try:
        with engine.begin() as conn:
            if not conn.exec_driver_sql("SELECT 1 FROM Patient WHERE Patient_id = %s", (data.patient_id,)).first():
                raise HTTPException(status_code=404, detail="ไม่พบข้อมูลคนไข้ในระบบ")
            if not conn.exec_driver_sql("SELECT 1 FROM Doctor WHERE Doctor_id = %s", (data.doctor_id,)).first():
                raise HTTPException(status_code=404, detail="ไม่พบข้อมูลแพทย์ในระบบ")
            if not conn.exec_driver_sql("SELECT 1 FROM Nurse WHERE Nurse_id = %s", (data.nurse_id,)).first():
                raise HTTPException(status_code=404, detail="ไม่พบข้อมูลพยาบาลในระบบ")

            if data.status != "Cancelled":
                conflict_msg = check_conflict_in_conn(
                    conn,
                    doctor_id=data.doctor_id,
                    patient_id=data.patient_id,
                    app_date=data.appointment_date,
                    start_min=start_min,
                    duration=data.duration,
                )
                if conflict_msg:
                    raise HTTPException(status_code=409, detail=conflict_msg)

            result = conn.exec_driver_sql(
                """INSERT INTO Appointment 
                   (Patient_id, Doctor_id, Nurse_id, Appointment_Date, Appointment_time, Duration, Status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (data.patient_id, data.doctor_id, data.nurse_id, data.appointment_date, norm_time, data.duration, data.status)
            )
            new_id = result.lastrowid
        return {"success": True, "appointment_id": new_id, "message": "Appointment created successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/appointments/{app_id}")
def update_appointment(app_id: int, data: AppointmentUpdate):
    if data.duration <= 0 or data.duration > 240:
        raise HTTPException(status_code=400, detail="ระยะเวลานัดตรวจต้องอยู่ระหว่าง 1 - 240 นาที")
    if data.status not in VALID_APPOINTMENT_STATUSES:
        raise HTTPException(status_code=400, detail="สถานะการนัดหมายไม่ถูกต้อง")

    try:
        start_min = to_minutes(data.appointment_time)
        norm_time = normalize_time_str(data.appointment_time)
    except Exception:
        raise HTTPException(status_code=400, detail="รูปแบบเวลานัดหมายไม่ถูกต้อง")

    try:
        with engine.begin() as conn:
            existing = conn.exec_driver_sql(
                "SELECT Appointment_id FROM Appointment WHERE Appointment_id = %s FOR UPDATE",
                (app_id,)
            ).first()
            if not existing:
                raise HTTPException(status_code=404, detail="Appointment not found")

            if data.status != "Cancelled":
                conflict_msg = check_conflict_in_conn(
                    conn,
                    doctor_id=data.doctor_id,
                    patient_id=data.patient_id,
                    app_date=data.appointment_date,
                    start_min=start_min,
                    duration=data.duration,
                    exclude_app_id=app_id,
                )
                if conflict_msg:
                    raise HTTPException(status_code=409, detail=conflict_msg)

            conn.exec_driver_sql(
                """UPDATE Appointment 
                   SET Patient_id = %s, Doctor_id = %s, Nurse_id = %s, Appointment_Date = %s, 
                       Appointment_time = %s, Duration = %s, Status = %s
                   WHERE Appointment_id = %s""",
                (data.patient_id, data.doctor_id, data.nurse_id, data.appointment_date, norm_time, data.duration, data.status, app_id)
            )
        return {"success": True, "message": "Appointment updated"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.patch("/api/appointments/{app_id}/status")
def update_appointment_status(app_id: int, data: StatusUpdate):
    if data.status not in VALID_APPOINTMENT_STATUSES:
        raise HTTPException(status_code=400, detail="สถานะการนัดหมายไม่ถูกต้อง")

    try:
        with engine.begin() as conn:
            row = conn.exec_driver_sql(
                """SELECT Appointment_id, Patient_id, Doctor_id, Appointment_Date, Appointment_time, Duration, Status
                   FROM Appointment WHERE Appointment_id = %s FOR UPDATE""",
                (app_id,)
            ).mappings().first()
            if not row:
                raise HTTPException(status_code=404, detail="Appointment not found")

            # Prevent un-cancelling an appointment into a slot that has since been booked
            if row["Status"] == "Cancelled" and data.status != "Cancelled":
                app_date_str = row["Appointment_Date"].strftime("%Y-%m-%d") if isinstance(row["Appointment_Date"], (date, datetime)) else str(row["Appointment_Date"])
                conflict_msg = check_conflict_in_conn(
                    conn,
                    doctor_id=row["Doctor_id"],
                    patient_id=row["Patient_id"],
                    app_date=app_date_str,
                    start_min=to_minutes(row["Appointment_time"]),
                    duration=int(row["Duration"]),
                    exclude_app_id=app_id,
                )
                if conflict_msg:
                    raise HTTPException(status_code=409, detail=conflict_msg)

            conn.exec_driver_sql(
                "UPDATE Appointment SET Status = %s WHERE Appointment_id = %s",
                (data.status, app_id)
            )
        return {"success": True, "message": "Status updated"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/appointments/{app_id}")
def delete_appointment(app_id: int):
    try:
        rows = execute_delete_or_update("DELETE FROM Appointment WHERE Appointment_id = %s", (app_id,))
        if rows == 0:
            raise HTTPException(status_code=404, detail="Appointment not found")
        return {"success": True, "message": "Appointment deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# --- 2. PATIENTS API ---
@app.post("/api/patients")
def create_patient(data: PatientCreate):
    try:
        with engine.begin() as conn:
            result = conn.exec_driver_sql(
                "INSERT INTO Patient (Patient_name, Patient_BirthDate, Patient_address) VALUES (%s, %s, %s)",
                (data.patient_name, data.patient_birthdate, data.patient_address)
            )
            p_id = result.lastrowid

            # Insert phone numbers into PatientPhone (multi-valued attribute normalization)
            if data.phone1 and data.phone1.strip():
                conn.exec_driver_sql(
                    "INSERT INTO PatientPhone (Patient_phone, Patient_id, Is_primary) VALUES (%s, %s, %s)",
                    (data.phone1.strip(), p_id, True)
                )
            if data.phone2 and data.phone2.strip():
                conn.exec_driver_sql(
                    "INSERT INTO PatientPhone (Patient_phone, Patient_id, Is_primary) VALUES (%s, %s, %s)",
                    (data.phone2.strip(), p_id, False)
                )
        return {"success": True, "patient_id": p_id, "message": "Patient created"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/api/patients/{patient_id}")
def update_patient(patient_id: int, data: PatientUpdate):
    try:
        with engine.begin() as conn:
            result = conn.exec_driver_sql(
                "UPDATE Patient SET Patient_name = %s, Patient_BirthDate = %s, Patient_address = %s WHERE Patient_id = %s",
                (data.patient_name, data.patient_birthdate, data.patient_address, patient_id)
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="Patient not found")

            # Replace existing phone numbers in the same transaction
            conn.exec_driver_sql("DELETE FROM PatientPhone WHERE Patient_id = %s", (patient_id,))
            phone_entries = normalize_phone_entries(
                data.primary_phone,
                data.secondary_phones,
                data.phones,
            )
            insert_phone_entries(conn, "PatientPhone", "Patient_phone", "Patient_id", patient_id, phone_entries)
        return {"success": True, "message": "Patient updated"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/patients/{patient_id}/history")
def get_patient_history(patient_id: int):
    patient = query_one("SELECT Patient_id, Patient_name FROM Patient WHERE Patient_id = %s", (patient_id,))
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    treatments = query_all("""
        SELECT t.Treatment_id, t.Diagnosis, t.Symptom, d.Doctor_name, t.Appointment_id
        FROM Treatment t
        JOIN Doctor d ON t.Doctor_id = d.Doctor_id
        WHERE t.Patient_id = %s
        ORDER BY t.Treatment_id DESC
    """, (patient_id,))

    appointments = query_all("""
        SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration, d.Doctor_name
        FROM Appointment a
        JOIN Doctor d ON a.Doctor_id = d.Doctor_id
        WHERE a.Patient_id = %s
        ORDER BY a.Appointment_Date DESC, a.Appointment_time ASC
    """, (patient_id,))

    return {
        "patient": patient,
        "treatments": treatments,
        "appointments": appointments
    }

@app.delete("/api/patients/{patient_id}")
def delete_patient(patient_id: int):
    try:
        rows = execute_delete_or_update("DELETE FROM Patient WHERE Patient_id = %s", (patient_id,))
        if rows == 0:
            raise HTTPException(status_code=404, detail="Patient not found")
        return {"success": True, "message": "Patient deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"ไม่สามารถลบคนไข้ได้ เนื่องจากมีประวัติการนัดหมายหรือการรักษาผูกอยู่ ({str(e)})")

# --- 3. TREATMENTS API ---
@app.post("/api/treatments")
def create_treatment(data: TreatmentCreate):
    try:
        with engine.begin() as conn:
            result = conn.exec_driver_sql(
                """INSERT INTO Treatment (Diagnosis, Symptom, Doctor_id, Patient_id, Appointment_id)
                   VALUES (%s, %s, %s, %s, %s)""",
                (data.diagnosis, data.symptom, data.doctor_id, data.patient_id, data.appointment_id or None)
            )
            tr_id = result.lastrowid

            # If linked to an appointment, auto-mark appointment as Completed
            if data.appointment_id:
                conn.exec_driver_sql(
                    "UPDATE Appointment SET Status = 'Completed' WHERE Appointment_id = %s",
                    (data.appointment_id,)
                )
        return {"success": True, "treatment_id": tr_id, "message": "Treatment created"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/api/treatments/{tr_id}")
def update_treatment(tr_id: int, data: TreatmentUpdate):
    try:
        rows = execute_delete_or_update(
            "UPDATE Treatment SET Symptom = %s, Diagnosis = %s WHERE Treatment_id = %s",
            (data.symptom, data.diagnosis, tr_id)
        )
        if rows == 0:
            raise HTTPException(status_code=404, detail="Treatment not found")
        return {"success": True, "message": "Treatment updated"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/treatments/{tr_id}")
def delete_treatment(tr_id: int):
    try:
        rows = execute_delete_or_update("DELETE FROM Treatment WHERE Treatment_id = %s", (tr_id,))
        if rows == 0:
            raise HTTPException(status_code=404, detail="Treatment not found")
        return {"success": True, "message": "Treatment deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# --- 4. STAFF API (DOCTORS & NURSES) ---
@app.post("/api/doctors")
def create_doctor(data: StaffCreate):
    try:
        with engine.begin() as conn:
            result = conn.exec_driver_sql(
                "INSERT INTO Doctor (Doctor_name, Doctor_time) VALUES (%s, %s)",
                (data.doctor_name, data.doctor_time)
            )
            doc_id = result.lastrowid
            insert_phone_entries(
                conn, "DoctorPhone", "Doctor_phone", "Doctor_id", doc_id,
                normalize_phone_entries(data.primary_phone, data.secondary_phones, data.phones)
            )
        return {"success": True, "doctor_id": doc_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/api/doctors/{doc_id}")
def update_doctor(doc_id: int, data: StaffCreate):
    try:
        with engine.begin() as conn:
            result = conn.exec_driver_sql(
                "UPDATE Doctor SET Doctor_name = %s, Doctor_time = %s WHERE Doctor_id = %s",
                (data.doctor_name, data.doctor_time, doc_id)
            )
            if result.rowcount == 0:
                exists = conn.exec_driver_sql(
                    "SELECT 1 FROM Doctor WHERE Doctor_id = %s", (doc_id,)
                ).first()
                if not exists:
                    raise HTTPException(status_code=404, detail="Doctor not found")
            conn.exec_driver_sql("DELETE FROM DoctorPhone WHERE Doctor_id = %s", (doc_id,))
            insert_phone_entries(
                conn, "DoctorPhone", "Doctor_phone", "Doctor_id", doc_id,
                normalize_phone_entries(data.primary_phone, data.secondary_phones, data.phones)
            )
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/doctors/{doc_id}")
def delete_doctor(doc_id: int):
    try:
        rows = execute_delete_or_update("DELETE FROM Doctor WHERE Doctor_id = %s", (doc_id,))
        if rows == 0:
            raise HTTPException(status_code=404, detail="Doctor not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"ไม่สามารถลบแพทย์ได้เนื่องจากมีประวัติการตรวจหรือการนัดหมายผูกอยู่ ({str(e)})")

@app.post("/api/nurses")
def create_nurse(data: StaffCreate):
    try:
        with engine.begin() as conn:
            result = conn.exec_driver_sql(
                "INSERT INTO Nurse (Nurse_name, Nurse_time) VALUES (%s, %s)",
                (data.nurse_name, data.nurse_time)
            )
            nurse_id = result.lastrowid
            insert_phone_entries(
                conn, "NursePhone", "Nurse_phone", "Nurse_id", nurse_id,
                normalize_phone_entries(data.primary_phone, data.secondary_phones, data.phones)
            )
        return {"success": True, "nurse_id": nurse_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/api/nurses/{nurse_id}")
def update_nurse(nurse_id: int, data: StaffCreate):
    try:
        with engine.begin() as conn:
            result = conn.exec_driver_sql(
                "UPDATE Nurse SET Nurse_name = %s, Nurse_time = %s WHERE Nurse_id = %s",
                (data.nurse_name, data.nurse_time, nurse_id)
            )
            if result.rowcount == 0:
                exists = conn.exec_driver_sql(
                    "SELECT 1 FROM Nurse WHERE Nurse_id = %s", (nurse_id,)
                ).first()
                if not exists:
                    raise HTTPException(status_code=404, detail="Nurse not found")
            conn.exec_driver_sql("DELETE FROM NursePhone WHERE Nurse_id = %s", (nurse_id,))
            insert_phone_entries(
                conn, "NursePhone", "Nurse_phone", "Nurse_id", nurse_id,
                normalize_phone_entries(data.primary_phone, data.secondary_phones, data.phones)
            )
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/nurses/{nurse_id}")
def delete_nurse(nurse_id: int):
    try:
        rows = execute_delete_or_update("DELETE FROM Nurse WHERE Nurse_id = %s", (nurse_id,))
        if rows == 0:
            raise HTTPException(status_code=404, detail="Nurse not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"ไม่สามารถลบพยาบาลได้ ({str(e)})")

# --- 5. AVAILABILITY & ONLINE SELF-BOOKING API ---
@app.get("/api/availability")
def get_doctor_availability(doctor_id: int, date: str, duration: int = 30):
    """Return available and booked slots for a doctor on a given date."""
    if duration <= 0 or duration > 120:
        raise HTTPException(status_code=400, detail="ระยะเวลาตรวจต้องอยู่ระหว่าง 1 - 120 นาที")
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="รูปแบบวันที่ไม่ถูกต้อง (ต้องเป็น YYYY-MM-DD)")

    doctor = query_one("SELECT Doctor_id, Doctor_name, Doctor_time FROM Doctor WHERE Doctor_id = %s", (doctor_id,))
    if not doctor:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลแพทย์")

    return build_doctor_availability(doctor, date, duration)


@app.get("/api/online/patients/search")
def search_patients_for_online(q: str = ""):
    """Search existing patients by HN, name, or phone for online booking."""
    term = q.strip()
    if not term:
        return {"patients": []}

    hn_clean = re.sub(r"^HN[-#\s]*", "", term, flags=re.IGNORECASE)
    like_term = f"%{term}%"
    phone_condition, phone_params = patient_phone_search_condition("pp", term)
    if hn_clean.isdigit():
        rows = query_all(
            f"""
            SELECT p.Patient_id, p.Patient_name, p.Patient_BirthDate,
                   GROUP_CONCAT(pp.Patient_phone ORDER BY pp.Is_primary DESC, pp.Patient_phone ASC) AS phones
            FROM Patient p
            LEFT JOIN PatientPhone pp ON p.Patient_id = pp.Patient_id
            WHERE p.Patient_id = %s OR p.Patient_name LIKE %s OR {phone_condition}
            GROUP BY p.Patient_id
            ORDER BY p.Patient_id DESC
            LIMIT 20
            """,
            (int(hn_clean), like_term, *phone_params),
        )
    else:
        rows = query_all(
            f"""
            SELECT p.Patient_id, p.Patient_name, p.Patient_BirthDate,
                   GROUP_CONCAT(pp.Patient_phone ORDER BY pp.Is_primary DESC, pp.Patient_phone ASC) AS phones
            FROM Patient p
            LEFT JOIN PatientPhone pp ON p.Patient_id = pp.Patient_id
            WHERE p.Patient_name LIKE %s OR {phone_condition}
            GROUP BY p.Patient_id
            ORDER BY p.Patient_id DESC
            LIMIT 20
            """,
            (like_term, *phone_params),
        )

    for r in rows:
        if isinstance(r.get("Patient_BirthDate"), (date, datetime)):
            r["Patient_BirthDate"] = r["Patient_BirthDate"].strftime("%Y-%m-%d")
    return {"patients": rows}


@app.get("/api/online/my-appointments")
def get_online_my_appointments(q: str = ""):
    """Lookup appointments by patient HN, name, or phone."""
    term = q.strip()
    if not term:
        return {"appointments": []}

    hn_clean = re.sub(r"^HN[-#\s]*", "", term, flags=re.IGNORECASE)
    like_term = f"%{term}%"
    phone_condition, phone_params = patient_phone_search_condition("pp", term)
    base_sql = """
        SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Duration, a.Status,
               a.Nurse_id, p.Patient_id, p.Patient_name,
               d.Doctor_name, n.Nurse_name
        FROM Appointment a
        JOIN Patient p ON a.Patient_id = p.Patient_id
        JOIN Doctor d ON a.Doctor_id = d.Doctor_id
        LEFT JOIN Nurse n ON a.Nurse_id = n.Nurse_id
        LEFT JOIN PatientPhone pp ON p.Patient_id = pp.Patient_id
    """
    if hn_clean.isdigit():
        rows = query_all(
            base_sql + f"""
            WHERE p.Patient_id = %s OR p.Patient_name LIKE %s OR {phone_condition}
            GROUP BY a.Appointment_id
            ORDER BY a.Appointment_Date DESC, a.Appointment_time DESC
            LIMIT 30
            """,
            (int(hn_clean), like_term, *phone_params),
        )
    else:
        rows = query_all(
            base_sql + f"""
            WHERE p.Patient_name LIKE %s OR {phone_condition}
            GROUP BY a.Appointment_id
            ORDER BY a.Appointment_Date DESC, a.Appointment_time DESC
            LIMIT 30
            """,
            (like_term, *phone_params),
        )

    for r in rows:
        if isinstance(r.get("Appointment_Date"), (date, datetime)):
            r["Appointment_Date"] = r["Appointment_Date"].strftime("%Y-%m-%d")
        r["Appointment_time"] = format_clock(r["Appointment_time"])
        r["channel"] = "walkin" if r["Nurse_id"] is not None else "online"
    return {"appointments": rows}


@app.post("/api/online/book")
def create_online_booking(data: OnlineBookingCreate):
    """
    Patient self-service online booking (Nurse_id = NULL).
    Strictly allows only available slots within the doctor's schedule and prevents double-booking.
    """
    if data.duration not in (15, 20, 30, 45, 60):
        raise HTTPException(status_code=400, detail="ระยะเวลานัดออนไลน์ต้องเป็น 15, 20, 30, 45 หรือ 60 นาที")

    try:
        target_dt = datetime.strptime(data.appointment_date, "%Y-%m-%d").date()
        start_min = to_minutes(data.appointment_time)
        norm_time = normalize_time_str(data.appointment_time)
    except Exception:
        raise HTTPException(status_code=400, detail="วันที่หรือเวลานัดหมายไม่ถูกต้อง")

    now_dt = datetime.now()
    if target_dt < now_dt.date():
        raise HTTPException(status_code=400, detail="ไม่สามารถจองคิวออนไลน์ย้อนหลังได้")
    if target_dt == now_dt.date() and start_min <= (now_dt.hour * 60 + now_dt.minute):
        raise HTTPException(status_code=400, detail="ช่วงเวลาที่เลือกผ่านไปแล้ว กรุณาเลือกเวลาถัดไป")

    try:
        with engine.begin() as conn:
            doctor = conn.exec_driver_sql(
                "SELECT Doctor_id, Doctor_name, Doctor_time FROM Doctor WHERE Doctor_id = %s",
                (data.doctor_id,),
            ).mappings().first()
            if not doctor:
                raise HTTPException(status_code=404, detail="ไม่พบข้อมูลแพทย์ที่เลือก")

            schedule = parse_doctor_schedule(doctor["Doctor_time"])
            if target_dt.weekday() not in schedule["days"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"{doctor['Doctor_name']} ไม่ได้ออกตรวจในวัน{THAI_DAY_NAMES[target_dt.weekday()]} ({doctor['Doctor_time']})"
                )
            if start_min < schedule["start_min"] or (start_min + data.duration) > schedule["end_min"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"เวลาที่เลือกอยู่นอกเวลาออกตรวจของแพทย์ ({schedule['start_str']} - {schedule['end_str']} น.)"
                )

            # Resolve or register Patient
            if data.mode == "new":
                p_name = (data.patient_name or "").strip()
                p_birth = (data.patient_birthdate or "").strip()
                p_addr = (data.patient_address or "").strip()
                p_phone1 = (data.phone1 or "").strip()
                p_phone2 = (data.phone2 or "").strip()
                if not p_name or not p_birth or not p_addr or not p_phone1:
                    raise HTTPException(status_code=400, detail="กรุณากรอกชื่อ วันเกิด ที่อยู่ และเบอร์โทรศัพท์ให้ครบถ้วน")

                p_res = conn.exec_driver_sql(
                    "INSERT INTO Patient (Patient_name, Patient_BirthDate, Patient_address) VALUES (%s, %s, %s)",
                    (p_name, p_birth, p_addr),
                )
                patient_id = p_res.lastrowid
                conn.exec_driver_sql(
                    "INSERT INTO PatientPhone (Patient_phone, Patient_id, Is_primary) VALUES (%s, %s, %s)",
                    (p_phone1, patient_id, True),
                )
                if p_phone2 and p_phone2 != p_phone1:
                    conn.exec_driver_sql(
                        "INSERT INTO PatientPhone (Patient_phone, Patient_id, Is_primary) VALUES (%s, %s, %s)",
                        (p_phone2, patient_id, False),
                    )
                patient_name = p_name
            else:
                if not data.patient_id:
                    raise HTTPException(status_code=400, detail="กรุณาเลือกข้อมูลคนไข้เดิม หรือสลับไปแท็บลงทะเบียนคนไข้ใหม่")
                pat_row = conn.exec_driver_sql(
                    "SELECT Patient_id, Patient_name FROM Patient WHERE Patient_id = %s",
                    (data.patient_id,),
                ).mappings().first()
                if not pat_row:
                    raise HTTPException(status_code=404, detail="ไม่พบข้อมูลคนไข้ในระบบ")
                patient_id = pat_row["Patient_id"]
                patient_name = pat_row["Patient_name"]

            # Enforce conflict prevention against BOTH Walk-in & Online appointments
            conflict_msg = check_conflict_in_conn(
                conn,
                doctor_id=data.doctor_id,
                patient_id=patient_id,
                app_date=data.appointment_date,
                start_min=start_min,
                duration=data.duration,
            )
            if conflict_msg:
                raise HTTPException(status_code=409, detail=conflict_msg)

            # Insert Online Booking (Nurse_id = NULL to distinguish from Nurse-managed Walk-in)
            app_res = conn.exec_driver_sql(
                """INSERT INTO Appointment
                   (Patient_id, Doctor_id, Nurse_id, Appointment_Date, Appointment_time, Duration, Status)
                   VALUES (%s, %s, NULL, %s, %s, %s, 'Scheduled')""",
                (patient_id, data.doctor_id, data.appointment_date, norm_time, data.duration),
            )
            new_app_id = app_res.lastrowid

        return {
            "success": True,
            "appointment_id": new_app_id,
            "patient_id": patient_id,
            "patient_name": patient_name,
            "doctor_name": doctor["Doctor_name"],
            "appointment_date": data.appointment_date,
            "appointment_time": minutes_to_hhmm(start_min),
            "duration": data.duration,
            "status": "Scheduled",
            "channel": "Online Booking",
            "message": "จองคิวออนไลน์สำเร็จเรียบร้อยแล้ว",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.patch("/api/online/appointments/{app_id}/cancel")
def cancel_online_appointment(app_id: int):
    """Allow patient to cancel a Scheduled appointment."""
    try:
        with engine.begin() as conn:
            row = conn.exec_driver_sql(
                "SELECT Appointment_id, Status FROM Appointment WHERE Appointment_id = %s FOR UPDATE",
                (app_id,),
            ).mappings().first()
            if not row:
                raise HTTPException(status_code=404, detail="ไม่พบข้อมูลการนัดหมาย")
            if row["Status"] != "Scheduled":
                raise HTTPException(status_code=400, detail="ยกเลิกได้เฉพาะคิวที่อยู่ในสถานะ Scheduled เท่านั้น")
            conn.exec_driver_sql(
                "UPDATE Appointment SET Status = 'Cancelled' WHERE Appointment_id = %s",
                (app_id,),
            )
        return {"success": True, "message": "ยกเลิกคิวนัดหมายเรียบร้อยแล้ว"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)





# """
# Clinic Patient Appointment Management System
# Subject: CSS222 Database Systems Project
# FastAPI Web Application with SQLite Database & Full CRUD Operations
# """

# import os
# from datetime import date, datetime
# from typing import Optional, List
# from fastapi import FastAPI, Request, HTTPException, Form
# from fastapi.responses import HTMLResponse, JSONResponse
# from fastapi.staticfiles import StaticFiles
# from fastapi.templating import Jinja2Templates
# from pydantic import BaseModel

# from database.db import engine, query_all, query_one, execute, execute_delete_or_update

# BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# app = FastAPI(
#     title="Primary Healthcare Clinic Management",
#     description="Web system for Clinic Patient Appointments & Medical Records (CSS222)",
#     version="1.0.0"
# )

# # Mount Static Files & Templates
# app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
# templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# # --- Helper Pydantic Models for JSON Requests ---
# class AppointmentCreate(BaseModel):
#     patient_id: int
#     doctor_id: int
#     nurse_id: Optional[int] = None
#     appointment_date: str
#     appointment_time: str
#     duration: int = 15
#     status: str = "Scheduled"

# class AppointmentUpdate(BaseModel):
#     patient_id: int
#     doctor_id: int
#     nurse_id: Optional[int] = None
#     appointment_date: str
#     appointment_time: str
#     duration: int = 15
#     status: str

# class StatusUpdate(BaseModel):
#     status: str

# class PatientCreate(BaseModel):
#     patient_name: str
#     patient_birthdate: str
#     patient_address: str
#     phone1: str
#     phone2: Optional[str] = None

# class PatientUpdate(BaseModel):
#     patient_name: str
#     patient_birthdate: str
#     patient_address: str
#     phones: Optional[str] = None

# class TreatmentCreate(BaseModel):
#     patient_id: int
#     doctor_id: int
#     symptom: str
#     diagnosis: str
#     appointment_id: Optional[int] = None

# class TreatmentUpdate(BaseModel):
#     symptom: str
#     diagnosis: str

# class StaffCreate(BaseModel):
#     doctor_name: Optional[str] = None
#     nurse_name: Optional[str] = None
#     doctor_time: Optional[str] = None
#     nurse_time: Optional[str] = None
#     phones: Optional[str] = None

# def get_common_context():
#     """Fetches common lookup lists for modals and headers"""
#     docs = query_all("SELECT Doctor_id, Doctor_name, Doctor_time FROM Doctor ORDER BY Doctor_id ASC")
#     nurses = query_all("SELECT Nurse_id, Nurse_name, Nurse_time FROM Nurse ORDER BY Nurse_id ASC")
#     patients = query_all("""
#         SELECT p.Patient_id, p.Patient_name, 
#                (SELECT Patient_phone FROM PatientPhone WHERE Patient_id = p.Patient_id LIMIT 1) AS Patient_phone
#         FROM Patient p 
#         ORDER BY p.Patient_name ASC
#     """)
#     today_str = date.today().strftime("%Y-%m-%d")
#     return {
#         "global_doctors": docs,
#         "global_nurses": nurses,
#         "global_patients": patients,
#         "today_date": today_str,
#     }

# # ====================================================================
# # HTML Web Pages
# # ====================================================================

# @app.get("/", response_class=HTMLResponse)
# def dashboard_page(request: Request):
#     ctx = get_common_context()
#     today_str = ctx["today_date"]

#     # Summary Stats
#     p_count = query_one("SELECT COUNT(*) as count FROM Patient")["count"]
#     pp_count = query_one("SELECT COUNT(*) as count FROM PatientPhone")["count"]
#     tr_count = query_one("SELECT COUNT(*) as count FROM Treatment")["count"]
#     d_count = query_one("SELECT COUNT(*) as count FROM Doctor")["count"]
#     n_count = query_one("SELECT COUNT(*) as count FROM Nurse")["count"]

#     today_apps = query_one("SELECT COUNT(*) as count FROM Appointment WHERE Appointment_Date = ?", (today_str,))["count"]
#     today_active = query_one("SELECT COUNT(*) as count FROM Appointment WHERE Appointment_Date = ? AND Status IN ('Scheduled', 'In-Progress')", (today_str,))["count"]

#     # Today's Appointments List
#     today_list = query_all("""
#         SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration,
#                p.Patient_id, p.Patient_name,
#                (SELECT Patient_phone FROM PatientPhone WHERE Patient_id = p.Patient_id LIMIT 1) as Patient_phone,
#                d.Doctor_name,
#                n.Nurse_name,
#                t.Treatment_id
#         FROM Appointment a
#         JOIN Patient p ON a.Patient_id = p.Patient_id
#         JOIN Doctor d ON a.Doctor_id = d.Doctor_id
#         LEFT JOIN Nurse n ON a.Nurse_id = n.Nurse_id
#         LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
#         WHERE a.Appointment_Date = ?
#         ORDER BY a.Appointment_time ASC
#     """, (today_str,))

#     # If today's list is empty in mock data, pick the latest active date to show
#     if not today_list:
#         latest_date_row = query_one("SELECT Appointment_Date FROM Appointment ORDER BY Appointment_Date DESC LIMIT 1")
#         if latest_date_row:
#             active_date = latest_date_row["Appointment_Date"]
#             today_list = query_all("""
#                 SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration,
#                        p.Patient_id, p.Patient_name,
#                        (SELECT Patient_phone FROM PatientPhone WHERE Patient_id = p.Patient_id LIMIT 1) as Patient_phone,
#                        d.Doctor_name,
#                        n.Nurse_name,
#                        t.Treatment_id
#                 FROM Appointment a
#                 JOIN Patient p ON a.Patient_id = p.Patient_id
#                 JOIN Doctor d ON a.Doctor_id = d.Doctor_id
#                 LEFT JOIN Nurse n ON a.Nurse_id = n.Nurse_id
#                 LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
#                 WHERE a.Appointment_Date = ?
#                 ORDER BY a.Appointment_time ASC
#                 LIMIT 15
#             """, (active_date,))
#             today_apps = len(today_list)
#             today_active = sum(1 for item in today_list if item["Status"] in ('Scheduled', 'In-Progress'))
#             display_date = f"{active_date} (คิวล่าสุดในระบบ)"
#         else:
#             display_date = today_str
#     else:
#         display_date = today_str

#     # Recent Treatments
#     recent_treatments = query_all("""
#         SELECT t.Treatment_id, t.Diagnosis, t.Symptom, t.Appointment_id,
#                p.Patient_name, d.Doctor_name
#         FROM Treatment t
#         JOIN Patient p ON t.Patient_id = p.Patient_id
#         JOIN Doctor d ON t.Doctor_id = d.Doctor_id
#         ORDER BY t.Treatment_id DESC
#         LIMIT 6
#     """)

#     context = {
#         "request": request,
#         "active_page": "dashboard",
#         **ctx,
#         "today_formatted": display_date,
#         "stats": {
#             "total_patients": p_count,
#             "total_phones": pp_count,
#             "total_treatments": tr_count,
#             "total_doctors": d_count,
#             "total_nurses": n_count,
#             "today_apps": today_apps,
#             "today_active": today_active,
#         },
#         "today_appointments": today_list,
#         "recent_treatments": recent_treatments,
#     }
#     return templates.TemplateResponse(request=request, name="index.html", context=context)

# @app.get("/appointments", response_class=HTMLResponse)
# def appointments_page(
#     request: Request,
#     date: Optional[str] = None,
#     status: Optional[str] = None,
#     doctor_id: Optional[str] = None
# ):
#     ctx = get_common_context()
#     sql = """
#         SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration,
#                a.Patient_id, a.Doctor_id, a.Nurse_id,
#                p.Patient_name,
#                (SELECT Patient_phone FROM PatientPhone WHERE Patient_id = p.Patient_id LIMIT 1) as Patient_phone,
#                d.Doctor_name,
#                n.Nurse_name,
#                t.Treatment_id
#         FROM Appointment a
#         JOIN Patient p ON a.Patient_id = p.Patient_id
#         JOIN Doctor d ON a.Doctor_id = d.Doctor_id
#         LEFT JOIN Nurse n ON a.Nurse_id = n.Nurse_id
#         LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
#         WHERE 1=1
#     """
#     params = []
#     if date:
#         sql += " AND a.Appointment_Date = ?"
#         params.append(date)
#     if status:
#         sql += " AND a.Status = ?"
#         params.append(status)
#     if doctor_id:
#         sql += " AND a.Doctor_id = ?"
#         params.append(int(doctor_id))

#     sql += " ORDER BY a.Appointment_Date DESC, a.Appointment_time ASC LIMIT 200"
#     appointments = query_all(sql, tuple(params))

#     context = {
#         "request": request,
#         "active_page": "appointments",
#         **ctx,
#         "appointments": appointments,
#         "selected_date": date or "",
#         "selected_status": status or "",
#         "selected_doctor": doctor_id or "",
#     }
#     return templates.TemplateResponse(request=request, name="appointments.html", context=context)

# @app.get("/patients", response_class=HTMLResponse)
# def patients_page(request: Request, q: Optional[str] = None):
#     ctx = get_common_context()
#     today = date.today()

#     sql = """
#         SELECT p.Patient_id, p.Patient_name, p.Patient_BirthDate, p.Patient_address,
#                GROUP_CONCAT(DISTINCT pp.Patient_phone) as phones,
#                (SELECT COUNT(*) FROM Appointment WHERE Patient_id = p.Patient_id) as app_count,
#                (SELECT COUNT(*) FROM Treatment WHERE Patient_id = p.Patient_id) as treat_count
#         FROM Patient p
#         LEFT JOIN PatientPhone pp ON p.Patient_id = pp.Patient_id
#         WHERE 1=1
#     """
#     params = []
#     if q and q.strip():
#         sql += " AND (p.Patient_name LIKE ? OR p.Patient_address LIKE ? OR pp.Patient_phone LIKE ?)"
#         term = f"%{q.strip()}%"
#         params.extend([term, term, term])

#     sql += " GROUP BY p.Patient_id ORDER BY p.Patient_id DESC LIMIT 150"
#     raw_patients = query_all(sql, tuple(params))

#     # Calculate approximate age for display
#     patients = []
#     for p in raw_patients:
#         p_dict = dict(p)
#         try:
#             b_year = int(p["Patient_BirthDate"].split("-")[0])
#             p_dict["age"] = today.year - b_year
#         except:
#             p_dict["age"] = "-"
#         patients.append(p_dict)

#     context = {
#         "request": request,
#         "active_page": "patients",
#         **ctx,
#         "patients": patients,
#         "search_query": q or "",
#     }
#     return templates.TemplateResponse(request=request, name="patients.html", context=context)

# @app.get("/treatments", response_class=HTMLResponse)
# def treatments_page(request: Request, q: Optional[str] = None, highlight: Optional[str] = None):
#     ctx = get_common_context()

#     sql = """
#         SELECT t.Treatment_id, t.Diagnosis, t.Symptom, t.Doctor_id, t.Patient_id, t.Appointment_id,
#                p.Patient_name, d.Doctor_name, a.Appointment_Date, a.Appointment_time
#         FROM Treatment t
#         JOIN Patient p ON t.Patient_id = p.Patient_id
#         JOIN Doctor d ON t.Doctor_id = d.Doctor_id
#         LEFT JOIN Appointment a ON t.Appointment_id = a.Appointment_id
#         WHERE 1=1
#     """
#     params = []
#     if q and q.strip():
#         sql += " AND (t.Diagnosis LIKE ? OR t.Symptom LIKE ? OR p.Patient_name LIKE ?)"
#         term = f"%{q.strip()}%"
#         params.extend([term, term, term])

#     sql += " ORDER BY t.Treatment_id DESC LIMIT 150"
#     treatments = query_all(sql, tuple(params))

#     # Pending appointments that do not have a treatment record yet
#     pending_appointments = query_all("""
#         SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Patient_id, a.Doctor_id,
#                p.Patient_name, d.Doctor_name
#         FROM Appointment a
#         JOIN Patient p ON a.Patient_id = p.Patient_id
#         JOIN Doctor d ON a.Doctor_id = d.Doctor_id
#         LEFT JOIN Treatment t ON a.Appointment_id = t.Appointment_id
#         WHERE t.Treatment_id IS NULL AND a.Status != 'Cancelled'
#         ORDER BY a.Appointment_Date DESC, a.Appointment_time ASC
#         LIMIT 50
#     """)

#     context = {
#         "request": request,
#         "active_page": "treatments",
#         **ctx,
#         "treatments": treatments,
#         "pending_appointments": pending_appointments,
#         "search_query": q or "",
#         "highlight_id": highlight or "",
#     }
#     return templates.TemplateResponse(request=request, name="treatments.html", context=context)

# @app.get("/staff", response_class=HTMLResponse)
# def staff_page(request: Request):
#     ctx = get_common_context()

#     doctors = query_all("""
#         SELECT d.Doctor_id, d.Doctor_name, d.Doctor_time,
#                GROUP_CONCAT(DISTINCT dp.Doctor_phone) as phones
#         FROM Doctor d
#         LEFT JOIN DoctorPhone dp ON d.Doctor_id = dp.Doctor_id
#         GROUP BY d.Doctor_id
#         ORDER BY d.Doctor_id ASC
#     """)

#     nurses = query_all("""
#         SELECT n.Nurse_id, n.Nurse_name, n.Nurse_time,
#                GROUP_CONCAT(DISTINCT np.Nurse_phone) as phones
#         FROM Nurse n
#         LEFT JOIN NursePhone np ON n.Nurse_id = np.Nurse_id
#         GROUP BY n.Nurse_id
#         ORDER BY n.Nurse_id ASC
#     """)

#     context = {
#         "request": request,
#         "active_page": "staff",
#         **ctx,
#         "doctors": doctors,
#         "nurses": nurses,
#     }
#     return templates.TemplateResponse(request=request, name="staff.html", context=context)

# # ====================================================================
# # REST API Endpoints (Full CRUD Operations)
# # ====================================================================

# # --- 1. APPOINTMENTS API ---
# @app.post("/api/appointments")
# def create_appointment(data: AppointmentCreate):
#     try:
#         new_id = execute(
#             """INSERT INTO Appointment 
#                (Patient_id, Doctor_id, Nurse_id, Appointment_Date, Appointment_time, Duration, Status)
#                VALUES (?, ?, ?, ?, ?, ?, ?)""",
#             (data.patient_id, data.doctor_id, data.nurse_id, data.appointment_date, data.appointment_time, data.duration, data.status)
#         )
#         return {"success": True, "appointment_id": new_id, "message": "Appointment created successfully"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=str(e))

# @app.put("/api/appointments/{app_id}")
# def update_appointment(app_id: int, data: AppointmentUpdate):
#     try:
#         rows = execute_delete_or_update(
#             """UPDATE Appointment 
#                SET Patient_id = ?, Doctor_id = ?, Nurse_id = ?, Appointment_Date = ?, 
#                    Appointment_time = ?, Duration = ?, Status = ?
#                WHERE Appointment_id = ?""",
#             (data.patient_id, data.doctor_id, data.nurse_id, data.appointment_date, data.appointment_time, data.duration, data.status, app_id)
#         )
#         if rows == 0:
#             raise HTTPException(status_code=404, detail="Appointment not found")
#         return {"success": True, "message": "Appointment updated"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=str(e))

# @app.patch("/api/appointments/{app_id}/status")
# def update_appointment_status(app_id: int, data: StatusUpdate):
#     try:
#         rows = execute_delete_or_update(
#             "UPDATE Appointment SET Status = ? WHERE Appointment_id = ?",
#             (data.status, app_id)
#         )
#         if rows == 0:
#             raise HTTPException(status_code=404, detail="Appointment not found")
#         return {"success": True, "message": "Status updated"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=str(e))

# @app.delete("/api/appointments/{app_id}")
# def delete_appointment(app_id: int):
#     try:
#         rows = execute_delete_or_update("DELETE FROM Appointment WHERE Appointment_id = ?", (app_id,))
#         if rows == 0:
#             raise HTTPException(status_code=404, detail="Appointment not found")
#         return {"success": True, "message": "Appointment deleted"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=str(e))

# # --- 2. PATIENTS API ---
# @app.post("/api/patients")
# def create_patient(data: PatientCreate):
#     conn = get_connection()
#     try:
#         cursor = conn.cursor()
#         cursor.execute(
#             "INSERT INTO Patient (Patient_name, Patient_BirthDate, Patient_address) VALUES (?, ?, ?)",
#             (data.patient_name, data.patient_birthdate, data.patient_address)
#         )
#         p_id = cursor.lastrowid

#         # Insert phone numbers into PatientPhone (Multi-valued attribute normalization)
#         if data.phone1 and data.phone1.strip():
#             cursor.execute("INSERT INTO PatientPhone (Patient_phone, Patient_id) VALUES (?, ?)", (data.phone1.strip(), p_id))
#         if data.phone2 and data.phone2.strip():
#             cursor.execute("INSERT INTO PatientPhone (Patient_phone, Patient_id) VALUES (?, ?)", (data.phone2.strip(), p_id))

#         conn.commit()
#         return {"success": True, "patient_id": p_id, "message": "Patient created"}
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=400, detail=str(e))
#     finally:
#         conn.close()

# @app.put("/api/patients/{patient_id}")
# def update_patient(patient_id: int, data: PatientUpdate):
#     conn = get_connection()
#     try:
#         cursor = conn.cursor()
#         cursor.execute(
#             "UPDATE Patient SET Patient_name = ?, Patient_BirthDate = ?, Patient_address = ? WHERE Patient_id = ?",
#             (data.patient_name, data.patient_birthdate, data.patient_address, patient_id)
#         )

#         # Update Phones: delete old and re-insert new
#         cursor.execute("DELETE FROM PatientPhone WHERE Patient_id = ?", (patient_id,))
#         if data.phones:
#             phone_list = [ph.strip() for ph in data.phones.split(",") if ph.strip()]
#             for ph in set(phone_list):
#                 cursor.execute("INSERT INTO PatientPhone (Patient_phone, Patient_id) VALUES (?, ?)", (ph, patient_id))

#         conn.commit()
#         return {"success": True, "message": "Patient updated"}
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=400, detail=str(e))
#     finally:
#         conn.close()

# @app.get("/api/patients/{patient_id}/history")
# def get_patient_history(patient_id: int):
#     patient = query_one("SELECT Patient_id, Patient_name FROM Patient WHERE Patient_id = ?", (patient_id,))
#     if not patient:
#         raise HTTPException(status_code=404, detail="Patient not found")

#     treatments = query_all("""
#         SELECT t.Treatment_id, t.Diagnosis, t.Symptom, d.Doctor_name, t.Appointment_id
#         FROM Treatment t
#         JOIN Doctor d ON t.Doctor_id = d.Doctor_id
#         WHERE t.Patient_id = ?
#         ORDER BY t.Treatment_id DESC
#     """, (patient_id,))

#     appointments = query_all("""
#         SELECT a.Appointment_id, a.Appointment_Date, a.Appointment_time, a.Status, a.Duration, d.Doctor_name
#         FROM Appointment a
#         JOIN Doctor d ON a.Doctor_id = d.Doctor_id
#         WHERE a.Patient_id = ?
#         ORDER BY a.Appointment_Date DESC, a.Appointment_time ASC
#     """, (patient_id,))

#     return {
#         "patient": patient,
#         "treatments": treatments,
#         "appointments": appointments
#     }

# @app.delete("/api/patients/{patient_id}")
# def delete_patient(patient_id: int):
#     try:
#         rows = execute_delete_or_update("DELETE FROM Patient WHERE Patient_id = ?", (patient_id,))
#         if rows == 0:
#             raise HTTPException(status_code=404, detail="Patient not found")
#         return {"success": True, "message": "Patient deleted"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=f"ไม่สามารถลบคนไข้ได้ เนื่องจากมีประวัติการนัดหมายหรือการรักษาผูกอยู่ ({str(e)})")

# # --- 3. TREATMENTS API ---
# @app.post("/api/treatments")
# def create_treatment(data: TreatmentCreate):
#     conn = get_connection()
#     try:
#         cursor = conn.cursor()
#         cursor.execute(
#             """INSERT INTO Treatment (Diagnosis, Symptom, Doctor_id, Patient_id, Appointment_id)
#                VALUES (?, ?, ?, ?, ?)""",
#             (data.diagnosis, data.symptom, data.doctor_id, data.patient_id, data.appointment_id or None)
#         )
#         tr_id = cursor.lastrowid

#         # If linked to an appointment, auto-mark appointment as Completed
#         if data.appointment_id:
#             cursor.execute("UPDATE Appointment SET Status = 'Completed' WHERE Appointment_id = ?", (data.appointment_id,))

#         conn.commit()
#         return {"success": True, "treatment_id": tr_id, "message": "Treatment created"}
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=400, detail=str(e))
#     finally:
#         conn.close()

# @app.put("/api/treatments/{tr_id}")
# def update_treatment(tr_id: int, data: TreatmentUpdate):
#     try:
#         rows = execute_delete_or_update(
#             "UPDATE Treatment SET Symptom = ?, Diagnosis = ? WHERE Treatment_id = ?",
#             (data.symptom, data.diagnosis, tr_id)
#         )
#         if rows == 0:
#             raise HTTPException(status_code=404, detail="Treatment not found")
#         return {"success": True, "message": "Treatment updated"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=str(e))

# @app.delete("/api/treatments/{tr_id}")
# def delete_treatment(tr_id: int):
#     try:
#         rows = execute_delete_or_update("DELETE FROM Treatment WHERE Treatment_id = ?", (tr_id,))
#         if rows == 0:
#             raise HTTPException(status_code=404, detail="Treatment not found")
#         return {"success": True, "message": "Treatment deleted"}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=str(e))

# # --- 4. STAFF API (DOCTORS & NURSES) ---
# @app.post("/api/doctors")
# def create_doctor(data: StaffCreate):
#     conn = get_connection()
#     try:
#         cursor = conn.cursor()
#         cursor.execute("INSERT INTO Doctor (Doctor_name, Doctor_time) VALUES (?, ?)", (data.doctor_name, data.doctor_time))
#         doc_id = cursor.lastrowid
#         if data.phones:
#             for ph in set(data.phones.split(",")):
#                 if ph.strip():
#                     cursor.execute("INSERT INTO DoctorPhone (Doctor_phone, Doctor_id) VALUES (?, ?)", (ph.strip(), doc_id))
#         conn.commit()
#         return {"success": True, "doctor_id": doc_id}
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=400, detail=str(e))
#     finally:
#         conn.close()

# @app.put("/api/doctors/{doc_id}")
# def update_doctor(doc_id: int, data: StaffCreate):
#     conn = get_connection()
#     try:
#         cursor = conn.cursor()
#         cursor.execute("UPDATE Doctor SET Doctor_name = ?, Doctor_time = ? WHERE Doctor_id = ?", (data.doctor_name, data.doctor_time, doc_id))
#         cursor.execute("DELETE FROM DoctorPhone WHERE Doctor_id = ?", (doc_id,))
#         if data.phones:
#             for ph in set(data.phones.split(",")):
#                 if ph.strip():
#                     cursor.execute("INSERT INTO DoctorPhone (Doctor_phone, Doctor_id) VALUES (?, ?)", (ph.strip(), doc_id))
#         conn.commit()
#         return {"success": True}
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=400, detail=str(e))
#     finally:
#         conn.close()

# @app.delete("/api/doctors/{doc_id}")
# def delete_doctor(doc_id: int):
#     try:
#         execute_delete_or_update("DELETE FROM Doctor WHERE Doctor_id = ?", (doc_id,))
#         return {"success": True}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=f"ไม่สามารถลบแพทย์ได้เนื่องจากมีประวัติการตรวจหรือการนัดหมายผูกอยู่ ({str(e)})")

# @app.post("/api/nurses")
# def create_nurse(data: StaffCreate):
#     conn = get_connection()
#     try:
#         cursor = conn.cursor()
#         cursor.execute("INSERT INTO Nurse (Nurse_name, Nurse_time) VALUES (?, ?)", (data.nurse_name, data.nurse_time))
#         nurse_id = cursor.lastrowid
#         if data.phones:
#             for ph in set(data.phones.split(",")):
#                 if ph.strip():
#                     cursor.execute("INSERT INTO NursePhone (Nurse_phone, Nurse_id) VALUES (?, ?)", (ph.strip(), nurse_id))
#         conn.commit()
#         return {"success": True, "nurse_id": nurse_id}
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=400, detail=str(e))
#     finally:
#         conn.close()

# @app.put("/api/nurses/{nurse_id}")
# def update_nurse(nurse_id: int, data: StaffCreate):
#     conn = get_connection()
#     try:
#         cursor = conn.cursor()
#         cursor.execute("UPDATE Nurse SET Nurse_name = ?, Nurse_time = ? WHERE Nurse_id = ?", (data.nurse_name, data.nurse_time, nurse_id))
#         cursor.execute("DELETE FROM NursePhone WHERE Nurse_id = ?", (nurse_id,))
#         if data.phones:
#             for ph in set(data.phones.split(",")):
#                 if ph.strip():
#                     cursor.execute("INSERT INTO NursePhone (Nurse_phone, Nurse_id) VALUES (?, ?)", (ph.strip(), nurse_id))
#         conn.commit()
#         return {"success": True}
#     except Exception as e:
#         conn.rollback()
#         raise HTTPException(status_code=400, detail=str(e))
#     finally:
#         conn.close()

# @app.delete("/api/nurses/{nurse_id}")
# def delete_nurse(nurse_id: int):
#     try:
#         execute_delete_or_update("DELETE FROM Nurse WHERE Nurse_id = ?", (nurse_id,))
#         return {"success": True}
#     except Exception as e:
#         raise HTTPException(status_code=400, detail=f"ไม่สามารถลบพยาบาลได้ ({str(e)})")

# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
