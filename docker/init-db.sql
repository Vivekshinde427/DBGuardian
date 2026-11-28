-- DBGuardian: PostgreSQL initialization script
-- Creates application DB, lab DB, and their roles.
-- This runs once when the Docker container is first started.

-- ---- Application database role ----
CREATE USER dbguardian_user WITH PASSWORD 'CHANGE_ME_app_password';
CREATE DATABASE dbguardian_app OWNER dbguardian_user;
GRANT ALL PRIVILEGES ON DATABASE dbguardian_app TO dbguardian_user;

-- ---- Lab database and roles ----
CREATE DATABASE dbguardian_lab;

-- Read-only role for SQL Workbench (SELECT only)
CREATE USER dbguardian_lab_readonly WITH PASSWORD 'CHANGE_ME_lab_password';
GRANT CONNECT ON DATABASE dbguardian_lab TO dbguardian_lab_readonly;

-- Write role for seeding the lab DB (not exposed to browser)
CREATE USER dbguardian_lab_admin WITH PASSWORD 'CHANGE_ME_lab_admin_password';
GRANT ALL PRIVILEGES ON DATABASE dbguardian_lab TO dbguardian_lab_admin;

-- Apply read-only permissions after connecting to lab DB
\connect dbguardian_lab
GRANT USAGE ON SCHEMA public TO dbguardian_lab_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO dbguardian_lab_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON SEQUENCES TO dbguardian_lab_readonly;

