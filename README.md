# 🏥 ระบบบริหารจัดการคลินิกและการนัดหมายผู้ป่วย (Clinic Patient Appointment Management System)
**วิชา CSS222 Database Systems Project**

---

## 📌 1. ที่มาและบริบทของระบบ (Clinic Context & Scope)

ระบบนี้จำลองการทำงานของ **คลินิกบริการสุขภาพปฐมภูมิขนาดเล็ก (Primary Healthcare Clinic)** ซึ่งมีบริบทการทำงานดังนี้:
1. **แพทย์ (Doctor):** ให้คำปรึกษาและตรวจวินิจฉัยรักษาคนไข้ตามคิวนัดหมาย
2. **พยาบาล (Nurse):** ประจำเคาน์เตอร์ คอยรับคิว คัดกรอง ซักประวัติเบื้องต้น และจัดการตารางนัดหมาย
3. **คนไข้ (Patient):** สามารถนัดหมายเข้ามาตรวจได้ 2 รูปแบบ:
   - **Walk-in:** เดินทางเข้ามาติดต่อหน้าเคาน์เตอร์คลินิก โดยพยาบาลเป็นผู้จัดคิวเข้าระบบ
   - **Online Booking:** จองคิวผ่านระบบออนไลน์ล่วงหน้า โดยเลือกแพทย์และวันเวลาที่ต้องการ
4. **ความยืดหยุ่นในการรับบริการ:** 
   > **"คนไข้อาจจะเข้ามาพบแพทย์เพื่อขอคำปรึกษาเพียงอย่างเดียวก็ได้ โดยไม่จำเป็นต้องรับการรักษาหรือรับยา"**  
   ดังนั้น ในเชิงฐานข้อมูลจึงต้องแยกตาราง **`Appointment` (การนัดหมาย/คิว)** ออกจาก **`Treatment` (เวชระเบียน/การรักษา)** อย่างเด็ดขาด เพื่อป้องกันปัญหาค่าว่าง (Null Values) และความซ้ำซ้อนของข้อมูล

---

## 🗄️ 2. สรุปโครงสร้างตารางและการออกแบบฐานข้อมูล (Relational Schema)

จาก ER Diagram (Chen Notation) ในเอกสารนำเสนอ แปลงสู่ Relational Model ได้ทั้งหมด **8 ตาราง** ดังนี้:

```text
1. Patient(Patient_id, Patient_name, Patient_BirthDate, Patient_address)
2. PatientPhone(Patient_phone, Patient_id)
3. Doctor(Doctor_id, Doctor_name, Doctor_time)
4. DoctorPhone(Doctor_phone, Doctor_id)
5. Nurse(Nurse_id, Nurse_name, Nurse_time)
6. NursePhone(Nurse_phone, Nurse_id)
7. Appointment(Appointment_id, Patient_id, Doctor_id, Nurse_id, Appointment_Date, Appointment_time, Status, Duration)
8. Treatment(Treatment_id, Diagnosis, Symptom, Doctor_id, Patient_id, Appointment_id)
```

---

## 💡 3. เจาะลึก: ทำไมถึงออกแบบตารางแบบนี้? (Database Design Rationale)

### 3.1 การจัดการ Multi-Valued Attributes (เบอร์โทรศัพท์) ตามกฎ 1NF
- ใน ER Diagram สัญลักษณ์ **วงรี 2 ชั้น** (`Patient_phone`, `Doctor_phone`, `Nurse_phone`) หมายถึง Multi-valued Attribute (บุคคล 1 คนมีได้มากกว่า 1 เบอร์ เช่น เบอร์มือถือ, เบอร์บ้าน, เบอร์ติดต่อญาติ)
- **ทำไมไม่เก็บเป็น Column รวมในตารางเดิม เช่น `081-xxx, 089-xxx`?**
  - ละเมิดกฎ **First Normal Form (1NF)** ที่กำหนดว่าข้อมูลในแต่ละช่องต้องเป็น **Atomic Value** (ค่าเดี่ยว ไม่สามารถแยกย่อยได้อีก)
  - ค้นหาด้วยเบอร์โทรยากมาก และไม่สามารถใส่ Index ให้มีประสิทธิภาพได้
- **วิธีแก้ที่ถูกต้องตามหลักวิชาการ:**  
  แตกออกมาเป็นตารางลูก (`PatientPhone`, `DoctorPhone`, `NursePhone`) โดยใช้ **Composite Primary Key** เช่น `(Patient_phone, Patient_id)` เพื่อป้องกันไม่ให้คนเดิมบันทึกเบอร์ซ้ำ และผูก Foreign Key ด้วย `ON DELETE CASCADE` เพื่อให้เวลาลบข้อมูลคนไข้ เบอร์โทรศัพท์จะถูกลบตามทันที ไม่เกิดขยะข้อมูล (Orphan Data)

### 3.2 ทำไมต้องแยกตาราง `Appointment` และ `Treatment` ออกจากกัน?
- **Appointment (การนัดหมาย):** จัดการเรื่องเวลา, แพทย์, คิวตรวจ, และพยาบาลผู้รับเรื่อง (Scheduling & Logistics)
- **Treatment (การตรวจรักษา):** จัดการเรื่องเวชระเบียน, อาการสำคัญ (Symptom) และผลการวินิจฉัยโรค (Diagnosis)
- **เหตุผลสำคัญ:**
  1. **สอดคล้องกับ Requirement:** คนไข้มาเพื่อ "ปรึกษาอย่างเดียว" ก็สามารถจบคิว (`Status = 'Completed'`) ได้โดยไม่ต้องสร้างข้อมูลในตาราง `Treatment`
  2. **ลดความสูญเปล่า (Prevent NULLs):** หากนำคอลัมน์ `Diagnosis` และ `Symptom` ไปยัดไว้ในตาราง `Appointment` คิวที่ยกเลิก หรือคิวที่มาแค่ปรึกษาจะมีค่า `NULL` กระจายอยู่เต็มตาราง ซึ่งผิดหลัก Normalization
  3. **ความสัมพันธ์ 1:1 แบบ Optional:** ในตาราง `Treatment` คอลัมน์ `Appointment_id` ถูกตั้งค่าเป็น `UNIQUE` และอนุญาตให้เป็น `NULL` ได้ (เผื่อกรณีฉุกเฉินเข้ารับการรักษาทันทีโดยไม่ผ่านการจองคิว)

### 3.3 การรักษาความถูกต้องของข้อมูล (Referential Integrity Constraints)
- **`ON DELETE RESTRICT` ใน `Appointment` และ `Treatment`:**  
  ป้องกันไม่ให้ผู้ใช้เผลอลบข้อมูลผู้ป่วย (`Patient`) หรือแพทย์ (`Doctor`) หากยังมีประวัติการนัดตรวจหรือผลการวินิจฉัยค้างอยู่ในระบบ (เวชระเบียนทางการแพทย์ต้องมีความต่อเนื่อง ป้องกันการสูญหายของประวัติ)
- **`ON DELETE SET NULL` สำหรับ `Nurse_id` ใน `Appointment`:**  
  หากมีการลบหรือปรับเปลี่ยนพยาบาล คิวนัดหมายของคนไข้จะยังคงอยู่ โดยช่องพยาบาลจะกลายเป็นค่าว่างหรือออนไลน์แทน

---

## ⚙️ 4. สคริปต์ SQL สร้างตารางบน DBMS (DDL)

ระบบได้เตรียมสคริปต์ DDL ที่ถูกต้องตามหลักมาตรฐานไว้ 2 รูปแบบในโฟลเดอร์ `database/`:

1. **`database/schema.sql` (สำหรับ SQLite 3):**  
   เปิดการทำงานของ Foreign Key ด้วย `PRAGMA foreign_keys = ON;` พร้อมสร้างตารางและ Indexes
2. **`database/schema_mysql.sql` (สำหรับ MySQL / MariaDB / phpMyAdmin):**  
   ใช้ `ENGINE=InnoDB`, `utf8mb4_unicode_ci`, และกำหนด Constraints ครบถ้วน

---

## 📊 5. ข้อมูลจำลอง (Mock Data) กว่า 450 รายการ

โปรแกรมได้จัดเตรียมสคริปต์ `database/seed_data.py` ซึ่งทำการสุ่มสร้างข้อมูลสมจริงในบริบทคลินิกไทย:
- **คนไข้ (Patient):** 110 ราย (ชื่อ-นามสกุลไทย, วันเกิด, ที่อยู่ กทม.และปริมณฑล)
- **เบอร์โทรศัพท์คนไข้ (PatientPhone):** 133 รายการ (บางคนมี 2 เบอร์เพื่อพิสูจน์ Multi-valued attribute)
- **แพทย์ (Doctor):** 6 ท่าน พร้อมตารางออกตรวจและเบอร์โทรศัพท์
- **พยาบาล (Nurse):** 6 ท่าน พร้อมกะการเข้าเวรและเบอร์โทรศัพท์
- **คิวนัดหมาย (Appointment):** 130 รายการ ครอบคลุมอดีต ปัจจุบัน และอนาคต พร้อมสถานะ Scheduled, In-Progress, Completed, Cancelled
- **ผลการตรวจรักษา (Treatment):** 76 รายการ (จำลองโรคจริง เช่น ไข้หวัดใหญ่, กรดไหลย้อน, ออฟฟิศซินโดรม, ติดตามเบาหวาน-ความดัน, ตรวจสุขภาพทั่วไป)
- **ไฟล์ส่งออก MySQL:** `database/seed_data.sql` สามารถนำไป Import เข้า MySQL / phpMyAdmin ได้ทันที

---

## 💻 6. โครงสร้างและการทำงานของโค้ดเว็บไซต์ (Web Architecture)

ระบบพัฒนาด้วย **FastAPI (Python)** ทำงานร่วมกับฐานข้อมูล **SQLite** และหน้าเว็บแบบ **Tailwind CSS Medical Theme**:

```
CSS222 PROJECT/
├── database/
│   ├── schema.sql           # DDL สคริปต์สร้างตาราง (SQLite)
│   ├── schema_mysql.sql     # DDL สคริปต์สร้างตาราง (MySQL)
│   ├── seed_data.py         # ตัวสร้าง Mock Data หลักร้อยรายการ
│   ├── seed_data.sql        # SQL Dump สำหรับนำไปรันบน MySQL
│   ├── db.py                # Database Connection Helper & Query Wrapper
│   └── clinic.db            # ไฟล์ฐานข้อมูล SQLite พร้อมใช้งานจริง
├── templates/
│   ├── base.html            # โครงร่างหน้าเว็บ Navbar ธีมคลินิก และ Modal จองคิวด่วน
│   ├── index.html           # แดชบอร์ดสรุปสถิติ & ตารางคิวตรวจวันนี้ (Today's Live Queue)
│   ├── appointments.html    # จัดการคิวนัดหมาย (กรองตามวัน/แพทย์/สถานะ, แก้ไข, ลบ)
│   ├── patients.html        # ทะเบียนคนไข้ (ค้นหา, เพิ่มคนไข้พร้อมหลายเบอร์, ประวัติการรักษา)
│   ├── treatments.html      # เวชระเบียนแพทย์ (บันทึกอาการและผลวินิจฉัย ผูกกับคิวตรวจ)
│   └── staff.html           # จัดการแพทย์และพยาบาล เวลาตรวจ และเบอร์ติดต่อ
├── static/
│   ├── css/style.css        # สไตล์ตกแต่ง ป้ายสถานะ (Badges) และแอนิเมชัน
│   └── js/app.js            # ระบบ AJAX จัดการ Modal, แจ้งเตือน Toast, และเรียก CRUD API
├── main.py                  # Backend FastAPI รันเซิร์ฟเวอร์ & จัดการ Routes ทั้งหมด
├── test_crud_direct.py      # สคริปต์ทดสอบ CRUD อัตโนมัติ (Verification Test)
└── README.md                # คู่มือและคำอธิบายระบบฉบับสมบูรณ์
```

### การรองรับ CRUD ครบทุก Entity:
- **Create:**
  - เพิ่มคนไข้พร้อมเบอร์โทรหลักและเบอร์สำรอง
  - จองคิวนัดตรวจใหม่ (เลือกรอบเวลา, แพทย์, พยาบาล, ระยะเวลานัด)
  - แพทย์บันทึกผลการตรวจรักษา (พร้อมเปลี่ยนสถานะคิวเป็น Completed อัตโนมัติ)
  - เพิ่มแพทย์และพยาบาล
- **Read:**
  - แดชบอร์ดคิววันนี้แบบ Live View
  - ค้นหาและกรองคิวนัดหมายตามวันที่ สถานะ และแพทย์
  - ค้นหาคนไข้ตามชื่อ เบอร์โทร ที่อยู่ และดู Timeline ประวัติการรักษาย้อนหลัง
- **Update:**
  - เปลี่ยนสถานะคิวตรวจแบบ Dropdown ทันที (`Scheduled` -> `In-Progress` -> `Completed`)
  - เลื่อนวันเวลานัด หรือเปลี่ยนแพทย์
  - แก้ไขข้อมูลส่วนตัวคนไข้และเบอร์โทร
  - แก้ไขผลวินิจฉัยและอาการในเวชระเบียน
- **Delete:**
  - ลบคิวนัดหมาย
  - ลบเวชระเบียน
  - ลบคนไข้ (มีระบบแจ้งเตือนและ Foreign Key ป้องกันการลบหากมีประวัติผูกอยู่)

---

## 🚀 7. วิธีการเปิดใช้งานระบบ (How to Run)

เปิด PowerShell หรือ Terminal ในโฟลเดอร์โปรเจกต์ `c:\Sanchai in university\CSS222 PROJECT` แล้วรันคำสั่ง:

```powershell
python main.py
```

เมื่อเซิร์ฟเวอร์เริ่มทำงาน เปิดเบราว์เซอร์แล้วเข้าไปที่:
👉 **`http://localhost:8000`**

### การทดสอบความถูกต้องของระบบ (Automated Tests):
สามารถรันสคริปต์ตรวจสอบการทำงานของ CRUD ทุกฟังก์ชันได้ด้วยคำสั่ง:
```powershell
python test_crud_direct.py
```
