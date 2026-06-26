# Hope Bridge

**Hope Bridge** is a web platform that helps schools and counselors support young people in Tunisia (ages 10–18). Teachers can flag students who may need help. Counselors review cases, plan support, and track follow-ups. Platform admins manage accounts and see national statistics.

All student data in this project is **synthetic** (fake demo data). Real names are not used.

---

## What the platform does

### For Teachers
- Add a new student case (school attendance, grades, behavior notes)
- Import many cases from a **CSV file**
- View cases in **your assigned region** only
- Download case lists as **CSV** or **PDF**
- See an activity log of recent actions

### For Counselors
- Review cases and update their status (new → in review → intervention → follow-up → closed)
- See a **priority list** of high-concern cases
- Set **alert levels** (rules that calculate concern scores)
- Plan interventions and create **referrals** to other sectors (e.g. health)
- Schedule **follow-up sessions** and scan for missed appointments
- Use an **AI assistant** to draft support plans (counselor must review and approve)
- Export case reports as **PDF**

### For Platform Admins
- Create staff accounts (teachers and counselors)
- View **Staff directory** — all teachers and counselors grouped by region (with filters)
- View all cases across Tunisia
- Open the **Platform Insights** dashboard (charts and live statistics)
- Download a **national operations report (PDF)**
- Access Django admin and audit logs

---

## Requirements

Before you start, install:

| Tool | Version |
|------|---------|
| Python | 3.11 or newer |
| PostgreSQL | 15 or newer |
| pip | (comes with Python) |

---

## Setup (step by step)

### 1. Create the database

Open PostgreSQL and run the setup script (or create the database manually):

```powershell
psql -U postgres -f scripts/setup_postgres.sql
```

This creates:
- Database: `hope_youth_tn`
- User: `hope_youth_user`
- Password: `hope_youth_dev_2026` (change this in production)

### 2. Create and use the virtual environment

**Always work inside the virtual environment** (`venv`). Do not run the project with your system Python.

```powershell
cd C:\Users\21622\Desktop\Django-Project
python -m venv venv
.\venv\Scripts\Activate.ps1
```

After activation, your prompt should show `(venv)` at the start. Then install packages **inside** the venv:

```powershell
python -m pip install -r requirements.txt
```

> **Tip:** If you see `ModuleNotFoundError` (e.g. `reportlab`), you are probably not in the venv. Run `.\venv\Scripts\Activate.ps1` again, then `python -m pip install -r requirements.txt`.

### 3. Configure environment variables

```powershell
copy .env.example .env
```

Open `.env` and set at least:
- `SECRET_KEY` — any long random string
- `DB_PASSWORD` — must match your PostgreSQL password

Other settings (OpenRouter, Qdrant) are only needed if you use the AI assistant features.

### 4. Prepare the database tables

```powershell
.\venv\Scripts\Activate.ps1
python manage.py migrate
```

### 5. Create an admin account

```powershell
.\venv\Scripts\Activate.ps1
python manage.py createsuperuser
```

Use your **email** as the login. After signing in, set your role to **Platform Admin** in Django admin if needed (`/admin/`).

### 6. (Optional) Load demo users and sample data

```powershell
.\venv\Scripts\Activate.ps1
python manage.py provision_demo_users
python manage.py load_school_records
```

Demo logins after `provision_demo_users`:

| Role | Email | Password | Region |
|------|-------|----------|--------|
| Teacher | teacher@gmail.com | TeacherPass12345! | Sidi Bouzid |
| Teacher | teacher2@gmail.com | Teacher2Pass12345! | Kasserine |
| Counselor | counselor@gmail.com | CounselorPass12345! | Sidi Bouzid |

---

## Run the application

Activate the virtual environment first (every new terminal):

```powershell
cd C:\Users\21622\Desktop\Django-Project
.\venv\Scripts\Activate.ps1
python manage.py runserver
```

You should see `(venv)` in the prompt before running any command.

Open your browser:

| Page | URL |
|------|-----|
| Login | http://127.0.0.1:8000/accounts/login/ |
| Dashboard | http://127.0.0.1:8000/ |
| Cases | http://127.0.0.1:8000/cases/ |
| Platform Insights (admin) | http://127.0.0.1:8000/insights/ |
| Health check | http://127.0.0.1:8000/health/ |

Stop the server with `Ctrl+C` in the terminal.

---

## Quick demo workflow

1. Sign in as **teacher@gmail.com**
2. Go to **Cases** → **Import file** and upload `static/data/sample_school_data.csv`  
   (cases are saved in your assigned region automatically)
3. Sign out and sign in as **counselor@gmail.com**
4. Open a case → review the concern level → update status → add a support plan
5. Sign in as **Platform Admin** → open **Platform Insights** → download the PDF report

---

## CSV import format

Required columns in your CSV file:

```
pseudonym, age, governorate, school_name, attendance_rate, grade_trend, missed_days_last_term, behavior_notes
```

- **pseudonym** — a code like `STU-SID-048`, not a real name
- **age** — between 10 and 18
- **governorate** — region code (e.g. `sidi_bouzid`, `kasserine`) or name (e.g. `Sidi Bouzid`)
- **grade_trend** — `improving`, `stable`, or `declining`
- **attendance_rate** — number from 0 to 100

Sample file: `static/data/sample_school_data.csv`

---

## Run tests

```powershell
.\venv\Scripts\Activate.ps1
pytest
```

---

## Project folders

```
hope_youth_tn/     Settings and main URL routes
accounts/          Users, login, account creation
cases/             Student cases, CSV import, risk scoring
health/            Follow-up sessions and referrals
core/              Dashboard, insights, PDF reports
governance/        Audit logs
recommendations/   AI support plan assistant
templates/         HTML pages
static/            CSS, images, sample CSV files
docs/              Extra technical documentation
```

---

## Important notes

- **Privacy:** Student codes are masked in some exports for teachers. Never upload real student names.
- **Decision support only:** Concern scores are early warnings, not medical diagnoses. A counselor must confirm any action.
- **Sessions:** You are logged out after 30 minutes of inactivity.

---

## More documentation

- [Roles and permissions](docs/roles_matrix.md)
- [Problem statement](docs/problem_statement.md)
- [Data dictionary (CSV columns)](docs/data_dictionary.md)
- [Threat model](docs/threat_model.md)

---

## Built with

- [Django](https://www.djangoproject.com/)
- [PostgreSQL](https://www.postgresql.org/)
- [Bootstrap 5](https://getbootstrap.com/)
- [ReportLab](https://www.reportlab.com/) (PDF exports)
- [Chart.js](https://www.chartjs.org/) (insights dashboard)
