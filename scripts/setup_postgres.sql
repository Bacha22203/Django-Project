-- Run as PostgreSQL superuser (e.g. psql -U postgres -f scripts/setup_postgres.sql)
-- Adjust passwords before production use.

CREATE USER hope_youth_user WITH PASSWORD 'hope_youth_dev_2026';
CREATE DATABASE hope_youth_tn OWNER hope_youth_user;
GRANT ALL PRIVILEGES ON DATABASE hope_youth_tn TO hope_youth_user;
