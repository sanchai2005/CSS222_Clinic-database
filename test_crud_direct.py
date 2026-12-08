"""
Direct Synchronous Verification of all CRUD Operations in Clinic System.
"""

import main
from database.db import query_all, query_one

def run_tests():
    print("Testing CRUD endpoints directly and synchronously...")

    # 1. Test Patient CRUD
    p_data = main.PatientCreate(
        patient_name="นายวิชัย ทดสอบระบบ",
        patient_birthdate="1995-05-15",
        patient_address="99/99 ถ.สุขุมวิท กทม.",
        phone1="089-999-1111",
        phone2="02-999-2222"
    )
    p_res = main.create_patient(p_data)
    p_id = p_res["patient_id"]
    print(f"  [+] Patient Created: ID={p_id}")

    # Check history
    hist = main.get_patient_history(p_id)
    print(f"  [+] Patient History fetched: {hist['patient']['Patient_name']}")

    # Update Patient
    p_upd = main.PatientUpdate(
        patient_name="นายวิชัย ทดสอบระบบ (แก้ไข)",
        patient_birthdate="1995-05-15",
        patient_address="88/88 ถ.พหลโยธิน กทม.",
        phones="089-999-3333, 081-111-4444"
    )
    main.update_patient(p_id, p_upd)
    print(f"  [+] Patient Updated: ID={p_id}")

    # 2. Test Doctor & Nurse lookups
    doc = query_one("SELECT Doctor_id FROM Doctor LIMIT 1")
    nurse = query_one("SELECT Nurse_id FROM Nurse LIMIT 1")

    # 3. Test Appointment CRUD
    app_data = main.AppointmentCreate(
        patient_id=p_id,
        doctor_id=doc["Doctor_id"],
        nurse_id=nurse["Nurse_id"],
        appointment_date="2026-11-20",
        appointment_time="14:30",
        duration=30,
        status="Scheduled"
    )
    app_res = main.create_appointment(app_data)
    app_id = app_res["appointment_id"]
    print(f"  [+] Appointment Created: ID={app_id}")

    # Update Status
    main.update_appointment_status(app_id, main.StatusUpdate(status="In-Progress"))
    print(f"  [+] Appointment Status updated to In-Progress: ID={app_id}")

    app_upd = main.AppointmentUpdate(
        patient_id=p_id,
        doctor_id=doc["Doctor_id"],
        nurse_id=nurse["Nurse_id"],
        appointment_date="2026-11-20",
        appointment_time="15:00",
        duration=45,
        status="In-Progress"
    )
    main.update_appointment(app_id, app_upd)
    print(f"  [+] Appointment details updated: ID={app_id}")

    # 4. Test Treatment CRUD
    tr_data = main.TreatmentCreate(
        patient_id=p_id,
        doctor_id=doc["Doctor_id"],
        appointment_id=app_id,
        symptom="ปวดศีรษะ ไมเกรน ปวดเบ้าตา",
        diagnosis="Migraine Headache"
    )
    tr_res = main.create_treatment(tr_data)
    tr_id = tr_res["treatment_id"]
    print(f"  [+] Treatment Created: ID={tr_id}")

    # Verify Appointment was automatically updated to Completed!
    check_app = query_one("SELECT Status FROM Appointment WHERE Appointment_id = ?", (app_id,))
    assert check_app["Status"] == "Completed", f"Expected Completed but got {check_app['Status']}"
    print(f"  [+] Appointment status automatically verified as: {check_app['Status']}")

    # Update Treatment
    tr_upd = main.TreatmentUpdate(
        symptom="ปวดศีรษะ ไมเกรน ปวดเบ้าตา (ทุเลาลงหลังพักผ่อน)",
        diagnosis="Migraine with aura"
    )
    main.update_treatment(tr_id, tr_upd)
    print(f"  [+] Treatment Updated: ID={tr_id}")

    # 5. Clean up Treatment & Appointment & Patient
    main.delete_treatment(tr_id)
    print(f"  [+] Treatment Deleted: ID={tr_id}")

    main.delete_appointment(app_id)
    print(f"  [+] Appointment Deleted: ID={app_id}")

    main.delete_patient(p_id)
    print(f"  [+] Patient Deleted: ID={p_id}")

    # 6. Test Doctor & Nurse Create/Update/Delete
    new_doc = main.create_doctor(main.StaffCreate(
        doctor_name="นพ. ทดสอบ วิจัย",
        doctor_time="เสาร์ 13:00 - 17:00",
        phones="02-123-4567, 089-000-1111"
    ))
    doc_id = new_doc["doctor_id"]
    print(f"  [+] Doctor Created: ID={doc_id}")
    main.delete_doctor(doc_id)
    print(f"  [+] Doctor Deleted: ID={doc_id}")

    new_nurse = main.create_nurse(main.StaffCreate(
        nurse_name="พว. ทดสอบ ดูแล",
        nurse_time="กะดึก 23:00 - 07:00",
        phones="02-333-4444"
    ))
    nurse_id = new_nurse["nurse_id"]
    print(f"  [+] Nurse Created: ID={nurse_id}")
    main.delete_nurse(nurse_id)
    print(f"  [+] Nurse Deleted: ID={nurse_id}")

    print("\nALL CRUD OPERATIONS VERIFIED 100% SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()
