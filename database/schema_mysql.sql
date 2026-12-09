-- ====================================================================
-- DATABASE SCHEMA FOR CLINIC PATIENT APPOINTMENT MANAGEMENT SYSTEM
-- Subject: CSS222 Database Systems Project
-- Dialect: MySQL / MariaDB (Compatible with phpMyAdmin, Workbench)
-- ====================================================================

CREATE DATABASE IF NOT EXISTS clinic_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE clinic_db;

-- ปิด Foreign key checks ชั่วคราวเพื่อ drop table ได้อย่างปลอดภัย
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS Treatment;
DROP TABLE IF EXISTS Appointment;
DROP TABLE IF EXISTS NursePhone;
DROP TABLE IF EXISTS Nurse;
DROP TABLE IF EXISTS DoctorPhone;
DROP TABLE IF EXISTS Doctor;
DROP TABLE IF EXISTS PatientPhone;
DROP TABLE IF EXISTS Patient;

SET FOREIGN_KEY_CHECKS = 1;

-- 1. ตาราง PATIENT (ผู้ป่วย)
CREATE TABLE Patient (
    Patient_id INT AUTO_INCREMENT PRIMARY KEY,
    Patient_name VARCHAR(150) NOT NULL COMMENT 'ชื่อ-นามสกุล คนไข้',
    Patient_BirthDate DATE NOT NULL COMMENT 'วันเกิด',
    Patient_address TEXT NOT NULL COMMENT 'ที่อยู่',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. ตาราง PATIENTPHONE (เบอร์โทรศัพท์ผู้ป่วย - Multi-valued attribute)
CREATE TABLE PatientPhone (
    Patient_phone VARCHAR(25) NOT NULL,
    Patient_id INT NOT NULL,
    Is_primary TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1 for the patient primary number, 0 for other contact numbers',
    PRIMARY KEY (Patient_phone, Patient_id),
    CONSTRAINT fk_pp_patient FOREIGN KEY (Patient_id) 
        REFERENCES Patient(Patient_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. ตาราง DOCTOR (แพทย์)
CREATE TABLE Doctor (
    Doctor_id INT AUTO_INCREMENT PRIMARY KEY,
    Doctor_name VARCHAR(150) NOT NULL COMMENT 'ชื่อแพทย์',
    Doctor_time VARCHAR(100) NOT NULL COMMENT 'เวลาออกตรวจ',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. ตาราง DOCTORPHONE (เบอร์โทรแพทย์)
CREATE TABLE DoctorPhone (
    Doctor_phone VARCHAR(25) NOT NULL,
    Doctor_id INT NOT NULL,
    Is_primary TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1 for the primary contact number',
    PRIMARY KEY (Doctor_phone, Doctor_id),
    CONSTRAINT fk_dp_doctor FOREIGN KEY (Doctor_id) 
        REFERENCES Doctor(Doctor_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. ตาราง NURSE (พยาบาล)
CREATE TABLE Nurse (
    Nurse_id INT AUTO_INCREMENT PRIMARY KEY,
    Nurse_name VARCHAR(150) NOT NULL COMMENT 'ชื่อพยาบาล',
    Nurse_time VARCHAR(100) NOT NULL COMMENT 'เวลาปฏิบัติงาน',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. ตาราง NURSEPHONE (เบอร์โทรพยาบาล)
CREATE TABLE NursePhone (
    Nurse_phone VARCHAR(25) NOT NULL,
    Nurse_id INT NOT NULL,
    Is_primary TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1 for the primary contact number',
    PRIMARY KEY (Nurse_phone, Nurse_id),
    CONSTRAINT fk_np_nurse FOREIGN KEY (Nurse_id) 
        REFERENCES Nurse(Nurse_id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. ตาราง APPOINTMENT (การนัดหมาย/คิว)
CREATE TABLE Appointment (
    Appointment_id INT AUTO_INCREMENT PRIMARY KEY,
    Patient_id INT NOT NULL,
    Doctor_id INT NOT NULL,
    Nurse_id INT NULL COMMENT 'พยาบาลผู้รับคิว (NULL ได้หากจองออนไลน์ยังไม่มีผู้รับงาน)',
    Appointment_Date DATE NOT NULL COMMENT 'วันนัดหมาย',
    Appointment_time TIME NOT NULL COMMENT 'เวลานัดหมาย',
    Status ENUM('Scheduled', 'In-Progress', 'Completed', 'Cancelled') NOT NULL DEFAULT 'Scheduled',
    Duration INT NOT NULL DEFAULT 15 COMMENT 'ระยะเวลานัดตรวจ (นาที)',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ap_patient FOREIGN KEY (Patient_id) 
        REFERENCES Patient(Patient_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_ap_doctor FOREIGN KEY (Doctor_id) 
        REFERENCES Doctor(Doctor_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_ap_nurse FOREIGN KEY (Nurse_id) 
        REFERENCES Nurse(Nurse_id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. ตาราง TREATMENT (การรักษา/เวชระเบียน)
CREATE TABLE Treatment (
    Treatment_id INT AUTO_INCREMENT PRIMARY KEY,
    Diagnosis TEXT NOT NULL COMMENT 'การวินิจฉัยโรค',
    Symptom TEXT NOT NULL COMMENT 'อาการสำคัญ',
    Doctor_id INT NOT NULL,
    Patient_id INT NOT NULL,
    Appointment_id INT UNIQUE NULL COMMENT 'ผูกกับคิวนัดหมาย (ถ้ามี) แบบ 1:1 หรือ NULL ถ้าตรวจรักษาทันที',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_tr_doctor FOREIGN KEY (Doctor_id) 
        REFERENCES Doctor(Doctor_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_tr_patient FOREIGN KEY (Patient_id) 
        REFERENCES Patient(Patient_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_tr_appointment FOREIGN KEY (Appointment_id) 
        REFERENCES Appointment(Appointment_id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ดัชนีสำหรับการค้นหาที่รวดเร็ว
CREATE INDEX idx_appointment_date ON Appointment(Appointment_Date);
CREATE INDEX idx_treatment_patient ON Treatment(Patient_id);
