#!/usr/bin/env python3
"""
Operations Hub - synthetic data generator (Automation Course, Phase 1, Lab 0)

Builds ONE reusable, fully synthetic multi-table database for the whole course.

Outputs (relative to --out, default = current folder):
    data/clean/*.csv            11 clean tables
    data/messy/*.csv            deliberately dirty copies of 4 tables (for cleaning practice)
    data/messy/_answer_key.json what was broken and how many times (peek AFTER your own report!)
    operations_hub.db           SQLite database built from the clean tables
    data_dictionary.md          every table and column explained

Usage:
    python generate_hub_data.py
    python generate_hub_data.py --seed 7 --today 2026-12-19 --out 00-operations-hub

Only the Python standard library is needed. All people, companies, phone numbers
and emails are invented. Emails use the reserved example.com domain.
"""
import argparse
import csv
import json
import random
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# ----------------------------------------------------------------------------
# 1. SCHEMA: single source of truth (used for CSV headers, SQL DDL, dictionary)
# ----------------------------------------------------------------------------
DD = {
    "branches": [
        ("branch_id", "INTEGER", "Unique branch ID (primary key)"),
        ("name", "TEXT", "Branch name"),
        ("city", "TEXT", "City where the branch is located"),
        ("region", "TEXT", "Region of Kenya"),
    ],
    "employees": [
        ("employee_id", "INTEGER", "Unique employee ID (primary key)"),
        ("branch_id", "INTEGER", "Branch the employee works at (foreign key to branches)"),
        ("full_name", "TEXT", "Employee full name"),
        ("role", "TEXT", "Branch Manager, Technician, Service Advisor, Parts Clerk or Admin"),
        ("email", "TEXT", "Work email (example.com, synthetic)"),
        ("hire_date", "TEXT", "Date hired, ISO format YYYY-MM-DD"),
    ],
    "customers": [
        ("customer_id", "INTEGER", "Unique customer ID (primary key)"),
        ("name", "TEXT", "Person or company name"),
        ("customer_type", "TEXT", "Individual or Company"),
        ("phone", "TEXT", "Phone number in +2547XXXXXXXX format"),
        ("email", "TEXT", "Email address (example.com, synthetic)"),
        ("city", "TEXT", "Customer city"),
        ("created_at", "TEXT", "Date the customer was added, ISO YYYY-MM-DD"),
    ],
    "assets": [
        ("asset_id", "INTEGER", "Unique asset ID (primary key)"),
        ("customer_id", "INTEGER", "Owner (foreign key to customers)"),
        ("asset_type", "TEXT", "Pickup, SUV, Van, Light Truck, Bus, Forklift, Generator or Compressor"),
        ("make", "TEXT", "Manufacturer"),
        ("model", "TEXT", "Model"),
        ("year", "INTEGER", "Year of manufacture"),
        ("registration_no", "TEXT", "Number plate for vehicles, serial number for machines"),
        ("odometer_km", "INTEGER", "Odometer reading in km (empty for machines)"),
        ("status", "TEXT", "active, inactive or decommissioned"),
    ],
    "suppliers": [
        ("supplier_id", "INTEGER", "Unique supplier ID (primary key)"),
        ("name", "TEXT", "Supplier name"),
        ("email", "TEXT", "Supplier contact email (example.com, synthetic)"),
        ("lead_time_days", "INTEGER", "Typical days from order to delivery"),
    ],
    "parts": [
        ("part_id", "INTEGER", "Unique part ID (primary key)"),
        ("sku", "TEXT", "Stock keeping unit code, unique"),
        ("name", "TEXT", "Part description"),
        ("category", "TEXT", "Filters, Fluids, Brakes, Tyres, Electrical, Engine, Hydraulics or Belts"),
        ("unit_cost", "REAL", "Cost per unit in KES"),
        ("reorder_level", "INTEGER", "Reorder when stock falls to or below this quantity"),
        ("supplier_id", "INTEGER", "Main supplier (foreign key to suppliers)"),
    ],
    "service_jobs": [
        ("job_id", "INTEGER", "Unique job ID (primary key)"),
        ("asset_id", "INTEGER", "Asset being serviced (foreign key to assets)"),
        ("branch_id", "INTEGER", "Branch doing the work (foreign key to branches)"),
        ("technician_id", "INTEGER", "Assigned technician (foreign key to employees)"),
        ("job_type", "TEXT", "Routine Service, Oil Change, Brake Repair, Tyre Replacement, Electrical Diagnostics, Engine Repair, Hydraulic Repair or Inspection"),
        ("scheduled_date", "TEXT", "Planned date, ISO YYYY-MM-DD"),
        ("completed_date", "TEXT", "Actual completion date (empty until completed)"),
        ("status", "TEXT", "scheduled, in_progress, completed, overdue or cancelled"),
        ("labour_hours", "REAL", "Hours of labour (filled for completed jobs)"),
        ("notes", "TEXT", "Free-text technician notes (often empty)"),
    ],
    "job_parts": [
        ("job_id", "INTEGER", "Job (foreign key to service_jobs)"),
        ("part_id", "INTEGER", "Part used (foreign key to parts)"),
        ("quantity", "INTEGER", "Units used"),
    ],
    "stock_levels": [
        ("branch_id", "INTEGER", "Branch (foreign key to branches)"),
        ("part_id", "INTEGER", "Part (foreign key to parts)"),
        ("qty_on_hand", "INTEGER", "Current quantity in stock"),
        ("updated_at", "TEXT", "Last stock update, UTC timestamp like 2026-12-01T08:30:00Z"),
    ],
    "invoices": [
        ("invoice_id", "INTEGER", "Unique invoice ID (primary key)"),
        ("job_id", "INTEGER", "Job billed (foreign key to service_jobs, at most one invoice per job)"),
        ("customer_id", "INTEGER", "Customer billed (foreign key to customers)"),
        ("issue_date", "TEXT", "Issue date, ISO YYYY-MM-DD"),
        ("due_date", "TEXT", "Payment due date (30 days after issue)"),
        ("amount", "REAL", "Total in KES including 16% VAT"),
        ("status", "TEXT", "paid, unpaid or overdue"),
    ],
    "support_tickets": [
        ("ticket_id", "INTEGER", "Unique ticket ID (primary key)"),
        ("customer_id", "INTEGER", "Customer who sent it (foreign key to customers)"),
        ("channel", "TEXT", "email, phone, web_form or whatsapp"),
        ("subject", "TEXT", "Short subject line"),
        ("message", "TEXT", "Full message text (some are urgent)"),
        ("created_at", "TEXT", "UTC timestamp like 2026-12-01T08:30:00Z"),
        ("status", "TEXT", "open, in_progress or closed"),
    ],
}

CONSTRAINTS = {
    "branches": ["PRIMARY KEY (branch_id)"],
    "employees": ["PRIMARY KEY (employee_id)", "FOREIGN KEY (branch_id) REFERENCES branches(branch_id)"],
    "customers": ["PRIMARY KEY (customer_id)"],
    "assets": ["PRIMARY KEY (asset_id)", "FOREIGN KEY (customer_id) REFERENCES customers(customer_id)"],
    "suppliers": ["PRIMARY KEY (supplier_id)"],
    "parts": ["PRIMARY KEY (part_id)", "UNIQUE (sku)", "FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)"],
    "service_jobs": [
        "PRIMARY KEY (job_id)",
        "FOREIGN KEY (asset_id) REFERENCES assets(asset_id)",
        "FOREIGN KEY (branch_id) REFERENCES branches(branch_id)",
        "FOREIGN KEY (technician_id) REFERENCES employees(employee_id)",
    ],
    "job_parts": [
        "PRIMARY KEY (job_id, part_id)",
        "FOREIGN KEY (job_id) REFERENCES service_jobs(job_id)",
        "FOREIGN KEY (part_id) REFERENCES parts(part_id)",
    ],
    "stock_levels": [
        "PRIMARY KEY (branch_id, part_id)",
        "FOREIGN KEY (branch_id) REFERENCES branches(branch_id)",
        "FOREIGN KEY (part_id) REFERENCES parts(part_id)",
    ],
    "invoices": [
        "PRIMARY KEY (invoice_id)",
        "UNIQUE (job_id)",
        "FOREIGN KEY (job_id) REFERENCES service_jobs(job_id)",
        "FOREIGN KEY (customer_id) REFERENCES customers(customer_id)",
    ],
    "support_tickets": ["PRIMARY KEY (ticket_id)", "FOREIGN KEY (customer_id) REFERENCES customers(customer_id)"],
}

TABLE_ORDER = ["branches", "employees", "customers", "assets", "suppliers", "parts",
               "service_jobs", "job_parts", "stock_levels", "invoices", "support_tickets"]

# ----------------------------------------------------------------------------
# 2. REFERENCE LISTS
# ----------------------------------------------------------------------------
FIRST = ["Wanjiru", "Otieno", "Achieng", "Kamau", "Mwangi", "Njeri", "Odhiambo", "Chebet", "Kiprop",
         "Wafula", "Nekesa", "Barasa", "Mutiso", "Mwende", "Kariuki", "Akinyi", "Omondi", "Naliaka",
         "Kimani", "Wekesa", "Atieno", "Cheruiyot", "Muthoni", "Juma", "Hassan", "Amina", "Fatuma",
         "Salim", "Ochieng", "Wairimu", "Kibet", "Auma", "Maina", "Zawadi", "Baraka", "Neema"]
LAST = ["Kamau", "Otieno", "Wafula", "Mwangi", "Njoroge", "Odhiambo", "Kiplagat", "Chepkoech", "Mutua",
        "Ndungu", "Wanyama", "Ouma", "Kiprotich", "Nyambura", "Abdi", "Ali", "Koech", "Mbugua",
        "Onyango", "Simiyu", "Kilonzo", "Gitau", "Ruto", "Waweru", "Owino", "Masinde", "Wambua"]
COMPANY_STEMS = ["Savannah", "Rift Valley", "Lakeside", "Equator", "Kilimanjaro", "Baobab", "Acacia",
                 "Mara", "Highland", "Coastal", "Sunrise", "Jambo", "Harambee", "Tembo", "Simba",
                 "Pwani", "Nile Basin", "Longonot", "Karura", "Naivasha"]
COMPANY_TYPES = ["Logistics Ltd", "Transporters Ltd", "Construction Co", "Farms Ltd", "Distributors Ltd",
                 "Tours & Safaris", "Hardware Ltd", "Agro Supplies", "Water Works Ltd", "Services Ltd"]

BRANCHES = [("Nairobi Branch", "Nairobi", "Central"), ("Eldoret Branch", "Eldoret", "Rift Valley"),
            ("Mombasa Branch", "Mombasa", "Coast"), ("Kisumu Branch", "Kisumu", "Nyanza")]
BRANCH_WEIGHTS = [0.4, 0.2, 0.2, 0.2]
EXTRA_CITIES = ["Nakuru", "Thika", "Kitengela", "Machakos", "Kakamega", "Naivasha"]

ASSET_CATALOG = {
    "Pickup": [("Toyota", "Hilux"), ("Isuzu", "D-Max"), ("Ford", "Ranger"), ("Mitsubishi", "L200")],
    "SUV": [("Toyota", "Land Cruiser Prado"), ("Mitsubishi", "Pajero"), ("Nissan", "X-Trail"), ("Subaru", "Forester")],
    "Van": [("Toyota", "HiAce"), ("Nissan", "NV350"), ("Toyota", "Probox")],
    "Light Truck": [("Isuzu", "NPR"), ("Mitsubishi", "Canter"), ("Hino", "300")],
    "Bus": [("Toyota", "Coaster"), ("Isuzu", "NQR")],
    "Forklift": [("Toyota", "8FD25"), ("Komatsu", "FD25")],
    "Generator": [("Perkins", "100kVA"), ("Cummins", "C150")],
    "Compressor": [("Atlas Copco", "GA30")],
}
ASSET_WEIGHTS = {"Pickup": 22, "SUV": 18, "Van": 16, "Light Truck": 16, "Bus": 6,
                 "Forklift": 9, "Generator": 8, "Compressor": 5}
VEHICLES = {"Pickup", "SUV", "Van", "Light Truck", "Bus"}

PART_CATALOG = {
    "Filters": ("FIL", (450, 4500), ["Oil Filter", "Air Filter", "Fuel Filter", "Cabin Filter", "Hydraulic Filter"]),
    "Fluids": ("FLU", (900, 14000), ["Engine Oil 10W-40 5L", "Engine Oil 15W-40 20L", "Brake Fluid DOT4 1L",
                                     "Coolant 5L", "Gear Oil 80W-90 5L", "Hydraulic Oil 20L"]),
    "Brakes": ("BRK", (1800, 22000), ["Brake Pad Set", "Brake Disc", "Brake Shoe Set", "Brake Caliper", "Brake Hose"]),
    "Tyres": ("TYR", (900, 48000), ["Tyre 205/65R15", "Tyre 235/75R15", "Tyre 265/70R16", "Tyre 315/80R22.5",
                                    "Inner Tube", "Valve Kit"]),
    "Electrical": ("ELE", (350, 32000), ["Battery 12V 70Ah", "Alternator", "Starter Motor", "Spark Plug Set",
                                         "Headlamp Bulb", "Wiring Harness", "Fuse Kit"]),
    "Engine": ("ENG", (1500, 85000), ["Timing Belt Kit", "Water Pump", "Thermostat", "Gasket Set",
                                      "Fuel Injector", "Turbo Seal Kit"]),
    "Hydraulics": ("HYD", (1200, 40000), ["Hydraulic Hose", "Hydraulic Pump Seal Kit", "Cylinder Seal Kit",
                                          "Hydraulic Fitting Set"]),
    "Belts": ("BLT", (600, 9000), ["Serpentine Belt", "V-Belt", "Fan Belt", "Drive Belt"]),
}
GRADES = ["Standard", "Heavy-duty", "Premium", "OEM"]

SUPPLIER_NAMES = ["Autoparts Kenya Ltd", "Prime Spares Ltd", "Rift Lubricants", "Tyre Hub East Africa",
                  "Voltage Electricals", "Hydro Flow Supplies", "Mombasa Motor Spares", "Kisumu Auto Supplies",
                  "Eldoret Parts Depot", "Allied Filters Ltd", "Brake & Clutch Specialists", "Genuine Parts EA"]

# job_type -> (part categories, labour hours range, weight, applies to vehicles?, applies to machines?)
JOB_TYPES = {
    "Routine Service":        (["Filters", "Fluids"], (1.5, 3.5), 28, True, True),
    "Oil Change":             (["Filters", "Fluids"], (0.5, 1.5), 18, True, True),
    "Brake Repair":           (["Brakes", "Fluids"], (1.5, 4.0), 10, True, False),
    "Tyre Replacement":       (["Tyres"], (0.5, 2.0), 10, True, False),
    "Electrical Diagnostics": (["Electrical"], (1.0, 5.0), 9, True, True),
    "Engine Repair":          (["Engine", "Fluids", "Belts"], (4.0, 16.0), 7, True, True),
    "Hydraulic Repair":       (["Hydraulics", "Fluids", "Filters"], (2.0, 8.0), 6, False, True),
    "Inspection":             ([], (0.5, 1.5), 12, True, True),
}
NOTES = ["Customer reports unusual noise", "Replaced as per schedule", "Advised customer on next service",
         "Warning light cleared after repair", "Parts delayed, job extended", "Recommend tyre rotation",
         "Minor oil leak noted", "Battery nearing end of life"]

TICKET_NORMAL = [
    ("Request to book service", "Hello, I would like to book a routine service for next week. Please confirm availability."),
    ("Invoice query", "Please resend the invoice for our last job. We could not find it in our email."),
    ("Quote request", "Kindly share a quote for brake pad replacement for our pickup."),
    ("Repeat fault", "The same warning light came back two days after the service. Please advise."),
    ("Parts availability", "Do you have a 12V 70Ah battery in stock at your Nairobi branch?"),
    ("Reschedule appointment", "We need to move our appointment to a later date. Is Thursday possible?"),
    ("Payment confirmation", "We paid via M-Pesa yesterday, please confirm receipt."),
]
TICKET_URGENT = [
    ("URGENT: vehicle broken down", "Our vehicle stopped on the highway and will not restart. Please send help today."),
    ("URGENT: brakes failing", "The brakes feel very soft and the vehicle is unsafe to drive. We need a technician immediately."),
    ("URGENT: machine down", "Our generator tripped and we have no power on site. Production has stopped, please respond ASAP."),
]
PLACES = ["Nairobi", "Eldoret", "Mombasa", "Kisumu", "Nakuru", "Thika"]

VAT = 1.16
LABOUR_RATE = 1500      # KES per hour
PARTS_MARKUP = 1.25


def iso(d):
    return d.isoformat() if d else None


def utc_stamp(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def slug(text):
    return "".join(c.lower() for c in text if c.isalnum())


# ----------------------------------------------------------------------------
# 3. GENERATORS (clean data)
# ----------------------------------------------------------------------------
def gen_branches():
    return [dict(branch_id=i + 1, name=n, city=c, region=r) for i, (n, c, r) in enumerate(BRANCHES)]


def gen_employees(rng):
    rows, eid = [], 1
    roles = ["Branch Manager"] + ["Technician"] * 6 + ["Parts Clerk", "Service Advisor", "Admin"]
    for b in range(1, len(BRANCHES) + 1):
        for role in roles:
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            hire = date(2012, 1, 1) + timedelta(days=rng.randint(0, 365 * 13))
            rows.append(dict(employee_id=eid, branch_id=b, full_name=name, role=role,
                             email=f"{slug(name)}{eid}@example.com", hire_date=iso(hire)))
            eid += 1
    return rows


def gen_customers(rng, n, today):
    cities = [c for _, c, _ in BRANCHES] + EXTRA_CITIES
    rows = []
    for cid in range(1, n + 1):
        if rng.random() < 0.35:
            name = f"{rng.choice(COMPANY_STEMS)} {rng.choice(COMPANY_TYPES)}"
            ctype = "Company"
            email = f"info{cid}@{slug(name)[:14]}.example.com"
        else:
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            ctype = "Individual"
            email = f"{slug(name)}{cid}@example.com"
        created = date(2020, 1, 1) + timedelta(days=rng.randint(0, (today - date(2020, 1, 1)).days - 30))
        rows.append(dict(customer_id=cid, name=name, customer_type=ctype,
                         phone=f"+2547{rng.randint(10000000, 99999999)}", email=email,
                         city=rng.choice(cities), created_at=iso(created)))
    return rows


def gen_assets(rng, customers, n, today):
    types = list(ASSET_WEIGHTS)
    weights = [ASSET_WEIGHTS[t] for t in types]
    cust_weights = [3 if c["customer_type"] == "Company" else 1 for c in customers]
    rows = []
    for aid in range(1, n + 1):
        cust = rng.choices(customers, weights=cust_weights)[0]
        atype = rng.choices(types, weights=weights)[0]
        make, model = rng.choice(ASSET_CATALOG[atype])
        year = rng.randint(2008, today.year)
        if atype in VEHICLES:
            reg = f"K{rng.choice('ABCD')}{rng.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')} {rng.randint(100, 999)}{rng.choice('ABCDEFGHJKLMNPQRSTUVWXYZ')}"
            odo = max(500, int((today.year - year + 0.5) * rng.randint(9000, 32000)))
        else:
            reg = f"SN-{rng.randint(100000, 999999)}"
            odo = None
        status = rng.choices(["active", "inactive", "decommissioned"], weights=[88, 8, 4])[0]
        rows.append(dict(asset_id=aid, customer_id=cust["customer_id"], asset_type=atype, make=make,
                         model=model, year=year, registration_no=reg, odometer_km=odo, status=status))
    return rows


def gen_suppliers(rng):
    rows = []
    for i, name in enumerate(SUPPLIER_NAMES, start=1):
        rows.append(dict(supplier_id=i, name=name, email=f"orders@{slug(name)[:16]}.example.com",
                         lead_time_days=rng.choice([1, 2, 3, 5, 7, 10, 14])))
    return rows


def gen_parts(rng, n=150):
    pool = []
    for cat, (prefix, (lo, hi), names) in PART_CATALOG.items():
        for base in names:
            for grade in GRADES:
                pool.append((cat, prefix, f"{base} - {grade}", lo, hi, grade))
    rng.shuffle(pool)
    chosen = sorted(pool[:n], key=lambda p: (p[0], p[2]))
    mult = {"Standard": 1.0, "Heavy-duty": 1.3, "Premium": 1.6, "OEM": 1.9}
    rows, counters = [], {}
    for pid, (cat, prefix, name, lo, hi, grade) in enumerate(chosen, start=1):
        counters[prefix] = counters.get(prefix, 0) + 1
        base_cost = rng.uniform(lo, (lo + hi) / 2.0) * mult[grade]
        rows.append(dict(part_id=pid, sku=f"{prefix}-{counters[prefix]:04d}", name=name, category=cat,
                         unit_cost=round(min(base_cost, hi * 1.4), 2), reorder_level=rng.randint(5, 20),
                         supplier_id=rng.randint(1, len(SUPPLIER_NAMES))))
    return rows


def gen_jobs_and_parts(rng, employees, assets, parts, n, today):
    techs = {}
    for e in employees:
        if e["role"] == "Technician":
            techs.setdefault(e["branch_id"], []).append(e["employee_id"])
    parts_by_cat = {}
    for p in parts:
        parts_by_cat.setdefault(p["category"], []).append(p)
    asset_by_id = {a["asset_id"]: a for a in assets}
    job_rows, jp_rows = [], []
    for jid in range(1, n + 1):
        asset = rng.choice(assets)
        is_vehicle = asset["asset_type"] in VEHICLES
        allowed = [t for t, v in JOB_TYPES.items() if (v[3] if is_vehicle else v[4])]
        jtype = rng.choices(allowed, weights=[JOB_TYPES[t][2] for t in allowed])[0]
        cats, (hlo, hhi), _, _, _ = JOB_TYPES[jtype]
        branch = rng.choices(range(1, len(BRANCHES) + 1), weights=BRANCH_WEIGHTS)[0]
        tech = rng.choice(techs[branch])
        sched = today - timedelta(days=730) + timedelta(days=rng.randint(0, 760))
        recent = today - timedelta(days=45) <= sched <= today
        completed, hours = None, None
        if sched > today:
            status = "cancelled" if rng.random() < 0.03 else "scheduled"
        elif recent:
            status = rng.choices(["completed", "overdue", "in_progress", "cancelled"], weights=[65, 20, 10, 5])[0]
        else:
            status = rng.choices(["completed", "cancelled", "overdue"], weights=[94, 4, 2])[0]
        if status == "completed":
            completed = min(sched + timedelta(days=rng.choices([0, 1, 2, 3, 4], weights=[60, 20, 10, 6, 4])[0]), today)
            hours = round(rng.uniform(hlo, hhi), 1)
        note = rng.choice(NOTES) if rng.random() < 0.3 else None
        job_rows.append(dict(job_id=jid, asset_id=asset["asset_id"], branch_id=branch, technician_id=tech,
                             job_type=jtype, scheduled_date=iso(sched), completed_date=iso(completed),
                             status=status, labour_hours=hours, notes=note))
        # parts used (only for jobs that actually progressed)
        if cats and status in ("completed", "in_progress"):
            candidates = [p for c in cats for p in parts_by_cat.get(c, [])]
            k = min(len(candidates), rng.randint(1, 4))
            for p in rng.sample(candidates, k):
                jp_rows.append(dict(job_id=jid, part_id=p["part_id"], quantity=rng.choice([1, 1, 1, 2, 2, 4])))
    return job_rows, jp_rows


def gen_stock(rng, parts, today):
    rows = []
    for b in range(1, len(BRANCHES) + 1):
        for p in parts:
            if rng.random() < 0.18:
                qty = rng.randint(0, p["reorder_level"])           # at or below reorder level
            else:
                qty = rng.randint(p["reorder_level"] + 1, p["reorder_level"] + 50)
            stamp = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc) - timedelta(
                days=rng.randint(0, 14), hours=rng.randint(0, 9), minutes=rng.randint(0, 59))
            rows.append(dict(branch_id=b, part_id=p["part_id"], qty_on_hand=qty, updated_at=utc_stamp(stamp)))
    return rows


def gen_invoices(rng, jobs, job_parts, parts, assets, today):
    cost = {p["part_id"]: p["unit_cost"] for p in parts}
    parts_total = {}
    for jp in job_parts:
        parts_total[jp["job_id"]] = parts_total.get(jp["job_id"], 0) + cost[jp["part_id"]] * jp["quantity"]
    asset_owner = {a["asset_id"]: a["customer_id"] for a in assets}
    rows, iid = [], 1
    for j in jobs:
        if j["status"] != "completed" or rng.random() > 0.92:
            continue
        issue = date.fromisoformat(j["completed_date"]) + timedelta(days=rng.randint(0, 2))
        issue = min(issue, today)
        due = issue + timedelta(days=30)
        amount = round((j["labour_hours"] * LABOUR_RATE + parts_total.get(j["job_id"], 0) * PARTS_MARKUP) * VAT, 2)
        paid = rng.random() < (0.85 if due < today else 0.4)
        status = "paid" if paid else ("overdue" if due < today else "unpaid")
        rows.append(dict(invoice_id=iid, job_id=j["job_id"], customer_id=asset_owner[j["asset_id"]],
                         issue_date=iso(issue), due_date=iso(due), amount=amount, status=status))
        iid += 1
    return rows


def gen_tickets(rng, customers, n, today):
    rows = []
    now = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=12)
    for tid in range(1, n + 1):
        urgent = rng.random() < 0.10
        subject, message = rng.choice(TICKET_URGENT if urgent else TICKET_NORMAL)
        if urgent:
            message += f" Location: near {rng.choice(PLACES)}."
        age_days = rng.randint(0, 365)
        created = now - timedelta(days=age_days, hours=rng.randint(0, 11), minutes=rng.randint(0, 59))
        if age_days > 30:
            status = rng.choices(["closed", "in_progress"], weights=[97, 3])[0]
        else:
            status = rng.choices(["closed", "in_progress", "open"], weights=[45, 25, 30])[0]
        rows.append(dict(ticket_id=tid, customer_id=rng.choice(customers)["customer_id"],
                         channel=rng.choice(["email", "phone", "web_form", "whatsapp"]),
                         subject=subject, message=message, created_at=utc_stamp(created), status=status))
    return rows


# ----------------------------------------------------------------------------
# 4. MESSY VERSIONS (deliberately broken copies, with an answer key)
# ----------------------------------------------------------------------------
def messy_date(rng, iso_text):
    if not iso_text:
        return iso_text
    d = date.fromisoformat(iso_text)
    fmt = rng.choice(["%d/%m/%Y", "%m/%d/%Y", "%b %d, %Y", "%Y/%m/%d", "%d-%m-%y"])
    return d.strftime(fmt)


def drop_char(rng, text):
    if len(text) < 4:
        return text
    i = rng.randint(1, len(text) - 2)
    return text[:i] + text[i + 1:]


def make_messy(rng, customers, jobs, job_parts, invoices):
    key = {}

    # ---- customers
    cust = [dict(r) for r in customers]
    c = {"missing_email": 0, "trailing_spaces": 0, "city_case": 0, "phone_formats": 0, "near_duplicates_added": 0}
    for r in cust:
        if rng.random() < 0.08:
            r["email"] = ""; c["missing_email"] += 1
        if rng.random() < 0.10:
            r["name"] = r["name"] + rng.choice(["  ", " ", "   "]); c["trailing_spaces"] += 1
        if rng.random() < 0.15:
            r["city"] = rng.choice([r["city"].lower(), r["city"].upper()]); c["city_case"] += 1
        if rng.random() < 0.25:
            digits = r["phone"][4:]
            r["phone"] = rng.choice([f"0{digits}", f"+254 {digits[:2]} {digits[2:5]} {digits[5:]}", f"254{digits}"])
            c["phone_formats"] += 1
    next_id = max(r["customer_id"] for r in cust) + 1
    for src in rng.sample(customers, 15):
        dup = dict(src)
        dup["customer_id"] = next_id; next_id += 1
        dup["name"] = drop_char(rng, src["name"])
        cust.append(dup); c["near_duplicates_added"] += 1
    key["customers"] = c

    # ---- service_jobs
    jb = [dict(r) for r in jobs]
    j = {"mixed_date_formats_rows": 0, "status_variants": 0, "completed_before_scheduled": 0, "negative_labour_hours": 0}
    # impossible dates first, while dates are still ISO
    for r in rng.sample([x for x in jb if x["completed_date"]], 12):
        sd = date.fromisoformat(r["scheduled_date"])
        r["completed_date"] = iso(sd - timedelta(days=rng.randint(1, 10)))
        j["completed_before_scheduled"] += 1
    for r in rng.sample([x for x in jb if x["labour_hours"] is not None], 10):
        r["labour_hours"] = -abs(float(r["labour_hours"]))
        j["negative_labour_hours"] += 1
    for r in jb:
        if rng.random() < 0.35:
            r["scheduled_date"] = messy_date(rng, r["scheduled_date"])
            r["completed_date"] = messy_date(rng, r["completed_date"])
            j["mixed_date_formats_rows"] += 1
        if rng.random() < 0.10:
            alt = {"completed": "done", "scheduled": "booked"}.get(r["status"], r["status"].upper())
            r["status"] = rng.choice([r["status"].upper(), r["status"].title(), r["status"] + " ", alt])
            j["status_variants"] += 1
    key["service_jobs"] = j

    # ---- job_parts
    jp = [dict(r) for r in job_parts]
    p = {"negative_quantity": 0, "zero_quantity": 0, "orphan_job_ids": 0}
    for r in rng.sample(jp, 20):
        r["quantity"] = -abs(int(r["quantity"])); p["negative_quantity"] += 1
    for r in rng.sample([x for x in jp if int(x["quantity"]) > 0], 10):
        r["quantity"] = 0; p["zero_quantity"] += 1
    for i in range(8):
        jp.append(dict(job_id=99000 + i, part_id=rng.randint(1, 150), quantity=1)); p["orphan_job_ids"] += 1
    key["job_parts"] = p

    # ---- invoices
    inv = [dict(r) for r in invoices]
    v = {"amount_as_text": 0, "due_before_issue": 0, "status_case_variants": 0, "exact_duplicate_rows_added": 0}
    for r in inv:
        if rng.random() < 0.06:
            r["amount"] = f"KES {float(r['amount']):,.2f}"; v["amount_as_text"] += 1
        if rng.random() < 0.08:
            r["status"] = rng.choice([r["status"].upper(), r["status"].title(), r["status"] + " "]); v["status_case_variants"] += 1
    for r in rng.sample(inv, 10):
        r["due_date"] = iso(date.fromisoformat(r["issue_date"]) - timedelta(days=rng.randint(1, 20)))
        v["due_before_issue"] += 1
    for r in rng.sample(inv, 12):
        inv.append(dict(r)); v["exact_duplicate_rows_added"] += 1
    key["invoices"] = v

    return {"customers": cust, "service_jobs": jb, "job_parts": jp, "invoices": inv}, key


# ----------------------------------------------------------------------------
# 5. OUTPUT HELPERS
# ----------------------------------------------------------------------------
def write_csv(path, rows, table):
    cols = [c for c, _, _ in DD[table]]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r[c] is None else r[c]) for c in cols})


def build_sqlite(db_path, tables):
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    for t in TABLE_ORDER:
        cols = ", ".join(f"{c} {typ}" for c, typ, _ in DD[t])
        con.execute(f"CREATE TABLE {t} ({cols}, {', '.join(CONSTRAINTS[t])})")
    for t in TABLE_ORDER:
        cols = [c for c, _, _ in DD[t]]
        ph = ", ".join("?" for _ in cols)
        con.executemany(f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({ph})",
                        [tuple(r[c] for c in cols) for r in tables[t]])
    con.commit()
    return con


def write_dictionary(path, counts):
    lines = ["# Operations Hub - Data Dictionary", "",
             "Synthetic multi-table database used throughout the Automation course. All data is invented.", "",
             "## Conventions", "",
             "- **Dates:** ISO 8601 text, `YYYY-MM-DD`.",
             "- **Timestamps:** UTC, `YYYY-MM-DDTHH:MM:SSZ` (Nairobi is UTC+3).",
             "- **Money:** Kenya shillings (KES). Invoice `amount` includes 16% VAT.",
             "- **Empty values:** empty cell in CSV, `NULL` in SQLite.",
             "- **IDs:** integers, unique inside their table.", "",
             "## Relationships", "",
             "- customers 1 - N assets; assets 1 - N service_jobs",
             "- branches 1 - N employees; branches 1 - N service_jobs; employees (technicians) 1 - N service_jobs",
             "- service_jobs N - N parts through job_parts",
             "- service_jobs 1 - 0..1 invoices; customers 1 - N invoices",
             "- branches N - N parts through stock_levels",
             "- suppliers 1 - N parts; customers 1 - N support_tickets", ""]
    for t in TABLE_ORDER:
        lines += [f"## {t}  ({counts[t]:,} rows)", "", "| Column | Type | Meaning |", "|---|---|---|"]
        lines += [f"| `{c}` | {typ} | {desc} |" for c, typ, desc in DD[t]]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


# ----------------------------------------------------------------------------
# 6. MAIN
# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Generate the Operations Hub synthetic database")
    ap.add_argument("--seed", type=int, default=42, help="random seed (same seed = same data)")
    ap.add_argument("--today", type=str, default=None, help="pretend 'today' date, YYYY-MM-DD (default: real today)")
    ap.add_argument("--out", type=str, default=".", help="output folder")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    today = date.fromisoformat(args.today) if args.today else date.today()
    out = Path(args.out)
    clean_dir, messy_dir = out / "data" / "clean", out / "data" / "messy"
    clean_dir.mkdir(parents=True, exist_ok=True)
    messy_dir.mkdir(parents=True, exist_ok=True)

    t = {}
    t["branches"] = gen_branches()
    t["employees"] = gen_employees(rng)
    t["customers"] = gen_customers(rng, 300, today)
    t["assets"] = gen_assets(rng, t["customers"], 500, today)
    t["suppliers"] = gen_suppliers(rng)
    t["parts"] = gen_parts(rng, 150)
    t["service_jobs"], t["job_parts"] = gen_jobs_and_parts(rng, t["employees"], t["assets"], t["parts"], 2000, today)
    t["stock_levels"] = gen_stock(rng, t["parts"], today)
    t["invoices"] = gen_invoices(rng, t["service_jobs"], t["job_parts"], t["parts"], t["assets"], today)
    t["support_tickets"] = gen_tickets(rng, t["customers"], 400, today)

    for name in TABLE_ORDER:
        write_csv(clean_dir / f"{name}.csv", t[name], name)

    messy, key = make_messy(rng, t["customers"], t["service_jobs"], t["job_parts"], t["invoices"])
    for name, rows in messy.items():
        write_csv(messy_dir / f"{name}.csv", rows, name)
    (messy_dir / "_answer_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")

    con = build_sqlite(out / "operations_hub.db", t)
    counts = {name: len(t[name]) for name in TABLE_ORDER}
    write_dictionary(out / "data_dictionary.md", counts)

    # ---- sanity report
    print(f"Operations Hub built for 'today' = {today}  (seed {args.seed})\n")
    for name in TABLE_ORDER:
        print(f"  {name:<16}{counts[name]:>7,} rows")
    checks = {
        "Overdue jobs": "SELECT COUNT(*) FROM service_jobs WHERE status='overdue'",
        "Jobs scheduled in the future": "SELECT COUNT(*) FROM service_jobs WHERE status='scheduled'",
        "Parts at/below reorder level (branch-part pairs)":
            "SELECT COUNT(*) FROM stock_levels s JOIN parts p USING(part_id) WHERE s.qty_on_hand <= p.reorder_level",
        "Overdue unpaid invoices": "SELECT COUNT(*) FROM invoices WHERE status='overdue'",
        "Tickets that look urgent": "SELECT COUNT(*) FROM support_tickets WHERE subject LIKE 'URGENT%'",
    }
    print("\nSanity checks:")
    for label, sql in checks.items():
        print(f"  {label}: {con.execute(sql).fetchone()[0]}")
    fk_problems = con.execute("PRAGMA foreign_key_check").fetchall()
    print(f"  Foreign key problems in clean DB: {len(fk_problems)}")
    con.close()
    print(f"\nFiles written under: {out.resolve()}")


if __name__ == "__main__":
    main()


import re
src = open("generate_hub_data.py").read()
start = src.index("    # ---- service_jobs\n    jb = [dict(r) for r in jobs]")
end = src.index("    # ---- job_parts\n    jp = [dict(r) for r in job_parts]")
new = '''    # ---- service_jobs
    jb = [dict(r) for r in jobs]
    j = {"mixed_date_formats_rows": 0, "status_variants": 0, "completed_before_scheduled": 0, "negative_labour_hours": 0}
    # impossible dates first, while dates are still ISO
    for r in rng.sample([x for x in jb if x["completed_date"]], 12):
        sd = date.fromisoformat(r["scheduled_date"])
        r["completed_date"] = iso(sd - timedelta(days=rng.randint(1, 10)))
        j["completed_before_scheduled"] += 1
    for r in rng.sample([x for x in jb if x["labour_hours"] is not None], 10):
        r["labour_hours"] = -abs(float(r["labour_hours"]))
        j["negative_labour_hours"] += 1
    for r in jb:
        if rng.random() < 0.35:
            r["scheduled_date"] = messy_date(rng, r["scheduled_date"])
            r["completed_date"] = messy_date(rng, r["completed_date"])
            j["mixed_date_formats_rows"] += 1
        if rng.random() < 0.10:
            alt = {"completed": "done", "scheduled": "booked"}.get(r["status"], r["status"].upper())
            r["status"] = rng.choice([r["status"].upper(), r["status"].title(), r["status"] + " ", alt])
            j["status_variants"] += 1
    key["service_jobs"] = j

'''
open("generate_hub_data.py", "w").write(src[:start] + new + src[end:])
