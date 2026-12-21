# Operations Hub - Data Dictionary

Synthetic multi-table database used throughout the Automation course. All data is invented.

## Conventions

- **Dates:** ISO 8601 text, `YYYY-MM-DD`.
- **Timestamps:** UTC, `YYYY-MM-DDTHH:MM:SSZ` (Nairobi is UTC+3).
- **Money:** Kenya shillings (KES). Invoice `amount` includes 16% VAT.
- **Empty values:** empty cell in CSV, `NULL` in SQLite.
- **IDs:** integers, unique inside their table.

## Relationships

- customers 1 - N assets; assets 1 - N service_jobs
- branches 1 - N employees; branches 1 - N service_jobs; employees (technicians) 1 - N service_jobs
- service_jobs N - N parts through job_parts
- service_jobs 1 - 0..1 invoices; customers 1 - N invoices
- branches N - N parts through stock_levels
- suppliers 1 - N parts; customers 1 - N support_tickets

## branches  (4 rows)

| Column | Type | Meaning |
|---|---|---|
| `branch_id` | INTEGER | Unique branch ID (primary key) |
| `name` | TEXT | Branch name |
| `city` | TEXT | City where the branch is located |
| `region` | TEXT | Region of Kenya |

## employees  (40 rows)

| Column | Type | Meaning |
|---|---|---|
| `employee_id` | INTEGER | Unique employee ID (primary key) |
| `branch_id` | INTEGER | Branch the employee works at (foreign key to branches) |
| `full_name` | TEXT | Employee full name |
| `role` | TEXT | Branch Manager, Technician, Service Advisor, Parts Clerk or Admin |
| `email` | TEXT | Work email (example.com, synthetic) |
| `hire_date` | TEXT | Date hired, ISO format YYYY-MM-DD |

## customers  (300 rows)

| Column | Type | Meaning |
|---|---|---|
| `customer_id` | INTEGER | Unique customer ID (primary key) |
| `name` | TEXT | Person or company name |
| `customer_type` | TEXT | Individual or Company |
| `phone` | TEXT | Phone number in +2547XXXXXXXX format |
| `email` | TEXT | Email address (example.com, synthetic) |
| `city` | TEXT | Customer city |
| `created_at` | TEXT | Date the customer was added, ISO YYYY-MM-DD |

## assets  (500 rows)

| Column | Type | Meaning |
|---|---|---|
| `asset_id` | INTEGER | Unique asset ID (primary key) |
| `customer_id` | INTEGER | Owner (foreign key to customers) |
| `asset_type` | TEXT | Pickup, SUV, Van, Light Truck, Bus, Forklift, Generator or Compressor |
| `make` | TEXT | Manufacturer |
| `model` | TEXT | Model |
| `year` | INTEGER | Year of manufacture |
| `registration_no` | TEXT | Number plate for vehicles, serial number for machines |
| `odometer_km` | INTEGER | Odometer reading in km (empty for machines) |
| `status` | TEXT | active, inactive or decommissioned |

## suppliers  (12 rows)

| Column | Type | Meaning |
|---|---|---|
| `supplier_id` | INTEGER | Unique supplier ID (primary key) |
| `name` | TEXT | Supplier name |
| `email` | TEXT | Supplier contact email (example.com, synthetic) |
| `lead_time_days` | INTEGER | Typical days from order to delivery |

## parts  (150 rows)

| Column | Type | Meaning |
|---|---|---|
| `part_id` | INTEGER | Unique part ID (primary key) |
| `sku` | TEXT | Stock keeping unit code, unique |
| `name` | TEXT | Part description |
| `category` | TEXT | Filters, Fluids, Brakes, Tyres, Electrical, Engine, Hydraulics or Belts |
| `unit_cost` | REAL | Cost per unit in KES |
| `reorder_level` | INTEGER | Reorder when stock falls to or below this quantity |
| `supplier_id` | INTEGER | Main supplier (foreign key to suppliers) |

## service_jobs  (2,000 rows)

| Column | Type | Meaning |
|---|---|---|
| `job_id` | INTEGER | Unique job ID (primary key) |
| `asset_id` | INTEGER | Asset being serviced (foreign key to assets) |
| `branch_id` | INTEGER | Branch doing the work (foreign key to branches) |
| `technician_id` | INTEGER | Assigned technician (foreign key to employees) |
| `job_type` | TEXT | Routine Service, Oil Change, Brake Repair, Tyre Replacement, Electrical Diagnostics, Engine Repair, Hydraulic Repair or Inspection |
| `scheduled_date` | TEXT | Planned date, ISO YYYY-MM-DD |
| `completed_date` | TEXT | Actual completion date (empty until completed) |
| `status` | TEXT | scheduled, in_progress, completed, overdue or cancelled |
| `labour_hours` | REAL | Hours of labour (filled for completed jobs) |
| `notes` | TEXT | Free-text technician notes (often empty) |

## job_parts  (3,897 rows)

| Column | Type | Meaning |
|---|---|---|
| `job_id` | INTEGER | Job (foreign key to service_jobs) |
| `part_id` | INTEGER | Part used (foreign key to parts) |
| `quantity` | INTEGER | Units used |

## stock_levels  (600 rows)

| Column | Type | Meaning |
|---|---|---|
| `branch_id` | INTEGER | Branch (foreign key to branches) |
| `part_id` | INTEGER | Part (foreign key to parts) |
| `qty_on_hand` | INTEGER | Current quantity in stock |
| `updated_at` | TEXT | Last stock update, UTC timestamp like 2026-12-01T08:30:00Z |

## invoices  (1,637 rows)

| Column | Type | Meaning |
|---|---|---|
| `invoice_id` | INTEGER | Unique invoice ID (primary key) |
| `job_id` | INTEGER | Job billed (foreign key to service_jobs, at most one invoice per job) |
| `customer_id` | INTEGER | Customer billed (foreign key to customers) |
| `issue_date` | TEXT | Issue date, ISO YYYY-MM-DD |
| `due_date` | TEXT | Payment due date (30 days after issue) |
| `amount` | REAL | Total in KES including 16% VAT |
| `status` | TEXT | paid, unpaid or overdue |

## support_tickets  (400 rows)

| Column | Type | Meaning |
|---|---|---|
| `ticket_id` | INTEGER | Unique ticket ID (primary key) |
| `customer_id` | INTEGER | Customer who sent it (foreign key to customers) |
| `channel` | TEXT | email, phone, web_form or whatsapp |
| `subject` | TEXT | Short subject line |
| `message` | TEXT | Full message text (some are urgent) |
| `created_at` | TEXT | UTC timestamp like 2026-12-01T08:30:00Z |
| `status` | TEXT | open, in_progress or closed |
