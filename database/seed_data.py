"""
Seed Data Generator for Clinic Patient Appointment Management System
Generates realistic Thai medical data (> 100 records) for testing & submission.
Creates SQLite database and exports standard SQL inserts.
"""

import os
import random
import sqlite3
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "clinic.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
SQL_EXPORT_PATH = os.path.join(BASE_DIR, "seed_data.sql")

# 1. Realistic Thai Names Data
DOCTOR_DATA = [
    ("นพ. ภัทรพล วงศ์สว่าง", "จันทร์ - ศุกร์ 09:00 - 16:00", ["02-555-0101", "081-445-9821"]),
    ("พญ. นภัสสร เกียรติไพบูลย์", "อังคาร - เสาร์ 10:00 - 18:00", ["02-555-0102", "089-231-7788"]),
    ("นพ. วริศ รัตนดิลก ณ ภูเก็ต", "จันทร์, พุธ, ศุกร์ 13:00 - 20:00", ["02-555-0103", "086-778-9900"]),
    ("พญ. ปวริศา รัตนโชติ", "พฤหัสบดี - อาทิตย์ 08:30 - 15:30", ["02-555-0104", "085-332-1144"]),
    ("นพ. ธนกฤต เมธาสิทธิ์", "ทุกวัน 16:00 - 20:30", ["02-555-0105", "092-441-2356"]),
    ("พญ. กานต์พิชชา ศิริวัฒน์", "เสาร์ - อาทิตย์ 09:00 - 17:00", ["02-555-0106", "084-556-7890"]),
]

NURSE_DATA = [
    ("พว. กนกวรรณ จันทร์เรือง", "กะเช้า 07:00 - 15:30", ["02-555-0201", "087-111-2345"]),
    ("พว. วราภรณ์ วงษ์สุวรรณ", "กะบ่าย 14:30 - 22:30", ["02-555-0202", "089-444-5678"]),
    ("พว. ศิริพร บุญเสริม", "กะเช้า 08:00 - 16:30", ["02-555-0203", "083-222-3456"]),
    ("พว. พิชชาภา พงษ์ศิริ", "กะบ่าย 12:00 - 20:00", ["02-555-0204", "085-999-8877"]),
    ("พว. รุ่งทิพย์ สุวรรณมาลี", "กะเช้า 08:00 - 16:00", ["02-555-0205", "082-666-5544"]),
    ("พว. ณัฐธิดา ปานทอง", "กะบ่าย 13:00 - 21:00", ["02-555-0206", "091-777-6655"]),
]

FIRST_NAMES = [
    "สมชาย", "สมศักดิ์", "สุชาติ", "กิตติศักดิ์", "วิชัย", "เฉลิมชัย", "อนุชา", "ประเสริฐ", "ธนกร", "ปรีชา",
    "อภิสิทธิ์", "ชัชวาล", "ธีรพงษ์", "สุรศักดิ์", "พงษ์ศักดิ์", "วรวุฒิ", "เกียรติศักดิ์", "ณัฐพงษ์", "กฤษณะ", "ศุภชัย",
    "สุดา", "สมพร", "พรพิมล", "กรรณิการ์", "วรรณา", "นภาภรณ์", "อัจฉรา", "ปิยะดา", "วิไลวรรณ", "ชไมพร",
    "พัชรี", "สุพรรณี", "มยุรี", "กมลวรรณ", "เบญจมาศ", "อรทัย", "ลัดดา", "ศศิธร", "จิราภรณ์", "รพีพร",
    "ชานนท์", "ปรเมศวร์", "ชวลิต", "ศรายุทธ", "กมล", "ณัฐดนัย", "จิรวัฒน์", "จักริน", "อัครเดช", "ภูวดล",
    "ภัทรา", "ปัณฑิตา", "ณัฐริกา", "ชวัลนุช", "กัลยาณี", "ทิพวรรณ", "ศิริรัตน์", "จารุวรรณ", "มนัสนันท์", "พิชญา"
]

LAST_NAMES = [
    "ใจดี", "มีสุข", "สุขเกษม", "รัตนเสถียร", "วงศ์สวัสดิ์", "ทองดี", "เจริญพร", "สิทธิโชค", "บุญมี", "จันทร์เพ็ญ",
    "รุ่งเรือง", "ตั้งเจริญ", "คงมั่น", "ชัยชนะ", "พัฒนากุล", "เลิศวิจิตร", "ศิริโชติ", "วรพัฒน์", "ประเสริฐสุข", "ตันติพาณิชย์",
    "แสงสุวรรณ", "พิทักษ์ธรรม", "สุรพิพิธ", "ไพโรจน์", "นันทวิชัย", "โชคอำนวย", "ศรีสุวรรณ", "ธรรมรัตน์", "มงคลสวัสดิ์", "ปรีดากุล"
]

STREETS = [
    "12/4 ถ.พหลโยธิน แขวงลาดยาว เขตจตุจักร กทม.",
    "88/19 ถ.สุขุมวิท 71 แขวงคลองตันเหนือ เขตวัฒนา กทม.",
    "105/2 ถ.รามคำแหง แขวงหัวหมาก เขตบางกะปิ กทม.",
    "45/3 ถ.จรัญสนิทวงศ์ แขวงบางพลัด เขตบางพลัด กทม.",
    "67/8 ถ.งามวงศ์วาน ต.บางเขน อ.เมือง จ.นนทบุรี",
    "234/12 ถ.แจ้งวัฒนะ ต.คลองเกลือ อ.ปากเกร็ด จ.นนทบุรี",
    "59/1 ถ.เพชรเกษม แขวงบางแคเหนือ เขตบางแค กทม.",
    "312/5 ถ.รังสิต-นครนายก ต.ประชาธิปัตย์ อ.ธัญบุรี จ.ปทุมธานี",
    "9/15 ถ.บรมราชชนนี แขวงอรุณอมรินทร์ เขตบางกอกน้อย กทม.",
    "17/2 ถ.ลาดพร้าว แขวงจอมพล เขตจตุจักร กทม.",
    "54/8 ถ.ศรีนครินทร์ แขวงหนองบอน เขตประเวศ กทม.",
    "78/11 ถ.พระราม 2 แขวงท่าข้าม เขตบางขุนเทียน กทม.",
    "14/6 ถ.วิภาวดีรังสิต แขวงดอนเมือง เขตดอนเมือง กทม."
]

MEDICAL_CASES = [
    ("โรคไข้หวัดทั่วไป (Common Cold)", "มีไข้ต่ำ คัดจมูก เจ็บคอ มีน้ำมูกใส ปวดเมื่อยตัวเล็กน้อย 2 วัน"),
    ("โรคไข้หวัดใหญ่ (Influenza)", "ไข้สูง 38.8 C หนาวสั่น ปวดเมื่อยกล้ามเนื้อรุนแรง ไอแห้ง เจ็บคอ"),
    ("คอหอยและต่อมทอนซิลอักเสบ (Pharyngotonsillitis)", "เจ็บคอมากกลืนน้ำลายลำบาก ต่อมทอนซิลบวมแดง มีจุดหนองเล็กน้อย"),
    ("โรคกระเพาะอาหารอักเสบ (Gastritis)", "ปวดแสบ จุกแน่นใต้ลิ้นปี่ ท้องอืด คลื่นไส้หลังรับประทานอาหารรสจัด"),
    ("กรดไหลย้อน (GERD)", "แสบร้อนกลางอก เรอเปรี้ยว เจ็บแน่นหน้าอกช่วงหลังอาหารมื้อหนัก"),
    ("กลุ่มอาการออฟฟิศซินโดรม (Office Syndrome)", "ปวดตึงกล้ามเนื้อคอ บ่า สะบัก และหลังส่วนบน นั่งทำงานหน้าคอมพิวเตอร์นาน"),
    ("ความดันโลหิตสูง (Essential Hypertension) - ติดตามอาการ", "มาตรวจติดตามความดัน วัดได้ 138/85 mmHg สบายดี ไม่มีอาการเวียนศีรษะ"),
    ("เบาหวานชนิดที่ 2 (Type 2 Diabetes Mellitus) - ตรวจติดตาม", "มาตรวจเลือดเช็คค่าน้ำตาลสะสม สบายดี ควบคุมอาหารได้ดี"),
    ("ภูมิแพ้ผิวหนังและลมพิษ (Urticaria/Allergic dermatitis)", "ผื่นแดงคันนูนกระจายตามแขนและลำตัว สัมผัสอากาศเย็นหรือสารก่อภูมิแพ้"),
    ("ทางเดินปัสสาวะอักเสบ (Cystitis)", "ปัสสาวะกะปริดกะปรอย แสบขัด ปวดท้องน้อย"),
    ("เยื่อบุตาอักเสบจากเชื้อไวรัส (Viral Conjunctivitis)", "ตาแดงทั้งสองข้าง เคืองตา ขี้ตาใส น้ำตาไหล"),
    ("ท้องร่วงเฉียบพลัน (Acute Gastroenteritis)", "ถ่ายเหลว 4 ครั้ง คลื่นไส้ ปวดมวนท้อง ไม่มีมูกเลือด"),
    ("กล้ามเนื้ออักเสบเฉียบพลัน (Muscle Strain)", "ปวดกล้ามเนื้อต้นขาและน่อง หลังออกกำลังกายหนัก"),
    ("ตรวจสุขภาพและให้คำปรึกษาทั่วไป (General Health Consultation)", "มาขอรับคำปรึกษาเรื่องผลตรวจสุขภาพประจำปี ไม่พบความผิดปกติ แนะนำการออกกำลังกาย"),
    ("ปรึกษาเรื่องการนอนไม่หลับและความเครียด (Sleep & Stress Consultation)", "นอนหลับยาก ตื่นกลางดึก อ่อนเพลียตอนกลางวัน ให้คำแนะนำสุขอนามัยการนอน"),
    ("ขอใบรับรองแพทย์ตรวจสุขภาพเข้างาน (Medical Certificate Checkup)", "ตรวจร่างกายทั่วไป สุขภาพแข็งแรงดี ผลปกติ ออกใบรับรองแพทย์"),
]

def generate_thai_phone():
    prefixes = ["08", "09", "06"]
    return f"{random.choice(prefixes)}{random.randint(10, 99)}-{random.randint(100, 999)}-{random.randint(1000, 9999)}"

def seed_database():
    print(f"Loading schema from: {SCHEMA_PATH}")
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.executescript(schema_sql)

    sql_statements = [
        "-- CSS222 Project Mock Data Export",
        "-- Auto-generated realistic clinic dataset (> 100 records)",
        "SET FOREIGN_KEY_CHECKS = 0;"
    ]

    # 1. Insert Doctors & Phones
    print("Inserting Doctors & Phones...")
    doctor_ids = []
    for doc_name, doc_time, phones in DOCTOR_DATA:
        cursor.execute("INSERT INTO Doctor (Doctor_name, Doctor_time) VALUES (?, ?)", (doc_name, doc_time))
        d_id = cursor.lastrowid
        doctor_ids.append(d_id)
        sql_statements.append(f"INSERT INTO Doctor (Doctor_id, Doctor_name, Doctor_time) VALUES ({d_id}, '{doc_name}', '{doc_time}');")
        for phone_index, ph in enumerate(phones):
            cursor.execute("INSERT INTO DoctorPhone (Doctor_phone, Doctor_id) VALUES (?, ?)", (ph, d_id))
            is_primary = 1 if phone_index == 0 else 0
            sql_statements.append(f"INSERT INTO DoctorPhone (Doctor_phone, Doctor_id, Is_primary) VALUES ('{ph}', {d_id}, {is_primary});")

    # 2. Insert Nurses & Phones
    print("Inserting Nurses & Phones...")
    nurse_ids = []
    for n_name, n_time, phones in NURSE_DATA:
        cursor.execute("INSERT INTO Nurse (Nurse_name, Nurse_time) VALUES (?, ?)", (n_name, n_time))
        n_id = cursor.lastrowid
        nurse_ids.append(n_id)
        sql_statements.append(f"INSERT INTO Nurse (Nurse_id, Nurse_name, Nurse_time) VALUES ({n_id}, '{n_name}', '{n_time}');")
        for phone_index, ph in enumerate(phones):
            cursor.execute("INSERT INTO NursePhone (Nurse_phone, Nurse_id) VALUES (?, ?)", (ph, n_id))
            is_primary = 1 if phone_index == 0 else 0
            sql_statements.append(f"INSERT INTO NursePhone (Nurse_phone, Nurse_id, Is_primary) VALUES ('{ph}', {n_id}, {is_primary});")

    # 3. Insert Patients (110 patients)
    print("Inserting 110 Patients & Phones...")
    patient_ids = []
    base_date = datetime(2026, 11, 10)

    for i in range(1, 111):
        fname = random.choice(FIRST_NAMES)
        lname = random.choice(LAST_NAMES)
        full_name = f"{fname} {lname}"
        
        # Age between 5 and 75
        age_days = random.randint(5 * 365, 75 * 365)
        birth_date = (base_date - timedelta(days=age_days)).strftime("%Y-%m-%d")
        address = random.choice(STREETS)

        cursor.execute(
            "INSERT INTO Patient (Patient_name, Patient_BirthDate, Patient_address) VALUES (?, ?, ?)",
            (full_name, birth_date, address)
        )
        p_id = cursor.lastrowid
        patient_ids.append(p_id)
        escaped_addr = address.replace("'", "''")
        sql_statements.append(f"INSERT INTO Patient (Patient_id, Patient_name, Patient_BirthDate, Patient_address) VALUES ({p_id}, '{full_name}', '{birth_date}', '{escaped_addr}');")

        # 1 to 2 phone numbers per patient (Demonstrates Multi-valued attribute)
        ph_count = 2 if random.random() < 0.25 else 1
        used_phones = set()
        for phone_index in range(ph_count):
            phone = generate_thai_phone()
            while phone in used_phones:
                phone = generate_thai_phone()
            used_phones.add(phone)
            cursor.execute("INSERT INTO PatientPhone (Patient_phone, Patient_id) VALUES (?, ?)", (phone, p_id))
            is_primary = 1 if phone_index == 0 else 0
            sql_statements.append(f"INSERT INTO PatientPhone (Patient_phone, Patient_id, Is_primary) VALUES ('{phone}', {p_id}, {is_primary});")

    # 4. Insert Appointments (130 appointments)
    print("Inserting 130 Appointments...")
    appointment_ids = []
    
    # We generate appointments across 3 time windows:
    # 1) Past 14 days (Mostly 'Completed' or 'Cancelled')
    # 2) Today (A mix of 'In-Progress', 'Completed', and 'Scheduled')
    # 3) Next 7 days ('Scheduled')
    
    appointment_records = []
    for i in range(1, 131):
        p_id = random.choice(patient_ids)
        d_id = random.choice(doctor_ids)
        # Nurse is optional if self-booked online, but 85% have nurse assigned
        n_id = random.choice(nurse_ids) if random.random() < 0.85 else None

        # Determine date category
        r = random.random()
        if r < 0.60:
            # Past dates (1 to 14 days ago)
            days_offset = -random.randint(1, 14)
            status = "Completed" if random.random() < 0.90 else "Cancelled"
        elif r < 0.80:
            # Today
            days_offset = 0
            sub_r = random.random()
            if sub_r < 0.4:
                status = "Completed"
            elif sub_r < 0.7:
                status = "In-Progress"
            else:
                status = "Scheduled"
        else:
            # Upcoming dates (1 to 10 days ahead)
            days_offset = random.randint(1, 10)
            status = "Scheduled"

        app_date = (base_date + timedelta(days=days_offset)).strftime("%Y-%m-%d")
        hour = random.randint(9, 18)
        minute = random.choice([0, 15, 30, 45])
        app_time = f"{hour:02d}:{minute:02d}:00"
        duration = random.choice([15, 20, 30, 45])

        cursor.execute(
            """INSERT INTO Appointment 
               (Patient_id, Doctor_id, Nurse_id, Appointment_Date, Appointment_time, Status, Duration) 
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (p_id, d_id, n_id, app_date, app_time, status, duration)
        )
        app_id = cursor.lastrowid
        appointment_ids.append(app_id)
        appointment_records.append({
            "id": app_id,
            "patient_id": p_id,
            "doctor_id": d_id,
            "nurse_id": n_id,
            "date": app_date,
            "time": app_time,
            "status": status,
            "duration": duration
        })

        nurse_sql_val = str(n_id) if n_id else "NULL"
        sql_statements.append(
            f"INSERT INTO Appointment (Appointment_id, Patient_id, Doctor_id, Nurse_id, Appointment_Date, Appointment_time, Status, Duration) "
            f"VALUES ({app_id}, {p_id}, {d_id}, {nurse_sql_val}, '{app_date}', '{app_time}', '{status}', {duration});"
        )

    # 5. Insert Treatments (85 treatments)
    # Note: Not every appointment gets a treatment! Some are cancelled, some are just consultation with no clinical record,
    # and some completed appointments were general queries.
    print("Inserting Treatments for completed/in-progress appointments...")
    treatment_count = 0
    completed_apps = [a for a in appointment_records if a["status"] in ("Completed", "In-Progress")]
    random.shuffle(completed_apps)

    for app in completed_apps:
        # 85% of completed appointments get a treatment record
        if random.random() < 0.88:
            diag, symp = random.choice(MEDICAL_CASES)
            p_id = app["patient_id"]
            d_id = app["doctor_id"]
            app_id = app["id"]

            cursor.execute(
                """INSERT INTO Treatment 
                   (Diagnosis, Symptom, Doctor_id, Patient_id, Appointment_id) 
                   VALUES (?, ?, ?, ?, ?)""",
                (diag, symp, d_id, p_id, app_id)
            )
            tr_id = cursor.lastrowid
            treatment_count += 1
            sql_statements.append(
                f"INSERT INTO Treatment (Treatment_id, Diagnosis, Symptom, Doctor_id, Patient_id, Appointment_id) "
                f"VALUES ({tr_id}, '{diag}', '{symp}', {d_id}, {p_id}, {app_id});"
            )

    sql_statements.append("SET FOREIGN_KEY_CHECKS = 1;")

    # Save to SQL export file
    with open(SQL_EXPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(sql_statements))

    conn.commit()

    # Print Summary
    cursor.execute("SELECT COUNT(*) FROM Patient")
    total_p = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM PatientPhone")
    total_pp = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM Doctor")
    total_d = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM Nurse")
    total_n = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM Appointment")
    total_ap = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM Treatment")
    total_tr = cursor.fetchone()[0]

    conn.close()

    print("\n[SUCCESS] Seed Data Generation Completed Successfully!")
    print(f"[INFO] Summary of Database Records in {DB_PATH}:")
    print(f"   - Patients: {total_p} records")
    print(f"   - Patient Phones: {total_pp} records")
    print(f"   - Doctors: {total_d} records")
    print(f"   - Nurses: {total_n} records")
    print(f"   - Appointments: {total_ap} records")
    print(f"   - Treatments: {total_tr} records")
    print(f"   - Total records in DB: {total_p + total_pp + total_d + total_n + total_ap + total_tr}")
    print(f"[EXPORT] SQL dump created at: {SQL_EXPORT_PATH}")

if __name__ == "__main__":
    seed_database()
