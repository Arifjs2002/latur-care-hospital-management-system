-- =====================================================================
-- Latur Care - Smart Hospital Management System
-- SQLite database schema (schema version 1)
--
-- Later changes are applied by database/migrations.py, which tracks the
-- current version in SQLite's built-in "PRAGMA user_version" counter.
-- Foreign keys are switched on by database/db.py (PRAGMA foreign_keys=ON).
-- =====================================================================

-- Administrator accounts --------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT    NOT NULL,          -- pbkdf2_sha256$iterations$salt$hash
    full_name      TEXT    NOT NULL,
    role           TEXT    NOT NULL DEFAULT 'Administrator',
    created_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Key/value application settings (hospital profile, theme, etc.) -----------
CREATE TABLE IF NOT EXISTS app_settings (
    setting_key    TEXT PRIMARY KEY,
    setting_value  TEXT
);

-- Patients ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS patients (
    patient_id               TEXT PRIMARY KEY,          -- LC-PAT-0001
    full_name                TEXT NOT NULL,
    date_of_birth            TEXT NOT NULL,             -- YYYY-MM-DD
    gender                   TEXT NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    blood_group              TEXT CHECK (blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    mobile                   TEXT NOT NULL,
    address                  TEXT,
    city                     TEXT,
    emergency_contact_name   TEXT,
    emergency_contact_phone  TEXT,
    medical_history          TEXT,
    photo_path               TEXT,
    registration_date        TEXT NOT NULL,             -- YYYY-MM-DD
    is_demo                  INTEGER NOT NULL DEFAULT 0, -- 1 = fictional sample record
    created_at               TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at               TEXT
);

-- Doctors -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id          TEXT PRIMARY KEY,                -- LC-DOC-0001
    full_name          TEXT NOT NULL,
    specialization     TEXT NOT NULL,
    qualification      TEXT NOT NULL,
    mobile             TEXT NOT NULL,
    email              TEXT NOT NULL UNIQUE COLLATE NOCASE,
    available_days     TEXT NOT NULL DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat',
    available_from     TEXT NOT NULL DEFAULT '09:00',   -- HH:MM (24 h)
    available_to       TEXT NOT NULL DEFAULT '17:00',
    consultation_fee   REAL NOT NULL DEFAULT 0 CHECK (consultation_fee >= 0),
    experience_years   INTEGER NOT NULL DEFAULT 0 CHECK (experience_years >= 0),
    status             TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    is_demo            INTEGER NOT NULL DEFAULT 0,
    created_at         TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at         TEXT,
    CHECK (available_from < available_to)
);

-- Appointments --------------------------------------------------------------
-- ON DELETE RESTRICT: a patient/doctor that still has appointments cannot be
-- deleted by accident; the application asks the user first.
CREATE TABLE IF NOT EXISTS appointments (
    appointment_id    TEXT PRIMARY KEY,                 -- LC-APT-00001
    patient_id        TEXT NOT NULL REFERENCES patients (patient_id) ON DELETE RESTRICT,
    doctor_id         TEXT NOT NULL REFERENCES doctors (doctor_id) ON DELETE RESTRICT,
    appointment_date  TEXT NOT NULL,                    -- YYYY-MM-DD
    appointment_time  TEXT NOT NULL,                    -- HH:MM (24 h)
    reason            TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'Pending'
                      CHECK (status IN ('Pending', 'Confirmed', 'Completed', 'Cancelled')),
    notes             TEXT,
    is_demo           INTEGER NOT NULL DEFAULT 0,
    created_at        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at        TEXT
);

-- Medicine inventory --------------------------------------------------------
CREATE TABLE IF NOT EXISTS medicines (
    medicine_id         TEXT PRIMARY KEY,               -- LC-MED-0001
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,
    manufacturer        TEXT NOT NULL,
    batch_number        TEXT NOT NULL,
    quantity            INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    unit_price          REAL NOT NULL CHECK (unit_price >= 0),
    manufacturing_date  TEXT NOT NULL,
    expiry_date         TEXT NOT NULL,
    supplier_name       TEXT,
    supplier_contact    TEXT,
    reorder_level       INTEGER NOT NULL DEFAULT 20 CHECK (reorder_level >= 0),
    is_demo             INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at          TEXT,
    UNIQUE (name, batch_number),
    CHECK (expiry_date > manufacturing_date)
);

-- History of every stock movement (stock in / stock out / billing) ----------
CREATE TABLE IF NOT EXISTS stock_transactions (
    transaction_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id     TEXT NOT NULL REFERENCES medicines (medicine_id) ON DELETE CASCADE,
    change_qty      INTEGER NOT NULL,                   -- +ve = in, -ve = out
    reason          TEXT NOT NULL,
    reference       TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Invoices ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bills (
    invoice_no            TEXT PRIMARY KEY,             -- LC-INV-00001
    patient_id            TEXT NOT NULL REFERENCES patients (patient_id) ON DELETE RESTRICT,
    doctor_id             TEXT REFERENCES doctors (doctor_id) ON DELETE RESTRICT,
    appointment_id        TEXT REFERENCES appointments (appointment_id) ON DELETE SET NULL,
    invoice_date          TEXT NOT NULL,                -- YYYY-MM-DD
    consultation_charges  REAL NOT NULL DEFAULT 0 CHECK (consultation_charges >= 0),
    medicine_charges      REAL NOT NULL DEFAULT 0 CHECK (medicine_charges >= 0),
    service_charges       REAL NOT NULL DEFAULT 0 CHECK (service_charges >= 0),
    service_description   TEXT,
    discount              REAL NOT NULL DEFAULT 0 CHECK (discount >= 0),
    subtotal              REAL NOT NULL DEFAULT 0,
    total_amount          REAL NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    payment_status        TEXT NOT NULL DEFAULT 'Unpaid' CHECK (payment_status IN ('Paid', 'Unpaid')),
    payment_method        TEXT,
    notes                 TEXT,
    pdf_path              TEXT,
    is_demo               INTEGER NOT NULL DEFAULT 0,
    created_at            TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    CHECK (discount <= subtotal)
);

-- Medicine lines on an invoice ----------------------------------------------
CREATE TABLE IF NOT EXISTS bill_items (
    item_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no   TEXT NOT NULL REFERENCES bills (invoice_no) ON DELETE CASCADE,
    medicine_id  TEXT REFERENCES medicines (medicine_id) ON DELETE SET NULL,
    description  TEXT NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   REAL NOT NULL CHECK (unit_price >= 0),
    line_total   REAL NOT NULL CHECK (line_total >= 0)
);

-- Activity log shown on the dashboard ---------------------------------------
CREATE TABLE IF NOT EXISTS activity_log (
    log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    module      TEXT NOT NULL,
    action      TEXT NOT NULL,
    details     TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
