# Database Schema – Latur Care

- **Engine:** SQLite 3 (file `data/latur_care.db`, created automatically)
- **Schema version:** 2 (stored in `PRAGMA user_version`)
- **Foreign keys:** enabled on every connection (`PRAGMA foreign_keys = ON`)
- **Queries:** always parameterised (`?` placeholders)

## 1. Entity–relationship overview

```
 users            app_settings        activity_log
 (stand-alone)    (key/value)         (audit trail)

 patients 1 ────< appointments >──── 1 doctors
    │ 1               │ 0..1               │ 1
    │                 │                    │
    └────────< bills >┘────────────────────┘
                 │ 1
                 └──────< bill_items >──── 0..1 medicines 1 ────< stock_transactions
```

- A patient has many appointments and many invoices (bills).
- A doctor has many appointments and many invoices.
- An invoice may be linked to one appointment (optional; walk-in invoices have none).
- An invoice has many medicine lines (bill_items). Each line may point to a medicine batch.
- Every stock movement of a medicine is a row in stock_transactions.

## 2. Tables

### users
| Column | Type | Rules |
|---|---|---|
| user_id | INTEGER | **PK**, autoincrement |
| username | TEXT | NOT NULL, **UNIQUE** (case-insensitive) |
| password_hash | TEXT | NOT NULL – `pbkdf2_sha256$iterations$salt$hash` |
| full_name | TEXT | NOT NULL |
| role | TEXT | default `Administrator` |
| created_at | TEXT | default now |
| last_login | TEXT | added by migration v2 |

### app_settings
| Column | Type | Rules |
|---|---|---|
| setting_key | TEXT | **PK** |
| setting_value | TEXT | |

Stores the hospital profile (name, address, phone, email, registration no.), the demo-data
flag, and the "last issued ID" counters (`last_id_patients`, …).

### patients
| Column | Type | Rules |
|---|---|---|
| patient_id | TEXT | **PK**, format `LC-PAT-0001` |
| full_name | TEXT | NOT NULL |
| date_of_birth | TEXT | NOT NULL, `YYYY-MM-DD` (age is calculated) |
| gender | TEXT | CHECK in (Male, Female, Other) |
| blood_group | TEXT | CHECK in (A+, A-, B+, B-, AB+, AB-, O+, O-) |
| mobile | TEXT | NOT NULL (validated: 10 digits, starts 6-9) |
| address, city | TEXT | city = taluka (Latur, Ausa, …) |
| emergency_contact_name / _phone | TEXT | optional |
| medical_history | TEXT | optional |
| photo_path | TEXT | relative path inside `data/` |
| registration_date | TEXT | NOT NULL |
| is_demo | INTEGER | 1 = fictional sample record |
| created_at / updated_at | TEXT | timestamps |

Unique index `uq_patient_name_mobile (full_name COLLATE NOCASE, mobile)` prevents duplicates.

### doctors
| Column | Type | Rules |
|---|---|---|
| doctor_id | TEXT | **PK**, format `LC-DOC-0001` |
| full_name, specialization, qualification, mobile | TEXT | NOT NULL |
| email | TEXT | NOT NULL, **UNIQUE** (case-insensitive) |
| available_days | TEXT | e.g. `Mon,Tue,Wed,Thu,Fri,Sat` |
| available_from / available_to | TEXT | `HH:MM`, CHECK from < to |
| consultation_fee | REAL | CHECK ≥ 0 |
| experience_years | INTEGER | CHECK ≥ 0 |
| status | TEXT | CHECK in (Active, Inactive) |
| is_demo, created_at, updated_at | | |

### appointments
| Column | Type | Rules |
|---|---|---|
| appointment_id | TEXT | **PK**, format `LC-APT-00001` |
| patient_id | TEXT | **FK → patients**, ON DELETE RESTRICT |
| doctor_id | TEXT | **FK → doctors**, ON DELETE RESTRICT |
| appointment_date | TEXT | `YYYY-MM-DD` |
| appointment_time | TEXT | `HH:MM` (24-hour, 30-minute slots) |
| reason | TEXT | NOT NULL |
| status | TEXT | CHECK in (Pending, Confirmed, Completed, Cancelled) |
| notes, is_demo, created_at, updated_at | | |

**Conflict prevention index:**
`CREATE UNIQUE INDEX uq_doctor_slot ON appointments (doctor_id, appointment_date, appointment_time) WHERE status <> 'Cancelled'`
This partial unique index lets a cancelled slot be booked again, but never allows two active
bookings for the same doctor and slot.

### medicines
| Column | Type | Rules |
|---|---|---|
| medicine_id | TEXT | **PK**, format `LC-MED-0001` |
| name, category, manufacturer, batch_number | TEXT | NOT NULL; UNIQUE (name, batch_number) |
| quantity | INTEGER | **CHECK ≥ 0** (stock can never be negative) |
| unit_price | REAL | CHECK ≥ 0 |
| manufacturing_date, expiry_date | TEXT | CHECK expiry > manufacturing |
| supplier_name, supplier_contact | TEXT | |
| reorder_level | INTEGER | low-stock threshold, CHECK ≥ 0 |
| is_demo, created_at, updated_at | | |

### stock_transactions
| Column | Type | Rules |
|---|---|---|
| transaction_id | INTEGER | **PK** |
| medicine_id | TEXT | **FK → medicines**, ON DELETE CASCADE |
| change_qty | INTEGER | +in / −out |
| reason | TEXT | Opening Stock, Billing, Purchase, Invoice Deleted, … |
| reference | TEXT | e.g. invoice number |
| created_at | TEXT | |

### bills (invoices)
| Column | Type | Rules |
|---|---|---|
| invoice_no | TEXT | **PK**, format `LC-INV-00001` |
| patient_id | TEXT | **FK → patients**, RESTRICT |
| doctor_id | TEXT | **FK → doctors**, RESTRICT |
| appointment_id | TEXT | **FK → appointments**, ON DELETE SET NULL |
| invoice_date | TEXT | not in the future |
| consultation_charges, medicine_charges, service_charges | REAL | CHECK ≥ 0 |
| service_description | TEXT | required when service charges > 0 |
| discount | REAL | CHECK ≥ 0 and CHECK discount ≤ subtotal |
| subtotal, total_amount | REAL | total = subtotal − discount, CHECK total ≥ 0 |
| payment_status | TEXT | CHECK in (Paid, Unpaid) |
| payment_method | TEXT | Cash, UPI, Debit/Credit Card, Net Banking, Insurance |
| notes, pdf_path, is_demo, created_at | | |

### bill_items
| Column | Type | Rules |
|---|---|---|
| item_id | INTEGER | **PK** |
| invoice_no | TEXT | **FK → bills**, ON DELETE CASCADE |
| medicine_id | TEXT | **FK → medicines**, ON DELETE SET NULL (the line keeps its description) |
| description | TEXT | medicine name + batch at the time of billing |
| quantity | INTEGER | CHECK > 0 |
| unit_price, line_total | REAL | CHECK ≥ 0 |

### activity_log
`log_id` PK, `module`, `action`, `details`, `created_at`. This is the source of the dashboard's
"Recent Activities" panel.

## 3. Delete rules (relationship safeguards)

| Action | What happens |
|---|---|
| Delete a patient with no history | Allowed after confirmation |
| Delete a patient with appointments/invoices | Blocked by the model. The user must confirm a second, explicit warning, then the patient and their history are deleted in **one transaction** |
| Delete a doctor with appointments/invoices | **Blocked**; the user is told to mark the doctor *Inactive* |
| Delete an appointment | Allowed; any linked invoice keeps its data (`appointment_id` → NULL) |
| Delete an invoice | Allowed; its medicine quantities are returned to stock in the same transaction |
| Delete a medicine | Allowed; invoice lines keep their description, stock history is removed |

## 4. Indexes (migration v2)

`idx_patients_name`, `idx_appointments_date`, `idx_appointments_patient`, `idx_bills_date`,
`idx_bills_patient`, `idx_medicines_expiry` (speed), plus the two unique indexes above
(`uq_patient_name_mobile`, `uq_doctor_slot`).

## 5. Migrations

| Version | Change |
|---|---|
| 0 → 1 | Create all tables from `database/schema.sql` |
| 1 → 2 | Indexes, duplicate/conflict unique indexes, `users.last_login` column |

`database/migrations.py` reads `PRAGMA user_version`. It applies each newer migration inside
its own transaction and updates the version. Before upgrading an existing database it saves
`backups/pre_migration_vN_<time>.db`. A database from a newer app version is refused instead
of being damaged.

## 6. Transactions used

- Adding/updating any record (ID generation + insert + activity log)
- Creating an invoice (invoice + lines + stock deduction for every line)
- Deleting an invoice (stock restored + invoice removed)
- Deleting a patient with history (invoices + appointments + patient)
- Stock in/out (quantity update + stock_transactions row)
- Saving the hospital profile, removing demo data, each migration step
