-- Run once on an existing MySQL/MariaDB database before deploying this version.
-- Existing phone records are intentionally left unclassified; verify each patient's
-- primary number and set Is_primary = 1 for that number.
ALTER TABLE PatientPhone
    ADD COLUMN Is_primary TINYINT(1) NOT NULL DEFAULT 0
    COMMENT '1 for the patient primary number, 0 for other contact numbers';
