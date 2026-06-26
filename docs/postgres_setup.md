# PostgreSQL setup via pgAdmin (Windows)

If `psql` is not in your PATH, use **pgAdmin** (installed with PostgreSQL):

## 1. Open pgAdmin and connect to your server

Use the password you set during PostgreSQL installation.

## 2. Create login role

Right-click **Login/Group Roles** → **Create** → **Login/Group Role**

- **Name:** `hope_youth_user`
- **Definition** tab → Password: `hope_youth_dev_2026` (or match `.env`)
- **Privileges** tab → Can login: Yes

## 3. Create database

Right-click **Databases** → **Create** → **Database**

- **Name:** `hope_youth_tn`
- **Owner:** `hope_youth_user`

## 4. Update `.env`

```env
DB_NAME=hope_youth_tn
DB_USER=hope_youth_user
DB_PASSWORD=hope_youth_dev_2026
DB_HOST=localhost
DB_PORT=5432
```

Do **not** set `USE_SQLITE` for normal development.

## 5. Run migrations

```powershell
.\venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Troubleshooting

- **UnicodeDecodeError on connect:** Database or user may not exist yet — create them in pgAdmin first.
- **Connection refused:** Start the PostgreSQL service in Windows Services (`postgresql-x64-*`).
