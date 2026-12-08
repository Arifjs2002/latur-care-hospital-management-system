"""
seed_data.py
------------
Creates the administrator account and FICTIONAL demonstration data on the
first launch, so the dashboard and reports are populated for a demo.

IMPORTANT
* Every person, phone number, email and medical history here is invented.
  Mobile numbers use the placeholder series 90000xxxxx and e-mails use the
  reserved ".example" domain. Any resemblance to real people is coincidental.
* Demo rows are flagged with is_demo = 1, and Settings > Data Management can
  remove them all with one click before entering real data.
* Dates are generated RELATIVE TO THE FIRST LAUNCH DATE, so "Today's
  Appointments" and the monthly revenue chart always have data on demo day.
"""

import random
from datetime import date, datetime, timedelta

import config

DEMO_FLAG_KEY = "demo_data_initialised"

DOCTORS = [
    # name, specialization, qualification, days, from, to, fee, experience, status
    ("Aarti Deshmukh", "General Medicine", "MBBS, MD (Medicine)", "All Days", "09:00", "17:00", 400, 14, "Active"),
    ("Sameer Kulkarni", "Cardiology", "MBBS, MD, DM (Cardiology)", "Mon - Sat", "10:00", "16:00", 800, 18, "Active"),
    ("Neha Jadhav", "Pediatrics", "MBBS, DCH", "Mon - Sat", "09:00", "14:00", 500, 9, "Active"),
    ("Rahul Shinde", "Orthopedics", "MBBS, MS (Orthopaedics)", "Mon, Wed, Fri", "11:00", "18:00", 600, 12, "Active"),
    ("Pooja Pawar", "Gynecology", "MBBS, MS (OBGY)", "Mon - Sat", "10:00", "17:00", 600, 11, "Active"),
    ("Vikas Bhosale", "Dermatology", "MBBS, DDVL", "Tue, Thu, Sat", "12:00", "19:00", 500, 7, "Active"),
    ("Snehal Mane", "ENT", "MBBS, MS (ENT)", "Mon - Fri", "09:00", "15:00", 450, 8, "Active"),
    ("Amol Gaikwad", "Ophthalmology", "MBBS, MS (Ophthalmology)", "Mon - Sat", "09:00", "13:00", 450, 10, "Active"),
    ("Kiran Sawant", "Neurology", "MBBS, MD, DM (Neurology)", "Tue, Thu, Sat", "10:00", "15:00", 900, 15, "Active"),
    ("Swati Kamble", "General Medicine", "MBBS", "All Days", "16:00", "21:00", 350, 5, "Active"),
    ("Manoj Kale", "General Surgery", "MBBS, MS (General Surgery)", "Mon - Fri", "09:00", "17:00", 700, 20, "Inactive"),
]

REASONS = {
    "General Medicine": ["Fever and body ache", "Routine health check-up", "Cough and cold",
                         "Blood pressure follow-up", "Diabetes follow-up", "Acidity and stomach pain"],
    "Cardiology": ["Chest pain evaluation", "ECG review", "Hypertension follow-up", "Palpitations"],
    "Pediatrics": ["Child fever", "Vaccination consultation", "Growth check-up", "Child cough and cold"],
    "Orthopedics": ["Knee pain", "Back pain", "Fracture follow-up", "Shoulder stiffness"],
    "Gynecology": ["Antenatal check-up", "Routine consultation", "Follow-up visit"],
    "Dermatology": ["Skin allergy", "Acne treatment", "Fungal infection", "Hair fall consultation"],
    "ENT": ["Ear pain", "Throat infection", "Sinusitis", "Hearing check"],
    "Ophthalmology": ["Eye check-up", "Blurred vision", "Eye redness", "Spectacle power check"],
    "Neurology": ["Migraine", "Headache evaluation", "Numbness in hands", "Follow-up visit"],
    "General Surgery": ["Hernia consultation", "Post-operative follow-up", "Wound dressing review"],
}

MALE_NAMES = ["Aniket", "Sachin", "Ganesh", "Mahesh", "Prakash", "Rohit", "Vaibhav", "Suraj",
              "Akshay", "Dnyaneshwar", "Balaji", "Nitin", "Omkar", "Pandurang", "Tushar", "Vishal",
              "Yogesh", "Shivaji", "Datta", "Harshad"]
FEMALE_NAMES = ["Anjali", "Priyanka", "Sunita", "Kavita", "Rupali", "Shital", "Ashwini", "Manisha",
                "Pallavi", "Varsha", "Komal", "Supriya", "Rekha", "Jyoti", "Sakshi", "Madhuri",
                "Vaishali", "Archana"]
SURNAMES = ["Patil", "Pawar", "Jadhav", "Shinde", "More", "Chavan", "Kadam", "Suryawanshi",
            "Sonawane", "Bhise", "Joshi", "Deshpande", "Shaikh", "Sayyad", "Waghmare", "Biradar",
            "Hiremath", "Swami", "Mulla", "Kamble"]
AREAS = ["Shivaji Nagar", "Gandhi Chowk", "Station Road", "Market Yard", "Saraswati Colony",
         "Bus Stand Road", "Ambedkar Nagar", "Sai Nagar", "Ram Nagar", "Vivekanand Chowk"]
HISTORIES = [
    "No known chronic illness.", "Type 2 Diabetes - on oral medication.",
    "Hypertension - controlled with medication.", "Asthma since childhood.",
    "Allergic to Penicillin.", "Hypothyroidism - on daily tablet.",
    "Appendix surgery in 2019.", "Occasional migraine.", "Seasonal allergic rhinitis.",
    "Knee osteoarthritis.", "No known drug allergies.",
]
RELATIONS = {"Male": ["Father", "Brother", "Wife", "Son"], "Female": ["Husband", "Mother", "Father", "Sister"]}

MEDICINES = [
    # name, category, manufacturer, qty, price, reorder, expiry offset (days from today)
    ("Paracetamol 500 mg", "Tablet", "Deccan Pharma Labs", 850, 2.00, 100, 540),
    ("Amoxicillin 500 mg", "Capsule", "Manjara Lifesciences", 160, 9.50, 50, 420),
    ("Azithromycin 500 mg", "Tablet", "Sahyadri Remedies", 35, 22.00, 40, 300),
    ("Cetirizine 10 mg", "Tablet", "Deccan Pharma Labs", 400, 1.80, 60, 610),
    ("Pantoprazole 40 mg", "Tablet", "Godavari Healthcare", 300, 6.50, 60, 480),
    ("Metformin 500 mg", "Tablet", "Manjara Lifesciences", 520, 3.20, 100, 700),
    ("Amlodipine 5 mg", "Tablet", "Sahyadri Remedies", 260, 4.10, 60, 650),
    ("Atorvastatin 10 mg", "Tablet", "Godavari Healthcare", 12, 8.75, 40, 520),
    ("Ibuprofen 400 mg", "Tablet", "Deccan Pharma Labs", 220, 3.50, 50, 25),
    ("ORS Sachet (21 g)", "Other", "Balaghat Nutrition", 140, 20.00, 40, 380),
    ("Cough Syrup (Dextromethorphan) 100 ml", "Syrup", "Sahyadri Remedies", 45, 95.00, 20, 330),
    ("Multivitamin Syrup 200 ml", "Syrup", "Godavari Healthcare", 30, 140.00, 15, 18),
    ("Ceftriaxone 1 g Injection", "Injection", "Manjara Lifesciences", 60, 55.00, 25, 400),
    ("Ondansetron 4 mg", "Tablet", "Deccan Pharma Labs", 180, 5.00, 40, 450),
    ("Salbutamol Inhaler 200 doses", "Inhaler", "Godavari Healthcare", 8, 165.00, 10, 560),
    ("Ciprofloxacin Eye Drops 5 ml", "Drops", "Sahyadri Remedies", 40, 32.00, 15, 280),
    ("Diclofenac Gel 30 g", "Ointment", "Balaghat Nutrition", 0, 78.00, 15, 460),
    ("Vitamin D3 60000 IU", "Capsule", "Manjara Lifesciences", 90, 28.00, 30, 590),
    ("Iron + Folic Acid", "Tablet", "Deccan Pharma Labs", 350, 2.40, 80, 520),
    ("Calcium Carbonate 500 mg", "Tablet", "Godavari Healthcare", 270, 3.60, 60, 640),
    ("Montelukast 10 mg", "Tablet", "Sahyadri Remedies", 110, 11.00, 30, 410),
    ("Losartan 50 mg", "Tablet", "Manjara Lifesciences", 150, 6.80, 40, 360),
    ("Domperidone 10 mg", "Tablet", "Deccan Pharma Labs", 75, 3.00, 30, -12),
    ("Antiseptic Ointment 20 g", "Ointment", "Balaghat Nutrition", 25, 45.00, 10, -40),
]
SUPPLIERS = [("Latur Medical Distributors (Demo)", "9000030001"),
             ("Udgir Pharma Agencies (Demo)", "9000030002"),
             ("Nilanga Medico Suppliers (Demo)", "9000030003")]
SERVICES = [("Blood test (CBC)", 350), ("X-Ray", 600), ("ECG", 300), ("Dressing", 150),
            ("Blood sugar test", 120), ("Nebulisation", 200)]
PAY_METHODS = ["UPI", "UPI", "UPI", "Cash", "Cash", "Debit/Credit Card", "Net Banking", "Insurance"]


def ensure_initial_data(db):
    """Called on every start-up; only does work when something is missing."""
    from models.settings import DEFAULT_PROFILE, Settings
    from models.user import User

    user_model = User()
    if user_model.count() == 0:
        user_model.create(config.DEMO_USERNAME, config.DEMO_PASSWORD, "Hospital Administrator")

    settings = Settings()
    for key, value in DEFAULT_PROFILE.items():
        if settings.get(key) is None:
            settings.set(key, value)

    if settings.get(DEMO_FLAG_KEY) is None:
        if db.scalar("SELECT COUNT(*) FROM patients") == 0:
            load_demo_data(db)
        settings.set(DEMO_FLAG_KEY, datetime.now().strftime("%Y-%m-%d %H:%M"))


def load_demo_data(db, seed=2026):
    from models.appointment import Appointment, WEEKDAY_NAMES
    from models.bill import Bill
    from models.doctor import Doctor
    from models.patient import Patient

    rng = random.Random(seed)
    today = date.today()

    with db.transaction():
        db.execute("INSERT INTO activity_log (module, action, details) VALUES (?, ?, ?)",
                   ("System", "Database initialised", "Latur Care database created (schema v2)"))

        # ---------------- Doctors ----------------
        doctor_model = Doctor()
        doctors = []
        for i, (name, spec, qual, days, start, end, fee, exp, status) in enumerate(DOCTORS, start=1):
            doctor_id = doctor_model.add({
                "full_name": name, "specialization": spec, "qualification": qual,
                "mobile": f"90000{i:05d}", "email": f"{name.lower().replace(' ', '.')}@laturcare.example",
                "available_days": config.AVAILABILITY_PRESETS[days], "available_from": start,
                "available_to": end, "consultation_fee": fee, "experience_years": exp, "status": status,
            }, is_demo=1)
            doctors.append(doctor_model.get_by_id(doctor_id))

        # ---------------- Patients ----------------
        patient_model = Patient()
        patients = []
        used_names = set()
        for i in range(1, 41):
            gender = "Female" if i % 2 == 0 else "Male"
            while True:
                first = rng.choice(FEMALE_NAMES if gender == "Female" else MALE_NAMES)
                last = rng.choice(SURNAMES)
                if (first, last) not in used_names:
                    used_names.add((first, last))
                    break
            age = rng.choice([rng.randint(2, 14), rng.randint(18, 45), rng.randint(18, 45),
                              rng.randint(46, 78)])
            dob = today - timedelta(days=age * 365 + rng.randint(10, 340))
            city = config.CITIES[i % len(config.CITIES)] if i > 7 else config.CITIES[i - 1]
            relation = rng.choice(RELATIONS[gender])
            contact_first = rng.choice(MALE_NAMES if relation in ("Father", "Brother", "Husband", "Son")
                                       else FEMALE_NAMES)
            registered = today - timedelta(days=rng.randint(12, 185))
            if i > 36:
                registered = today - timedelta(days=rng.randint(0, 6))
            patient_id = patient_model.add({
                "full_name": f"{first} {last}", "date_of_birth": dob.isoformat(), "gender": gender,
                "blood_group": rng.choice(["O+", "O+", "B+", "B+", "A+", "A+", "AB+", "O-", "A-", "B-"]),
                "mobile": f"900001{i:04d}", "address": f"House No. {rng.randint(3, 240)}, "
                f"{rng.choice(AREAS)}, {city}, Dist. Latur", "city": city,
                "emergency_contact_name": f"{contact_first} {last} ({relation})",
                "emergency_contact_phone": f"900002{i:04d}",
                "medical_history": rng.choice(HISTORIES) + " [Fictional demo record]",
            }, is_demo=1, registration_date=registered.isoformat())
            patients.append(patient_model.get_by_id(patient_id))

        # ---------------- Medicines ----------------
        for i, (name, category, maker, qty, price, reorder, exp_offset) in enumerate(MEDICINES, start=1):
            supplier = SUPPLIERS[i % len(SUPPLIERS)]
            expiry = today + timedelta(days=exp_offset)
            manufactured = expiry - timedelta(days=730)
            if manufactured > today:
                manufactured = today - timedelta(days=60)
            medicine_id = f"LC-MED-{i:04d}"
            batch = f"{maker[:2].upper()}{24 + i % 3}{rng.randint(100, 999)}"
            db.execute(
                "INSERT INTO medicines (medicine_id, name, category, manufacturer, batch_number, quantity, "
                "unit_price, manufacturing_date, expiry_date, supplier_name, supplier_contact, reorder_level, "
                "is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                (medicine_id, name, category, maker, batch, qty, price, manufactured.isoformat(),
                 expiry.isoformat(), supplier[0], supplier[1], reorder))
            if qty:
                db.execute("INSERT INTO stock_transactions (medicine_id, change_qty, reason, reference) "
                           "VALUES (?, ?, 'Opening Stock', 'Demo data')", (medicine_id, qty))
        billable_medicines = [r for r in db.fetch_all("SELECT * FROM medicines")
                              if r["expiry_date"] > today.isoformat()]

        # ---------------- Appointments ----------------
        appointment_model = Appointment()
        booked = set()

        def slots_for(doctor):
            start = datetime.strptime(doctor["available_from"], "%H:%M")
            end = datetime.strptime(doctor["available_to"], "%H:%M")
            result = []
            while start < end:
                result.append(start.strftime("%H:%M"))
                start += timedelta(minutes=config.SLOT_MINUTES)
            return result

        def book(day, status, after_time=None, before_time=None):
            weekday = WEEKDAY_NAMES[day.weekday()]
            candidates = [d for d in doctors if weekday in d["available_days"].split(",")
                          and (d["status"] == "Active" or (today - day).days > 60)]
            eligible_patients = [p for p in patients if p["registration_date"] <= day.isoformat()]
            if not candidates or not eligible_patients:
                return None
            for _ in range(15):
                doctor = rng.choice(candidates)
                times = [t for t in slots_for(doctor)
                         if (after_time is None or t > after_time) and (before_time is None or t < before_time)
                         and (doctor["doctor_id"], day, t) not in booked]
                if not times:
                    continue
                slot = rng.choice(times)
                patient = rng.choice(eligible_patients)
                if (patient["patient_id"], day, slot) in booked:
                    continue
                booked.add((doctor["doctor_id"], day, slot))
                booked.add((patient["patient_id"], day, slot))
                appointment_id = appointment_model.add({
                    "patient_id": patient["patient_id"], "doctor_id": doctor["doctor_id"],
                    "appointment_date": day.isoformat(), "appointment_time": slot,
                    "reason": rng.choice(REASONS[doctor["specialization"]]), "status": status,
                    "notes": "Fictional demonstration appointment",
                }, is_demo=1, allow_past=True)
                return appointment_id, doctor, patient, day
            return None

        completed = []
        for offset in range(150, 0, -1):
            day = today - timedelta(days=offset)
            for _ in range(rng.choice([0, 1, 1, 1, 2, 2])):
                status = "Cancelled" if rng.random() < 0.1 else "Completed"
                result = book(day, status)
                if result and status == "Completed":
                    completed.append(result)

        now_hhmm = datetime.now().strftime("%H:%M")
        for status in ("Completed", "Completed", "Confirmed"):
            result = book(today, status, before_time=now_hhmm)
            if result and status == "Completed":
                completed.append(result)
        for status in ("Pending", "Confirmed", "Pending", "Confirmed"):
            book(today, status, after_time=now_hhmm)
        for offset in range(1, 8):
            for _ in range(rng.choice([1, 2, 2, 3])):
                book(today + timedelta(days=offset), rng.choice(["Pending", "Pending", "Confirmed"]))

        # ---------------- Invoices ----------------
        bill_model = Bill()
        for appointment_id, doctor, patient, day in completed:
            if rng.random() > 0.85:
                continue
            items = [{"medicine_id": med["medicine_id"], "quantity": rng.randint(2, 15)}
                     for med in rng.sample(billable_medicines, rng.randint(0, 3))]
            service, service_fee = (rng.choice(SERVICES) if rng.random() < 0.3 else ("", 0))
            paid = rng.random() < (0.93 if (today - day).days > 7 else 0.55)
            invoice_no, _ = bill_model.create({
                "patient_id": patient["patient_id"], "doctor_id": doctor["doctor_id"],
                "appointment_id": appointment_id, "invoice_date": day.isoformat(),
                "consultation_charges": doctor["consultation_fee"], "service_charges": service_fee,
                "service_description": service, "discount": 0,
                "payment_status": "Paid" if paid else "Unpaid",
                "payment_method": rng.choice(PAY_METHODS) if paid else None,
                "notes": "Fictional demonstration invoice",
            }, items, is_demo=1, deduct_stock=False)
            if rng.random() < 0.15:  # occasional 10 % discount (rounded to Rs 10)
                bill = bill_model.get_by_id(invoice_no)
                discount = round(bill["subtotal"] * 0.10 / 10) * 10
                db.execute("UPDATE bills SET discount = ?, total_amount = subtotal - ? WHERE invoice_no = ?",
                           (discount, discount, invoice_no))

        db.execute("INSERT INTO activity_log (module, action, details) VALUES (?, ?, ?)",
                   ("System", "Demo data loaded",
                    f"{len(patients)} fictional patients, {len(doctors)} doctors, "
                    f"{len(MEDICINES)} medicines and sample appointments/invoices"))


def clear_demo_data(db):
    """Remove every fictional record (and anything linked to it) in one transaction."""
    with db.transaction():
        counts = {
            "patients": db.scalar("SELECT COUNT(*) FROM patients WHERE is_demo = 1"),
            "doctors": db.scalar("SELECT COUNT(*) FROM doctors WHERE is_demo = 1"),
            "medicines": db.scalar("SELECT COUNT(*) FROM medicines WHERE is_demo = 1"),
        }
        db.execute(
            "DELETE FROM bills WHERE is_demo = 1 "
            "OR patient_id IN (SELECT patient_id FROM patients WHERE is_demo = 1) "
            "OR doctor_id IN (SELECT doctor_id FROM doctors WHERE is_demo = 1)")
        db.execute(
            "DELETE FROM appointments WHERE is_demo = 1 "
            "OR patient_id IN (SELECT patient_id FROM patients WHERE is_demo = 1) "
            "OR doctor_id IN (SELECT doctor_id FROM doctors WHERE is_demo = 1)")
        db.execute("DELETE FROM patients WHERE is_demo = 1")
        db.execute("DELETE FROM doctors WHERE is_demo = 1")
        db.execute("DELETE FROM medicines WHERE is_demo = 1")
        db.execute("INSERT INTO activity_log (module, action, details) VALUES (?, ?, ?)",
                   ("System", "Demo data removed",
                    f"{counts['patients']} patients, {counts['doctors']} doctors, "
                    f"{counts['medicines']} medicines removed"))
    return counts


def has_demo_data(db):
    return bool(db.scalar(
        "SELECT (SELECT COUNT(*) FROM patients WHERE is_demo = 1) + "
        "(SELECT COUNT(*) FROM doctors WHERE is_demo = 1) + "
        "(SELECT COUNT(*) FROM medicines WHERE is_demo = 1)"))
