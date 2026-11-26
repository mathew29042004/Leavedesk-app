#!/bin/sh
# Runs once, when the database volume is empty.
set -e
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -v migrator_password="$MIGRATOR_PASSWORD" -v app_password="$APP_PASSWORD" <<'SQL'
-- CREATEDB is for the test database
CREATE ROLE leave_owner LOGIN CREATEDB PASSWORD :'migrator_password';
CREATE ROLE leave_api LOGIN PASSWORD :'app_password';
ALTER ROLE leave_api SET statement_timeout = '4s';
ALTER ROLE leave_api SET lock_timeout = '3s';
ALTER ROLE leave_api SET idle_in_transaction_session_timeout = '20s';
ALTER DATABASE leavedesk OWNER TO leave_owner;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO leave_owner;
GRANT USAGE ON SCHEMA public TO leave_api;
SQL
