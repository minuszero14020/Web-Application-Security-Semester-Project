-- Clinic Appointment & Lab Records Portal (CY-351)
-- Phase 1 Seed Data (All password hashes generated with Werkzeug PBKDF2-SHA256)

USE clinic_portal;

-- Plaintext credentials for Phase 1 testing:
--   admin     -> Admin@123
--   doctor_a  -> DoctorA@123
--   doctor_b  -> DoctorB@123
--   patient_1 -> Patient1@123  (assigned to Doctor A)
--   patient_2 -> Patient2@123  (assigned to Doctor B)

INSERT INTO users (id, username, email, password_hash, full_name, role, specialization, phone, assigned_doctor_id) VALUES
(1, 'admin',     'admin@clinic.local',    'pbkdf2:sha256:1000000$tkViUw6AeNNgD0EW$8a2b027fdb805174193597b2014e1828b11e59ecc4e68231ca67368ed6476d96', 'Dr. Tariq Mahmood',  'admin',   'Clinic Administration', '+92-51-5550100', NULL),
(2, 'doctor_a',  'doctor.a@clinic.local', 'pbkdf2:sha256:1000000$ndZPtE16RCfYma4c$94ea6fc88674ba187747338dd317bc7184fbc9c504ca26b7349d657b38b54946', 'Dr. Ayesha Khan',    'doctor',  'Cardiology',            '+92-51-5550101', NULL),
(3, 'doctor_b',  'doctor.b@clinic.local', 'pbkdf2:sha256:1000000$uLo81OH3PNuCBz4G$e453fa1d95ec7359791334387ad09685ffc2c453e08fa935ec1ca068adcbf3f9', 'Dr. Bilal Siddiqui', 'doctor',  'Internal Medicine',     '+92-51-5550102', NULL),
(4, 'patient_1', 'patient1@clinic.local', 'pbkdf2:sha256:1000000$h1uyF2qog3haIERb$62e8918d287fd19cd369dbeb8d3ab9e47d46655816dd38e9150f0961722f0065', 'Ali Raza',           'patient', NULL,                    '+92-300-5550201', 2),
(5, 'patient_2', 'patient2@clinic.local', 'pbkdf2:sha256:1000000$0DkmbOsnhNYhZ8rf$bce5d467a1889130181198ce85bb2e521b6d371d5b6ff051a90546bde062350d', 'Sara Ahmed',         'patient', NULL,                    '+92-300-5550202', 3);

-- Appointments spanning all 4 workflow states
INSERT INTO appointments (id, patient_id, doctor_id, appointment_date, symptoms, status) VALUES
(1, 4, 2, '2026-11-20 09:30:00', 'Recurring chest tightness and mild dizziness during morning walks.', 'RECORD_ISSUED'),
(2, 4, 2, '2026-11-25 11:00:00', 'Follow-up blood pressure review and ECG clearance.',               'COMPLETED'),
(3, 4, 2, '2026-12-02 10:00:00', 'Annual cardiac preventive checkup requested.',                     'REQUESTED'),
(4, 5, 3, '2026-11-21 14:00:00', 'Persistent fatigue, low hemoglobin symptoms, and mild fever.',       'RECORD_ISSUED'),
(5, 5, 3, '2026-11-28 15:30:00', 'Thyroid panel and iron supplement follow-up consultation.',        'CONFIRMED');

-- Medical records (including sensitive internal_notes)
INSERT INTO medical_records (id, appointment_id, patient_id, doctor_id, diagnosis, prescription, internal_notes) VALUES
(1, 1, 4, 2, 'Borderline Stage-1 Hypertension', 'Amlodipine 5mg once daily for 30 days; low-sodium DASH diet', 'INTERNAL CLINIC NOTE: Patient reported unverified family history of arrhythmia and acute work anxiety; hold formal stress-echo referral pending cardiology peer review.'),
(2, 4, 5, 3, 'Iron Deficiency Anemia',          'Ferrous Sulfate 325mg OD + Vitamin C 500mg for 60 days',      'INTERNAL CLINIC NOTE: Serum ferritin critically low (8 ng/mL); flagged for private secondary hematology screening and insurance pre-authorization review.');

-- Sample lab report metadata
INSERT INTO lab_files (id, record_id, uploaded_by, original_filename, stored_path, mime_type) VALUES
(1, 1, 2, 'patient1_ecg_report.txt', 'patient1_ecg_report.txt', 'text/plain'),
(2, 2, 3, 'patient2_cbc_panel.txt',  'patient2_cbc_panel.txt',  'text/plain');

-- Initial audit log entries
INSERT INTO audit_logs (user_id, action, target_type, target_id, ip_address, details) VALUES
(1, 'SYSTEM_INIT',   'database',       'clinic_portal', '127.0.0.1', 'Phase 1 clinic database initialized with baseline users and clinical records.'),
(2, 'LOGIN_SUCCESS', 'user',           '2',             '127.0.0.1', 'Doctor A signed in from clinic workstation.'),
(2, 'RECORD_CREATED','medical_record', '1',             '127.0.0.1', 'Issued medical record #1 for appointment #1 (patient_1).'),
(2, 'FILE_UPLOADED', 'lab_file',       '1',             '127.0.0.1', 'Uploaded ECG lab summary patient1_ecg_report.txt to record #1.'),
(3, 'RECORD_CREATED','medical_record', '2',             '127.0.0.1', 'Issued medical record #2 for appointment #4 (patient_2).'),
(3, 'FILE_UPLOADED', 'lab_file',       '2',             '127.0.0.1', 'Uploaded CBC panel patient2_cbc_panel.txt to record #2.');

