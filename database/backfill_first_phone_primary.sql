-- For existing records without a primary number, mark the first number currently
-- displayed (alphabetically first) as primary. This cannot recover original entry order.
UPDATE PatientPhone AS p
JOIN (
    SELECT Patient_id, MIN(Patient_phone) AS first_phone
    FROM (SELECT Patient_id, Patient_phone, Is_primary FROM PatientPhone) AS existing_phones
    GROUP BY Patient_id
    HAVING MAX(Is_primary) = 0
) AS first_number
    ON first_number.Patient_id = p.Patient_id
   AND first_number.first_phone = p.Patient_phone
SET p.Is_primary = 1;

UPDATE DoctorPhone AS p
JOIN (
    SELECT Doctor_id, MIN(Doctor_phone) AS first_phone
    FROM (SELECT Doctor_id, Doctor_phone, Is_primary FROM DoctorPhone) AS existing_phones
    GROUP BY Doctor_id
    HAVING MAX(Is_primary) = 0
) AS first_number
    ON first_number.Doctor_id = p.Doctor_id
   AND first_number.first_phone = p.Doctor_phone
SET p.Is_primary = 1;

UPDATE NursePhone AS p
JOIN (
    SELECT Nurse_id, MIN(Nurse_phone) AS first_phone
    FROM (SELECT Nurse_id, Nurse_phone, Is_primary FROM NursePhone) AS existing_phones
    GROUP BY Nurse_id
    HAVING MAX(Is_primary) = 0
) AS first_number
    ON first_number.Nurse_id = p.Nurse_id
   AND first_number.first_phone = p.Nurse_phone
SET p.Is_primary = 1;
