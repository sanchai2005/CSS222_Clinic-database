-- Run once on an existing MySQL/MariaDB database before deploying this version.
-- Existing staff phone records remain unclassified until updated in the staff page.
ALTER TABLE DoctorPhone
    ADD COLUMN Is_primary TINYINT(1) NOT NULL DEFAULT 0
    COMMENT '1 for the primary contact number';

ALTER TABLE NursePhone
    ADD COLUMN Is_primary TINYINT(1) NOT NULL DEFAULT 0
    COMMENT '1 for the primary contact number';
