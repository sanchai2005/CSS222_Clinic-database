-- ====================================================================
-- DATABASE SCHEMA FOR CLINIC PATIENT APPOINTMENT MANAGEMENT SYSTEM
-- Subject: CSS222 Database Systems Project
-- Dialect: SQLite 3 (Standard SQL Compliant)
-- ====================================================================

-- 1. เปิดการทำงานของ FOREIGN KEY Constraint สำหรับ SQLite
PRAGMA foreign_keys = ON;

-- ลบตารางเดิมถ้ามีอยู่แล้ว (เรียงลำดับจากตารางลูก -> ตารางแม่)
DROP TABLE IF EXISTS Treatment;
DROP TABLE IF EXISTS Appointment;
DROP TABLE IF EXISTS NursePhone;
DROP TABLE IF EXISTS Nurse;
DROP TABLE IF EXISTS DoctorPhone;
DROP TABLE IF EXISTS Doctor;
DROP TABLE IF EXISTS PatientPhone;
DROP TABLE IF EXISTS Patient;

-- ====================================================================
-- 1. ตาราง PATIENT (ข้อมูลผู้ป่วย)
-- เหตุผล:
-- - เป็น Entity หลักที่เก็บข้อมูลอัตลักษณ์ของคนไข้ (Demographic Info)
-- - ไม่เก็บเบอร์โทรศัพท์ไว้ในตารางนี้โดยตรง เพื่อปฏิบัติตามกฎ 1NF (Atomic Value)
-- ====================================================================
CREATE TABLE Patient (
    Patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
    Patient_name VARCHAR(150) NOT NULL,
    Patient_BirthDate DATE NOT NULL,
    Patient_address TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ====================================================================
-- 2. ตาราง PATIENTPHONE (เบอร์โทรศัพท์ผู้ป่วย)
-- เหตุผล:
-- - ใน ER Diagram เบอร์โทรศัพท์เป็น "Multi-valued Attribute" (วงรีซ้อน 2 ชั้น)
--   เพราะผู้ป่วย 1 คนอาจมีมากกว่า 1 เบอร์ (เบอร์ส่วนตัว, เบอร์บ้าน, เบอร์ญาติ)
-- - ใช้ Composite Primary Key: (Patient_id, Patient_phone) ป้องกันเบอร์ซ้ำในคนเดียวกัน
-- - ใช้ ON DELETE CASCADE: เมื่อลบคนไข้ เบอร์ที่ผูกกับคนไข้จะถูกลบอัตโนมัติ ไม่ให้เกิด Orphan Data
-- ====================================================================
CREATE TABLE PatientPhone (
    Patient_phone VARCHAR(25) NOT NULL,
    Patient_id INTEGER NOT NULL,
    PRIMARY KEY (Patient_phone, Patient_id),
    FOREIGN KEY (Patient_id) REFERENCES Patient(Patient_id) ON DELETE CASCADE ON UPDATE CASCADE
);

-- ====================================================================
-- 3. ตาราง DOCTOR (ข้อมูลแพทย์)
-- เหตุผล:
-- - เก็บข้อมูลแพทย์ผู้ทำการตรวจรักษาและให้คำปรึกษา
-- - Doctor_time: เก็บช่วงเวลาออกตรวจ/เวรปฏิบัติงาน (เช่น "จันทร์ - พุธ 09:00 - 16:00")
-- ====================================================================
CREATE TABLE Doctor (
    Doctor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    Doctor_name VARCHAR(150) NOT NULL,
    Doctor_time VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ====================================================================
-- 4. ตาราง DOCTORPHONE (เบอร์โทรศัพท์แพทย์)
-- เหตุผล:
-- - รองรับ Multi-valued attribute สำหรับแพทย์ (เบอร์ต่อภายในคลินิก, เบอร์มือถือฉุกเฉิน)
-- - Normalization ขั้นที่ 1 (1NF)
-- ====================================================================
CREATE TABLE DoctorPhone (
    Doctor_phone VARCHAR(25) NOT NULL,
    Doctor_id INTEGER NOT NULL,
    PRIMARY KEY (Doctor_phone, Doctor_id),
    FOREIGN KEY (Doctor_id) REFERENCES Doctor(Doctor_id) ON DELETE CASCADE ON UPDATE CASCADE
);

-- ====================================================================
-- 5. ตาราง NURSE (ข้อมูลพยาบาล)
-- เหตุผล:
-- - ในบริบทของคลินิก พยาบาลทำหน้าที่รับคิวจอง ทั้ง Walk-in และ Online
-- - Nurse_time: กะการทำงาน/เวลาเข้าเวรของพยาบาล
-- ====================================================================
CREATE TABLE Nurse (
    Nurse_id INTEGER PRIMARY KEY AUTOINCREMENT,
    Nurse_name VARCHAR(150) NOT NULL,
    Nurse_time VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ====================================================================
-- 6. ตาราง NURSEPHONE (เบอร์โทรศัพท์พยาบาล)
-- เหตุผล:
-- - รองรับ Multi-valued attribute สำหรับพยาบาล
-- ====================================================================
CREATE TABLE NursePhone (
    Nurse_phone VARCHAR(25) NOT NULL,
    Nurse_id INTEGER NOT NULL,
    PRIMARY KEY (Nurse_phone, Nurse_id),
    FOREIGN KEY (Nurse_id) REFERENCES Nurse(Nurse_id) ON DELETE CASCADE ON UPDATE CASCADE
);

-- ====================================================================
-- 7. ตาราง APPOINTMENT (ข้อมูลการนัดหมาย/คิวตรวจ)
-- เหตุผล:
-- - เป็นจุดเชื่อมโยง (Associative / Relationship) ระหว่าง Patient, Doctor, Nurse
-- - Duration: ระยะเวลาที่แพทย์นัดตรวจในรอบนั้น (นาทีย่อย เช่น 15, 30 นาที)
-- - Status: 'Scheduled' (รอนัด), 'In-Progress' (เข้าพบแพทย์), 'Completed' (เสร็จสิ้น), 'Cancelled' (ยกเลิก)
-- - Nurse_id: สามารถเป็น NULL ได้ในกรณีที่ผู้ป่วยจองออนไลน์ด้วยตนเองก่อนที่พยาบาลจะกดรับเรื่อง
-- ====================================================================
CREATE TABLE Appointment (
    Appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    Patient_id INTEGER NOT NULL,
    Doctor_id INTEGER NOT NULL,
    Nurse_id INTEGER,
    Appointment_Date DATE NOT NULL,
    Appointment_time TIME NOT NULL,
    Status VARCHAR(30) NOT NULL DEFAULT 'Scheduled' CHECK(Status IN ('Scheduled', 'In-Progress', 'Completed', 'Cancelled')),
    Duration INTEGER NOT NULL DEFAULT 15,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (Patient_id) REFERENCES Patient(Patient_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (Doctor_id) REFERENCES Doctor(Doctor_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (Nurse_id) REFERENCES Nurse(Nurse_id) ON DELETE SET NULL ON UPDATE CASCADE
);

-- ====================================================================
-- 8. ตาราง TREATMENT (ข้อมูลการรักษา/บันทึกผลการตรวจ)
-- เหตุผล:
-- - บริบทคลินิกกำหนดว่า: "คนไข้อาจจะมาแค่ปรึกษาก็ได้ ไม่จำเป็นต้องรับการรักษา"
--   ดังนั้นจึง "แยก" ตาราง Treatment ออกจาก Appointment อย่างชัดเจน
-- - Appointment_id เป็น UNIQUE เพื่อบังคับความสัมพันธ์แบบ 1 ต่อ 0..1
--   (นัดหมาย 1 ครั้ง มีผลการรักษาได้สูงสุด 1 รายการ หรือไม่มีก็ได้ถ้ามาแค่สอบถาม/ยกเลิก)
-- - การบันทึก Diagnosis (ผลวินิจฉัย) และ Symptom (อาการสำคัญ) เก็บไว้ที่นี่เพื่อความสมบูรณ์ของเวชระเบียน
-- ====================================================================
CREATE TABLE Treatment (
    Treatment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    Diagnosis TEXT NOT NULL,
    Symptom TEXT NOT NULL,
    Doctor_id INTEGER NOT NULL,
    Patient_id INTEGER NOT NULL,
    Appointment_id INTEGER UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (Doctor_id) REFERENCES Doctor(Doctor_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (Patient_id) REFERENCES Patient(Patient_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (Appointment_id) REFERENCES Appointment(Appointment_id) ON DELETE SET NULL ON UPDATE CASCADE
);

-- สร้าง Indexes เพื่อเพิ่มความเร็วในการสืบค้น (Performance Optimization)
CREATE INDEX IF NOT EXISTS idx_appointment_date ON Appointment(Appointment_Date);
CREATE INDEX IF NOT EXISTS idx_appointment_patient ON Appointment(Patient_id);
CREATE INDEX IF NOT EXISTS idx_appointment_doctor ON Appointment(Doctor_id);
CREATE INDEX IF NOT EXISTS idx_treatment_patient ON Treatment(Patient_id);
CREATE INDEX IF NOT EXISTS idx_treatment_doctor ON Treatment(Doctor_id);
